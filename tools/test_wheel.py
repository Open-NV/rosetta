"""Replay installed drivers and saved cases outside the checkout with Python -I."""

import csv
import json
import os
import runpy
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import ntc_rosetta
import opennv_rosetta as app
from opennv_rosetta import (
    iosxe_eogre,
    managed_cnim_snooping,
    sonic_asternos_qinq,
    sonic_asternos_raguard,
    sonic_asternos_rip,
    sonic_asternos_source_guard,
    sonic_asternos_urpf,
    sonic_dell_ospfv3,
    sonic_dell_poe,
    sonic_dell_ptp,
    sonic_dhcp_snooping,
    sonic_snooping,
    vyos_monitor_traffic,
)
from opennv_rosetta.cybervision import check_cybervision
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
    for case in load("supplements", "iosxe-eogre")["cases"]:
        model = iosxe_eogre.parse(case["native"])
        assert model == case["expected"]
        assert iosxe_eogre.render(model) == case["native"]
    folder = FIXTURES / "manager-cybervision"
    result = check_cybervision(
        (folder / "dual-source.json").read_text(),
        context=(folder / "context-ir8340.json").read_text(),
    )
    assert result["source-count"] == 2 and result["platform-check"]["prerequisites-only"]
    assert result["controller-verified"] is False
    for case in load("supplements", "vyos-monitor-traffic")["cases"] + load(
        "supplements", "vyos-monitor-ethernet"
    ):
        model = vyos_monitor_traffic.parse(case["native"])
        assert model == case["expected"]
        assert vyos_monitor_traffic.render(model) == case["native"]
    for filename, handler in (
        ("sonic-asternos", sonic_asternos_urpf),
        ("sonic-asternos-rip", sonic_asternos_rip),
    ):
        for case in load("distribution", filename):
            model = handler.parse(case["native"], case["profile"])
            assert model == case["expected"]
            assert handler.parse(handler.render(model), case["profile"]) == model
    for case in load("supplements", "iosxe-sdwan-cnim-snooping")["cases"]:
        try:
            model = managed_cnim_snooping.parse(case["native"])
        except managed_cnim_snooping.CandidateError:
            assert case["expected"] == "reject"
        else:
            assert case["expected"] == "accept"
            assert (
                managed_cnim_snooping.parse(managed_cnim_snooping.render_candidate(model)) == model
            )
    for name, adapter in (
        ("dell-ospfv3", sonic_dell_ospfv3),
        ("dell-poe", sonic_dell_poe),
        ("asternos-source-guard", sonic_asternos_source_guard),
        ("asternos-qinq", sonic_asternos_qinq),
        ("asternos-raguard", sonic_asternos_raguard),
    ):
        for case in load("distribution", "sonic-" + name):
            model = adapter.parse(case["native"])
            assert model == case["expected"]
            assert adapter.parse(adapter.render(model)) == model
    for vendor in ("micas", "dell"):
        for case in load("distribution", f"sonic-{vendor}"):
            if case["feature"] == "PTP and SyncE":
                model = sonic_dell_ptp.parse(case["native"])
                assert model == case["expected"]
                assert sonic_dell_ptp.parse(sonic_dell_ptp.render(model)) == model
                continue
            assert case["feature"] == "DHCP snooping"
            model = sonic_dhcp_snooping.parse(case["native"], case["profile"])
            assert model == case["expected"]
            rendered = sonic_dhcp_snooping.render(model)
            assert sonic_dhcp_snooping.parse(rendered, case["profile"]) == model
    for case in json.loads((FIXTURES / "distribution/sonic-supermicro.json").read_text()):
        native = case["native"] + "\n"
        assert sonic_snooping.parse(native) == case["expected"]
        assert sonic_snooping.render(case["expected"]) == native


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


def check_separate_artifacts():
    """Replay every special case from the ledger against the installed package."""
    from opennv_rosetta.capture_plan import parse_capture_plan
    from opennv_rosetta.change_marker import parse_change_marker
    from opennv_rosetta.controller import audit as audit_controller
    from opennv_rosetta.operation_audit import audit_operation
    from opennv_rosetta.template_audit import audit_template
    from opennv_rosetta.xr_admin import parse_xr_admin, render_xr_admin

    expected = json.loads((FIXTURES / "operation-models.json").read_bytes())
    groups = {
        "Capture setup": ("capture-setup", parse_capture_plan),
        "Change marker": ("change-marker", parse_change_marker),
    }
    counts = Counter()
    examples = {}
    with (CHECKOUT / "inventory/case-review.csv").open(encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            group = row["special_handling"]
            if not group:
                continue
            profile = row["platform"]
            identifier = row["id"]
            assert row["offline_pass"] == row["round_trip"] == "no", identifier
            source = FIXTURES / row["collection"] / (profile + ".json")
            if source not in examples:
                examples[source] = {r["id"]: r["native"] for r in json.loads(source.read_bytes())}
            native = examples[source][identifier]
            if group in groups:
                kind, parse = groups[group]
                assert parse(profile, native) == expected.pop(identifier), identifier
                result = audit_operation(kind, profile, native)
                assert result["deployment_blocked"] and result["round_trip"], identifier
            elif group == "MACsec placeholder template":
                result = audit_template(identifier, native)
                assert (
                    result["platform"] == profile
                    and result["deployment_blocked"]
                    and result["round_trip"]
                ), identifier
            elif group == "Controller policy":
                assert profile == "iosxe_sdwan" and audit_controller(native)["round_trip"]
            elif group == "Stack election":
                from opennv_rosetta import stack_election
                from opennv_rosetta.stack_audit import audit

                family = {"ios": "catalyst-3750x", "iosxe": "catalyst-9300"}[profile]
                result = audit(profile, family, native)
                assert result["comparison"] == "unobserved" and result["requires_hardware_review"]
                assert stack_election.render(result["plan"]) == native.removesuffix("\n") + "\n"
            elif group == "XR administration":
                assert profile == "iosxr"
                assert (
                    render_xr_admin(parse_xr_admin(native)) == native.removesuffix("\n") + "\n"
                ), identifier
            elif group == "XR transaction":
                assert profile == "iosxr"
                session = app.parse_xr_session(native)
                replayed = app.parse_xr_session(app.render_xr_session(session))
                assert replayed.boundary == session.boundary, identifier
                assert normalized(replayed.candidate) == normalized(session.candidate), identifier
            else:
                raise ValueError("No wheel replay for the separate artifact")
            counts[group] += 1
    assert not expected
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
            separate = check_separate_artifacts()
            from opennv_rosetta import controller

            samples = sorted((FIXTURES / "controller").rglob("*.cfg"))
            assert (
                len(samples) >= 13
                and (FIXTURES / "controller/scenarios/aar-path-preference.cfg") in samples
            )
            for sample in samples:
                review = controller.audit(sample.read_text())
                assert review["round_trip"] and bool(review["unresolved"]) == (
                    sample.name == "tags.cfg"
                )
            # Load only the comparison helper. Never put the checkout on sys.path
            # or execute the baseline writer in the helper's __main__ block.
            fingerprint = runpy.run_path(str(CHECKOUT / "tools/syntax_baseline.py"))["fingerprint"]
            results = {p: replay(p, fingerprint) for p in app.PLATFORMS}
        finally:
            os.chdir(start)
    totals = sum(results.values(), Counter())
    print(json.dumps({"profiles": results, "totals": totals, "separate": separate}, sort_keys=True))


if __name__ == "__main__":
    main()
