"""Replay installed drivers and saved cases outside the checkout with Python -I."""

import json
import os
import runpy
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import ntc_rosetta
import opennv_rosetta as app
from opennv_rosetta.render import normalized
from opennv_rosetta.sonic_paths import validate as sonic_paths
from opennv_rosetta.vyos_paths import require_valid

CHECKOUT = Path(__file__).resolve().parents[1]
FIXTURES = CHECKOUT / "fixtures"


def smoke():
    for model in ("openconfig", "ntc"):
        for platform in ("ios", "junos"):
            ntc_rosetta.get_driver(platform, model).get_datamodel()
    for platform in app.PLATFORMS:
        doc = {app.ROOT: {"system": {"config": {"hostname": "edge-01"}}}}
        driver = ntc_rosetta.get_driver(platform, "opennv")()
        assert driver.parse({"dev_conf": driver.translate(doc)}).raw_value() == doc
    assert sonic_paths('{"PORT":{"Ethernet0":{"mtu":"1500"}}}').known_fields == 1
    assert require_valid("set system host-name edge-01").valid


def load(collection, platform):
    return json.loads((FIXTURES / collection / f"{platform}.json").read_text(encoding="utf-8"))


def replay(platform, fingerprint):
    counts = Counter()
    for source, target in (
        ("research", "baseline"),
        ("hardware", "hardware-baseline"),
        ("typed", None),
    ):
        rows = load(source, platform)
        expected = load(target, platform) if target else {}
        ids = {row["id"] for row in rows}
        assert len(ids) == len(rows) > 0, (platform, source)
        if target:
            assert ids == expected.keys(), (platform, source)
        for row in rows:
            case = (platform, source, row["id"])
            native = row["native"]
            assert app.inspect(platform, native).native() == native, case
            if target:
                saved = expected[row["id"]]
                assert fingerprint(platform, native) == saved, case
                counts["total"] += 1
                if "xr_session" in saved:
                    session = saved["xr_session"]
                    rendered = app.translate(platform, session["candidate"])
                    result = app.parse_xr_session(rendered + session["boundary"])
                    assert normalized(result.candidate) == normalized(session["candidate"]), case
                    assert result.boundary == session["boundary"], case
                    counts["session_only"] += 1
                    continue
                model = saved["typed"]
                if model is None:
                    counts["native_only"] += 1
                    continue
                counts["typed_roundtrips"] += 1
            else:
                model = row["expected"]
                assert app.parse(platform, native) == model, case
                counts["primary"] += 1
            rendered = app.translate(platform, model)
            assert normalized(app.parse(platform, rendered)) == normalized(model), case
    return counts


def main():
    if not sys.flags.isolated or not __debug__:
        raise SystemExit("Run python -I tools/test_wheel.py without optimization")
    for package in (ntc_rosetta, app):
        if Path(package.__file__).resolve().parent == CHECKOUT / package.__name__:
            raise SystemExit("Wheel check imported a source package")
    start = Path.cwd()
    with TemporaryDirectory() as directory:
        os.chdir(directory)
        try:
            smoke()
            from opennv_rosetta import controller

            for sample in ("aar", "omp", "sig", "tags"):
                native = (FIXTURES / "controller" / f"{sample}.cfg").read_text()
                review = controller.audit(native)
                assert review["round_trip"] and bool(review["unresolved"]) == (sample == "tags")
            # Load only the comparison helper. Never put the checkout on sys.path
            # or execute the baseline writer in the helper's __main__ block.
            fingerprint = runpy.run_path(str(CHECKOUT / "tools/syntax_baseline.py"))["fingerprint"]
            results = {p: replay(p, fingerprint) for p in app.PLATFORMS}
        finally:
            os.chdir(start)
    totals = sum(results.values(), Counter())
    print(json.dumps({"profiles": results, "totals": totals}, sort_keys=True))


if __name__ == "__main__":
    main()
