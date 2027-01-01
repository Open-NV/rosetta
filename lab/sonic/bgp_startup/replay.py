"""Execute one isolated cold replay through SONiC's complete routing manager."""

import argparse
import json
from pathlib import Path

from lab.sonic import frr_lab
from lab.sonic.bgp_filters import run
from lab.sonic.rip.probe import IMAGE, PIN

BASE = Path(__file__).resolve().parent
LABEL = "opennv.rosetta.sonic.bgp-replay"


def inputs():
    args = run.inputs()
    guest = (BASE / "replay_guest.py").read_text("ascii")
    traffic = (BASE / "traffic.py").read_text("ascii")
    return [*args[:3], guest, *args[4:], args[3], traffic]


def hashes(args):
    return {
        name + "_sha256": run.digest(value)
        for name, value in zip(("guest", "input", "peer", "base", "traffic"), args[3:], strict=True)
    }


def observe(target):
    args = inputs()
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
    result = observe(cli.parse_args().target)
    raise SystemExit(int(result["phase"] != "complete"))
