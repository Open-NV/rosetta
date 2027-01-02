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


def archived_peer(manifest):
    """Rebuild the exact recorded JSON payload without executing the archived code."""
    sources = json.loads((ARCHIVE / "peer-input.json").read_text("ascii"))
    for name in run.FILES:
        if run.digest(sources[name]) != manifest["runner_sha256"][name]:
            raise ValueError("Recorded BGP peer source differs from the trial manifest")
    return json.dumps(sources, sort_keys=True)


def archived_inputs():
    manifest = json.loads((ARCHIVE / "trial-4/provenance.json").read_bytes())
    return [*run.inputs()[:5], archived_peer(manifest)]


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
    path = cli.parse_args().capture
    args = archived_inputs() if path.resolve().is_relative_to(ARCHIVE.resolve()) else run.inputs()
    verify(json.loads(path.read_bytes()), args)
    print("Verified 24 offline decisions, stored and running filters, and both BGP sessions.")
