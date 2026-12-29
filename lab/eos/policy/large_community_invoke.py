#!/usr/bin/env python3
"""Run a pinned RFC 8092 export check through the isolated synthetic peer."""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path

POLICY_DIR = Path(__file__).resolve().parent
PEER_DIR = POLICY_DIR.parent / "peer"
sys.path.insert(0, str(PEER_DIR))
import invoke as peer_invoke  # noqa: E402

_spec = importlib.util.spec_from_file_location("eos_policy_invoke", POLICY_DIR / "invoke.py")
assert _spec and _spec.loader
policy_invoke = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(policy_invoke)

VALUES = ((64512, 120, 1), (4200000001, 4294967295, 4294967294))
SEED = (64512, 120, 99)
MODE_VALUES = {
    "policy-large": ("large", False, VALUES),
    "policy-large-additive": ("large", True, (SEED, *VALUES)),
    "policy-large-disabled": ("standard", False, ()),
}


def save_evidence(checks):
    root = (
        Path(
            os.environ.get(
                "ROSETTA_CACHE_DIR",
                str(Path.home() / "Library" / "Caches" / "opennv-rosetta" / "eos"),
            )
        )
        / "policy-large-community"
    )
    root.mkdir(parents=True, exist_ok=True)
    root.chmod(0o700)
    now = dt.datetime.now(dt.timezone.utc)
    report = {
        "captured_utc": now.isoformat(),
        "container_network_mode": "none",
        "peer_namespace": "rosetta-peer",
        "synthetic_policy": {
            "accepted_inbound": policy_invoke.ALLOWED_IN,
            "denied_inbound": policy_invoke.DENIED_IN,
            "accepted_outbound": policy_invoke.ALLOWED_OUT,
            "denied_outbound": policy_invoke.DENIED_OUT,
        },
        "checks": checks,
        "raw_cli_output_retained": False,
        "raw_update_payload_retained": False,
    }
    target = root / ("large-community-" + now.strftime("%Y%m%dT%H%M%SZ") + ".json")
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    target.chmod(0o600)
    return target


peer_invoke.WORKER_EVENTS = set(peer_invoke.WORKER_EVENTS) | {
    "peer_prefixes_sent",
    "export_policy_verified",
    "large_community_verified",
}


def worker_source(expected):
    codec = (PEER_DIR / "peer_worker.py").read_text(encoding="utf-8")
    codec = codec.split('\nif __name__ == "__main__":', 1)[0]
    for path in (POLICY_DIR / "med_wire.py", POLICY_DIR / "large_community_wire.py"):
        addition = path.read_text(encoding="utf-8")
        addition = addition.replace("from __future__ import annotations\n", "")
        codec += "\n" + addition
    codec += "\nEXPECTED_LARGE_COMMUNITIES = " + repr(tuple(expected)) + "\n"
    policy = (POLICY_DIR / "peer_worker.py").read_text(encoding="utf-8")
    entrypoint = '\nif __name__ == "__main__":' + policy.split('\nif __name__ == "__main__":', 1)[1]
    codec += "\n" + policy.split('\nif __name__ == "__main__":', 1)[0]
    codec += "\n" + (POLICY_DIR / "large_community_peer_worker.py").read_text(encoding="utf-8")
    codec += entrypoint
    return codec


def run(cid: str, mode: str) -> int:
    try:
        selector, additive, expected = MODE_VALUES[mode]
    except KeyError as exc:
        raise policy_invoke.PolicyError("Unknown large-community experiment") from exc
    peer_invoke.verify_container(cid)
    proc = None
    try:
        proc = subprocess.Popen(
            peer_invoke.peer_command(cid, worker_source(expected)),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
        )
        events = peer_invoke.EventReader(proc)
        peer_invoke.next_event(events, "peer_listener_ready", 10)
        peer_invoke.next_event(events, "bgp_established", 55)
        peer_invoke.next_event(events, "peer_prefixes_sent", 5)

        accepted = False
        denied = True
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            output = policy_invoke.query(cid, policy_invoke.ALLOWED_IN)
            row, denied = policy_invoke.accepted_and_denied(output)
            if row and not denied and policy_invoke.local_exports_selected(output):
                accepted = True
                break
            time.sleep(1)
        if not accepted:
            raise policy_invoke.PolicyError(
                "inbound policy or local export candidates did not match"
            )
        peer_invoke.control(proc, "CHECK_INBOUND")
        peer_invoke.next_event(events, "export_policy_verified", 15)
        stable = policy_invoke.query(cid, policy_invoke.ALLOWED_IN)
        row, denied = policy_invoke.accepted_and_denied(stable)
        if not row or denied or not policy_invoke.local_exports_selected(stable):
            raise policy_invoke.PolicyError("policy changed before the peer withdrawal")

        peer_invoke.control(proc, "WITHDRAW")
        peer_invoke.next_event(events, "withdraw_sent", 5)
        withdrawn = False
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if policy_invoke.post_withdrawal_ok(
                policy_invoke.query(cid, policy_invoke.ALLOWED_OUT)
            ):
                withdrawn = True
                break
            time.sleep(1)
        if not withdrawn:
            raise policy_invoke.PolicyError("accepted inbound prefix remained after withdrawal")
        peer_invoke.control(proc, "FINISH")
        peer_invoke.next_event(events, "large_community_verified", 5)
        peer_invoke.next_event(events, "completed", 5)
        if proc.wait(timeout=5) != 0:
            raise policy_invoke.PolicyError("peer worker did not exit cleanly")
        saved = save_evidence(
            {
                "large_community_selector": selector,
                "large_community_mode": "additive" if additive else "replace",
                "seed_large_community": list(SEED),
                "seed_community_exported": additive and selector == "large",
                "exported_large_communities": [list(value) for value in expected],
                "other_community_attributes": False,
                "inbound_allowed_selected_via_peer": True,
                "inbound_denied_absent": True,
                "both_export_candidates_selected_locally": True,
                "outbound_exact_set": [policy_invoke.ALLOWED_OUT],
                "accepted_inbound_absent_after_withdrawal": True,
                "local_allowed_export_still_present": True,
                "local_denied_export_still_present": True,
            }
        )
        print("inbound_allow_verified")
        print("inbound_deny_verified")
        print("outbound_exact_allowlist_verified")
        print("large_community_wire_verified")
        print(f"sanitized_policy_readback_saved {saved}")
        return 0
    finally:
        if proc is not None and proc.stdin is not None:
            try:
                peer_invoke.control(proc, "ABORT")
            except Exception:
                pass
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[2] not in MODE_VALUES:
        print("Usage: large_community_invoke.py CONTAINER_ID MODE", file=sys.stderr)
        return 2
    try:
        return run(sys.argv[1], sys.argv[2])
    except (
        policy_invoke.PolicyError,
        peer_invoke.CheckError,
        OSError,
        subprocess.SubprocessError,
    ) as exc:
        detail = (
            str(exc)
            if isinstance(exc, (policy_invoke.PolicyError, peer_invoke.CheckError))
            else type(exc).__name__
        )
        print(f"EOS large-community peer check failed: {detail}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
