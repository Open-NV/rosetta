"""Verify the public SONiC filter capture offline, or check a new isolated run."""

import argparse
import json
from datetime import datetime
from pathlib import Path

from . import guest, run

ARCHIVE = run.ROOT / "fixtures/captures/sonic/bgp-filters"
# Ordered vtysh deliveries, including command context and exit status. Running
# configuration and peer behavior are checked separately below.
DISPATCH_SHA256 = "7e2a315dce11369ee96e493ef8f11b7b84d9bfa04315f9069b274c6ea088c235"
EVENTS = (
    "before check advertised check withdrawn check restored check "
    "remove removed replace replaced finish"
).split()
# Each bit represents the presence of one prefix in a BGP table. Order is
# permitted import, rejected import, permitted export, blocked export.
STATES = {
    "before": "0011",
    "advertised": "1011",
    "withdrawn": "0011",
    "restored": "1011",
    "removed": "1001",
    "replaced": "1011",
}


def verify(trial, args):
    def check(condition, section):
        if not condition:
            raise ValueError(f"Unexpected SONiC filter trial evidence for {section}")

    check(
        trial["image_config_id"] == run.IMAGE and trial["build"] == run.PIN["build_label"], "image"
    )
    check(trial["source_revision"] == run.PIN["source_revision"], "build")
    check(
        datetime.fromisoformat(trial["started_utc"])
        < datetime.fromisoformat(trial["finished_utc"]),
        "times",
    )
    for name, source in zip(("guest", "input", "peer"), args[3:], strict=True):
        check(trial[name + "_sha256"] == run.digest(source), name)
    result = trial["result"]
    check(
        result["phase"] == "complete" and not {"error", "peer_error"} & result.keys(), "completion"
    )
    check(result["database"] == json.loads(args[4]), "CONFIG_DB")
    commands = result["dispatch"]
    check(
        len(commands) == 28 and all(success is True for _, _, success in commands), "handler status"
    )
    check(
        run.digest(json.dumps(commands, separators=(",", ":"))) == DISPATCH_SHA256,
        "handler commands",
    )
    check(result["active"] == guest.EXPECTED_ACTIVE, "running configuration")
    matches = [line for line in guest.EXPECTED_ACTIVE if line.startswith("match ")]
    check(result["notes"] == [[line, guest.NOTE] for line in matches], "route-map notes")
    check(result["peer_events"] == EVENTS, "peer exchange")
    check(
        result["routes"] == {stage: {"4": bits, "6": bits} for stage, bits in STATES.items()},
        "BGP routes",
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("capture", type=Path, nargs="?", default=ARCHIVE / "trial-4/trial.json")
    verify(json.loads(cli.parse_args().capture.read_bytes()), run.inputs())
    print("Verified 24 offline decisions, stored and running filters, and both BGP sessions.")
