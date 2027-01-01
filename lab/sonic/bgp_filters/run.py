"""One half-CPU SONiC VS guest using only the two reviewed filter examples."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from lab.sonic import frr_lab
from lab.sonic.bgp_filters import guest
from lab.sonic.rip.probe import IMAGE, PIN, ROOT, require
from lab.vyos.filter_review.preflight import verify as verify_translations
from opennv_rosetta import parse, translate
from opennv_rosetta.bgp_filter_check import check_filters
from opennv_rosetta.openconfig import from_openconfig, to_openconfig
from opennv_rosetta.references import check_references

BASE = Path(__file__).resolve().parent
EXAMPLE = ROOT / "examples/sonic-bgp-filters.json"
FILES = (
    "lab/eos/peer/peer_worker.py",
    "lab/eos/ipv6/peer_worker.py",
    "lab/vyos/bgp_transit/peer.py",
)
LABEL = "opennv.rosetta.sonic.bgp-filters"


def digest(raw):
    return hashlib.sha256(raw.encode("ascii")).hexdigest()


def candidate():
    verify_translations()
    src = (ROOT / "lab/vyos/filter_review/candidate.set").read_text()
    data = to_openconfig(parse("vyos", src), platform="vyos")
    raw = translate("sonic", from_openconfig(data, platform="sonic"))
    require(raw == EXAMPLE.read_text(encoding="ascii") and digest(raw) == guest.SOURCE)
    restored = parse("sonic", raw)
    require(not check_references(restored) and to_openconfig(restored, platform="sonic") == data)
    cases = []
    for version in (4, 6):
        cases.extend(json.loads((ROOT / f"examples/bgp-routes-ipv{version}.json").read_text()))
    require(len(cases) == 24 and check_filters("sonic", restored, cases)["passed"])
    return raw


def inputs():
    require(IMAGE == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934")
    require(PIN["build_label"] == "master.1318746-cbd805516")
    peer = {
        "__main__.py": "from lab.vyos.bgp_transit.peer import worker\nraise SystemExit(worker())\n"
    }
    for name in FILES:
        for directory in Path(name).parents:
            if directory != Path("."):
                peer[directory.as_posix() + "/__init__.py"] = ""
        peer[name] = (ROOT / name).read_text("ascii")
    return [
        "-I",
        "-B",
        "-c",
        (BASE / "guest.py").read_text("ascii"),
        candidate(),
        json.dumps(peer, sort_keys=True),
    ]


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def run(target):
    args = inputs()
    target.mkdir(mode=0o700)
    start = timestamp()
    result = frr_lab.execute(args, LABEL, timeout=210)
    output = {
        "image_config_id": IMAGE,
        "build": PIN["build_label"],
        "source_revision": PIN["source_revision"],
        "started_utc": start,
        "finished_utc": timestamp(),
        "guest_sha256": digest(args[3]),
        "input_sha256": digest(args[4]),
        "peer_sha256": digest(args[5]),
        "result": result,
    }
    with (target / "trial.json").open("x", encoding="ascii") as stream:
        json.dump(output, stream, indent=2)
        stream.write("\n")
    print(result["phase"], len(result["dispatch"]), result.get("error", ""))
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("target", type=Path)
    result = run(cli.parse_args().target)
    raise SystemExit(int(result["phase"] != "complete"))
