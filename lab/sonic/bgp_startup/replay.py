"""Execute one isolated cold replay through SONiC's complete routing manager."""

import argparse
import json
from pathlib import Path

from lab.sonic import frr_lab
from lab.sonic.bgp_filters import run
from lab.sonic.rip.probe import IMAGE, PIN, ROOT, require
from opennv_rosetta import parse, translate
from opennv_rosetta.bgp_filter_check import check_filters
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parent
LABEL = "opennv.rosetta.sonic.bgp-replay"


HOLD = ROOT / "examples/sonic-bgp-hold-exports.json"


def withdrawal_candidate(raw):
    expected = json.loads(raw)
    for suffix in ("", "-V6"):
        expected["ROUTE_MAP"]["TO-PARTNER" + suffix + "|5"] = {
            "route_operation": "deny",
            "match_prefix_set": "LOCAL" + suffix,
        }
    changed = HOLD.read_text("ascii")
    require(json.loads(changed) == expected)
    model = parse("sonic", changed)
    config = to_openconfig(model, platform="sonic")
    require(translate("sonic", from_openconfig(config, platform="sonic")) == changed)
    cases = []
    for family in (4, 6):
        cases.extend(json.loads((ROOT / f"examples/bgp-routes-ipv{family}.json").read_text()))
    for row in cases:
        if row["direction"] == "export":
            row["expect"] = "deny"
    require(len(cases) == 24 and check_filters("sonic", model, cases)["passed"])
    return changed


def inputs(hold=False):
    args = run.inputs()
    guest = (BASE / "replay_guest.py").read_text("ascii")
    traffic = (BASE / "traffic.py").read_text("ascii")
    result = [*args[:3], guest, *args[4:], args[3], traffic]
    if hold:
        result.append(withdrawal_candidate(args[4]))
    return result


def hashes(args):
    names = ["guest", "input", "peer", "base", "traffic"]
    if len(args) == 9:
        names.append("hold")
    return {
        name + "_sha256": run.digest(value) for name, value in zip(names, args[3:], strict=True)
    }


def observe(target, hold=False):
    args = inputs(hold)
    target.mkdir(mode=0o700)
    start = run.timestamp()
    result = frr_lab.execute(args, LABEL, timeout=200, bgp_replay=True)
    report = {
        "image_config_id": IMAGE,
        "source_revision": PIN["source_revision"],
        "build": PIN["build_label"],
        "started_utc": start,
        "finished_utc": run.timestamp(),
        **hashes(args),
        "result": result,
    }
    (target / "trial.json").write_text(json.dumps(report, indent=2) + "\n")
    print(result["phase"], result.get("error", ""))
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("target", type=Path)
    cli.add_argument(
        "--hold-exports",
        action="store_true",
        help="Withdraw using earlier deny rules while keeping the local networks",
    )
    options = cli.parse_args()
    result = observe(options.target, options.hold_exports)
    raise SystemExit(int(result["phase"] != "complete"))
