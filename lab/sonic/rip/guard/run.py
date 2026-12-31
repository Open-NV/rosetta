"""Exercise fixed RIP receive policies on the pinned SONiC VS routing packages."""

import argparse
import json
import os
import signal
import uuid
from datetime import datetime, timezone
from pathlib import Path

from lab.sonic.rip.partner import guest
from lab.sonic.rip.partner import run as lab
from lab.sonic.rip.probe import require
from opennv_rosetta.frr_rip import parse_frr_rip, render_frr_rip

BASE = Path(__file__).resolve().parent
BLOCK4 = "deny 0.0.0.0/0 le 32"
BLOCK6 = "deny ::/0 le 128"
# Input selection and masks are independent. See the peer's NETS and LAN order.
PLAN = {
    "ipv4": ("passive4", BLOCK4, None, 4, 4),
    "ipv6": ("passive6", None, BLOCK6, 1, 1),
    "both": ("passive-both", BLOCK4, BLOCK6, 0, 0),
    "range": ("a", "permit 192.0.0.0/16 ge 24 le 26", "permit 2001:db8:1::/48 ge 60 le 64", 5, 5),
}


def inputs(name):
    """Only the two synthetic import rules may differ from the pinned partner trials."""
    require(name in PLAN)
    original, v4, v6, _, _ = PLAN[name]
    args = lab.inputs(original)
    candidate = args[3]
    for prior, change in (("permit 192.0.2.0/24", v4), ("permit 2001:db8:1::/64", v6)):
        if change:
            require(candidate.count(prior) == 1)
            candidate = candidate.replace(prior, change)
    require((BASE / (name + ".cfg")).read_bytes() == candidate.encode("ascii"))
    parsed = parse_frr_rip(candidate)
    require(parse_frr_rip(render_frr_rip(parsed)) == parsed)
    args[3] = candidate
    return args


def validate(name, result):
    _, _, program, candidate, peer = inputs(name)
    require(set(result) == {"phase", "scoped_config", *lab.MASKS} and result["phase"] == "complete")
    captured = result["scoped_config"]
    require(type(captured) is str and guest.project(captured, candidate) == captured)
    require(parse_frr_rip(captured) == parse_frr_rip(candidate))
    require(all(type(result[key]) is int and 0 <= result[key] <= 15 for key in lab.MASKS))
    inbound, outbound = PLAN[name][-2:]
    observations = {}
    for key in lab.MASKS:
        networks = guest.LAN if key in ("exported", "during_withdrawal") else guest.NETS
        observations[key] = [net for i, net in enumerate(networks) if result[key] & (1 << i)]
    return {
        "guest_sha256": lab.sha(program),
        "peer_sha256": lab.sha(peer),
        "candidate_sha256": lab.sha(candidate),
        "scoped_config_sha256": lab.sha(captured),
        "captured_utc": datetime.now(timezone.utc).isoformat(),
        "readback_before_and_after": True,
        "both_families_filter_status_checked": True,
        **observations,
        "matched": result["before"] == result["remaining"] == 0
        and result["installed"] == inbound
        and result["exported"] == outbound
        and not result["during_withdrawal"] & ~outbound,
    }


def run(target, selected):
    target.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name in selected:
        result = lab.execute(inputs(name))
        if isinstance(result, dict) and result.get("phase") in guest.STEPS:
            (target / (name + ".failed.json")).write_text(
                json.dumps({"phase": result["phase"]}) + "\n"
            )
            raise ValueError("stopped at " + result["phase"])
        record = validate(name, result)
        (target / (name + ".cfg")).write_bytes(result["scoped_config"].encode("ascii"))
        (target / (name + ".json")).write_text(json.dumps(record, indent=2) + "\n")
        require(record["matched"])
        print(name + " matched and removed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=tuple(PLAN))
    choice = parser.parse_args().variant
    os.umask(0o077)
    signal.signal(signal.SIGTERM, lab.interrupted)
    cache = Path(os.environ.get("ROSETTA_CACHE_DIR", Path.home() / "Library/Caches/opennv-rosetta"))
    target = cache / ("sonic-guard-" + uuid.uuid4().hex)
    print(target, flush=True)
    run(target, (choice,) if choice else tuple(PLAN))
