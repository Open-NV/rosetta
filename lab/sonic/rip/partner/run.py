"""Run fixed, isolated FRR Ethernet partner trials one guest at a time."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import signal
import subprocess
import sys
import uuid
from pathlib import Path

from lab.sonic import frr_lab
from lab.sonic.rip.partner import guest
from lab.sonic.rip.probe import IMAGE, PIN, require
from opennv_rosetta.frr_rip import parse_frr_rip

BASE = Path(__file__).resolve().parent
OWNER = "opennv.rosetta.sonic.rip.partner"
HASHES = {
    "guest.py": "2df05d7807143d839d39677e2c216e1680d3fb0d93b2f8fa62df601d6ff53e93",
    "peer.py": "6e81f2ca7e012f7a502619a9ad7973d4a2035349d7909b7fc44413adc8232267",
    "partner-a.cfg": "d116fd83c7b50d14d4b89c2d0749ad19c59b47ab242f3f298c66253c990c0bc1",
    "partner-b.cfg": "b531b71531d32ad404ad9adc26a66d6dc036d7f7ae07d5fc4a8984c649b9929b",
    "partner-cross-a.cfg": "d22a7cb8f3c4dcd4a6a010d8ad239f7f6371705f839f625d0c732bf19a1a127b",
    "partner-cross-b.cfg": "62455b9df606b84b8a5f442a505e719a9603d4577c9ed90d89a1cb1f8b2276aa",
    "partner-passive4.cfg": "f9381ae178aa9731ae45b10af40cd9a0fc67d8b63a27ff79319b9d3263835794",
    "partner-passive6.cfg": "a97a4bf0e3f1457f54deb893d5a6140cc07fa018472b2dcda43f140a0c1d55d6",
    "partner-passive-both.cfg": "2ac78a411b7a89aad93b86c5cbf9618ba3cc9d6de033b6e2b359f60e65435c7c",
}
# Indices match guest.NETS on import and guest.LAN on export. The masks
# are independent. An active family is a positive control for a passive one.
EXPECTED = {
    "a": (5, 5),
    "b": (10, 10),
    "cross-a": (9, 6),
    "cross-b": (6, 9),
    "passive4": (5, 4),
    "passive6": (5, 1),
    "passive-both": (5, 0),
}
MASKS = ("before", "installed", "exported", "during_withdrawal", "remaining")


def sha(value):
    return hashlib.sha256(value.encode("ascii")).hexdigest()


def inputs(variant):
    require(type(variant) is str and variant in EXPECTED)
    require(IMAGE == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934")
    require(
        PIN["artifact_sha256"] == "70edc08645b119c226d217b0be2265e79af7dd9c52c23e5317e5d214f29b7f15"
    )
    require(PIN["build_label"] == "master.1318746-cbd805516")
    paths = ("guest.py", "partner-" + variant + ".cfg", "peer.py")
    args = ["-I", "-c"]
    for name in paths:
        value = (BASE / name).read_bytes().decode("ascii")
        require(sha(value) == HASHES[name])
        args.append(value)
    return args


def execute(args):
    return frr_lab.execute(args, OWNER)


def check(variant, result):
    """Build a fresh, allowlisted record. Reject partial or contradictory observations."""
    _, _, program, candidate, peer = inputs(variant)
    require(set(result) == {"phase", "scoped_config", *MASKS} and result["phase"] == "complete")
    captured = result["scoped_config"]
    require(type(captured) is str and guest.project(captured, candidate) == captured)
    require(parse_frr_rip(captured) == parse_frr_rip(candidate))
    require(all(type(result[k]) is int and 0 <= result[k] <= 15 for k in MASKS))
    inbound, outbound = EXPECTED[variant]
    require(result["before"] == result["remaining"] == 0)
    require(result["installed"] == inbound and result["exported"] == outbound)
    require(not result["during_withdrawal"] & ~outbound)
    observations = {}
    for field in MASKS:
        nets = guest.LAN if field in ("exported", "during_withdrawal") else guest.NETS
        observations[field] = [net for i, net in enumerate(nets) if result[field] & (1 << i)]
    return {
        "variant": variant,
        "build": PIN["build_label"],
        "image_config_id": IMAGE,
        "archive_sha256": PIN["artifact_sha256"],
        "frr": "10.7.1",
        "daemons": list(guest.DAEMONS),
        "packaged_rip_enabled": False,
        "normal_startup": False,
        "config_db_applied": False,
        "forwarding_tested": False,
        "network": "none",
        "read_only_root": True,
        "cpu_limit": 0.5,
        "memory_mib": 512,
        "guest_sha256": sha(program),
        "peer_sha256": sha(peer),
        "candidate_sha256": sha(candidate),
        "scoped_config_sha256": sha(captured),
        "readback_before_and_after": True,
        "both_families_filter_status_checked": True,
        "offered_to_switch": list(guest.NETS),
        "connected_on_passive_port": list(guest.LAN),
        **observations,
        "matched": True,
    }


def run(target, variants=("a", "b")):
    target.mkdir(mode=0o700, parents=True, exist_ok=False)
    for variant in variants:
        result = execute(inputs(variant))
        name = "partner-" + variant
        if isinstance(result, dict) and result.get("phase") in guest.STEPS:
            (target / (name + ".failed.json")).write_text(
                json.dumps({"phase": result["phase"]}) + "\n"
            )
            raise ValueError("incomplete trial")
        try:
            report = check(variant, result)
        except ValueError:
            # Keep bounded diagnostic counts without exporting unreviewed CLI text.
            if (
                type(result) is dict
                and result.get("phase") == "complete"
                and all(type(result.get(key)) is int and 0 <= result[key] <= 15 for key in MASKS)
            ):
                summary = {key: result[key] for key in MASKS}
                (target / (name + ".failed.json")).write_text(
                    json.dumps({"phase": "verification", "masks": summary}) + "\n"
                )
            raise
        report["captured_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
        (target / (name + ".cfg")).write_bytes(result["scoped_config"].encode("ascii"))
        (target / (name + ".json")).write_text(json.dumps(report, indent=2) + "\n")
        print(name + " matched and removed", flush=True)


def interrupted(*_):
    raise SystemExit("Interrupted SONiC partner trial")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--variant", choices=tuple(EXPECTED), help="Run just one pinned case")
    selected = cli.parse_args().variant
    os.umask(0o077)
    signal.signal(signal.SIGTERM, interrupted)
    directory = Path(
        os.environ.get("ROSETTA_CACHE_DIR", Path.home() / "Library/Caches/opennv-rosetta")
    )
    target = directory / ("sonic-partner-" + uuid.uuid4().hex)
    print(target, flush=True)
    try:
        run(target, (selected,) if selected else ("a", "b"))
    except (
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        RuntimeError,
        OSError,
        subprocess.SubprocessError,
    ):
        sys.exit(
            "Partner trial failed. Check pinned files, private results and the isolated lab slot."
        )
