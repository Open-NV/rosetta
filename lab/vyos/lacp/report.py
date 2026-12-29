"""Validate one isolated VyOS 802.3ad trial and emit bounded evidence."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

REFERENCE_DIR = Path(__file__).resolve().parent
FAILURES = frozenset(
    {
        "preflight",
        "preflight_interfaces",
        "preflight_addresses",
        "preflight_routes",
        "preflight_namespace",
        "preflight_bond",
        "namespace",
        "peer_setup",
        "configure",
        "commit",
        "readback",
        "bond_baseline",
        "ping_base",
        "member_down",
        "switch_timeout",
        "ping_down",
        "member_restore",
        "ping_restore",
        "cleanup",
        "counter_validation",
        "internal",
        "carrier",
        "negotiation",
        "traffic",
        "peer_cleanup",
    }
)
READBACK = "readback 1,1,1,1,1,1,1,1"
PHASES = ("both", "loss0", "restored0", "loss1", "restored1")


def decode(
    progress: str, probe_sha256: str, return_code: int, *, paired=False, actors=False
) -> dict:
    if (
        not re.fullmatch(r"[0-9a-f]{64}", probe_sha256)
        or type(return_code) is not int
        or return_code < 0
    ):
        raise ValueError("invalid probe identity")
    rows = progress.splitlines()
    if not rows or rows.pop(0) != "start " + probe_sha256:
        raise ValueError("probe identity mismatch")

    milestones = ("login", "shell", "verified", "started")
    last_step = "start"
    for milestone in milestones:
        if rows and rows[0] == milestone:
            rows.pop(0)
            last_step = milestone
        else:
            break

    result = {
        "status": "incomplete",
        "reason": "incomplete",
        "last_step": last_step,
        "probe_sha256": probe_sha256,
        "configuration_readback_verified": False,
        "readback_statement_count": 0,
        "observations": [],
        "metrics": {},
    }
    if last_step == "started" and rows and rows[0].startswith("readback "):
        if rows.pop(0) != READBACK:
            raise ValueError("readback mismatch")
        result["configuration_readback_verified"] = True
        result["readback_statement_count"] = 8
        result["last_step"] = "readback"

    if paired:
        result["confirmed_carrier_events"] = []
    phase_index = 0
    observations = []
    metrics = {}
    while result["configuration_readback_verified"] and phase_index < len(PHASES) and rows:
        phase = PHASES[phase_index]
        if paired and phase_index:
            if rows[0] != f"carrier {phase}":
                break
            rows.pop(0)
            result["confirmed_carrier_events"].append(phase)
            if not rows:
                break
        capture = actors and phase in {"loss0", "loss1"}
        suffix = r" ((?:[0-9]{1,3}|-))" * 4 if capture else ""
        match = re.fullmatch(rf"{phase} (3) (3)" + suffix, rows[0])
        if not match:
            break
        rows.pop(0)
        outbound, inbound = int(match[1]), int(match[2])
        metrics[f"{phase}_local_to_peer"] = outbound
        metrics[f"{phase}_peer_to_local"] = inbound
        observations.append(
            {
                "phase": phase,
                "selected_local_members": {"loss0": [1], "loss1": [0]}.get(phase, [0, 1]),
                "local_to_peer_replies": outbound,
                "peer_to_local_replies": inbound,
                "both_endpoints_synchronized_collecting_distributing": True,
            }
        )
        if capture:
            states = [int(value) if value != "-" else None for value in match.groups()[2:]]
            if any(state is not None and (state > 255 or state & 0x30) for state in states):
                raise ValueError("withdrawn port state inconsistent")
            observations[-1]["withdrawn_actor_states"] = {
                "before": {"local": states[0], "peer": states[1]},
                "after": {"local": states[2], "peer": states[3]},
            }
        result["last_step"] = phase
        phase_index += 1
    result["observations"] = observations
    result["metrics"] = metrics

    if paired and rows and rows[0].startswith("diag "):
        diag = re.fullmatch(r"diag (\d{1,3}) ([0129]) ([0-3]) ([0129]) ([0-3])", rows.pop(0))
        if (
            not diag
            or rows != ["fail negotiation"]
            or not result["configuration_readback_verified"]
        ):
            raise ValueError("invalid state diagnostic")
        result["diagnostic"] = dict(
            zip(
                ("projection_line", "local_count", "local_up_mask", "peer_count", "peer_up_mask"),
                map(int, diag.groups()),
                strict=True,
            )
        )
    if rows and len(rows) == 1 and rows[0] == "pass":
        if (
            return_code != 0
            or phase_index != len(PHASES)
            or not result["configuration_readback_verified"]
        ):
            raise ValueError("incomplete LACP success evidence")
        result.update(status="pass", reason=None, last_step="complete")
        result["both_endpoints_synchronized_collecting_distributing"] = True
    elif rows and len(rows) == 1 and rows[0].startswith("fail "):
        reason = rows[0][5:]
        if return_code == 0 or reason not in FAILURES:
            raise ValueError("unrecognized failure stage")
        result.update(status="fail", reason=reason)
    elif rows:
        raise ValueError("invalid progress suffix")
    return result


def build_report(scratch: Path, return_code: int) -> dict:
    progress = (scratch / "progress").read_text(encoding="ascii")
    scratch_probe = scratch / "probe.py"
    probe_sha256 = hashlib.sha256(scratch_probe.read_bytes()).hexdigest()
    bundle_path = REFERENCE_DIR / "bundle.py"
    spec = importlib.util.spec_from_file_location("_vyos_lacp_bundle", bundle_path)
    if spec is None or spec.loader is None:
        raise ValueError("probe bundle unavailable")
    bundle = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bundle)
    expected_probe = bundle.archive()
    if not isinstance(expected_probe, bytes) or scratch_probe.read_bytes() != expected_probe:
        raise ValueError("probe identity changed")
    candidate = (REFERENCE_DIR / "candidate.set").read_bytes()
    candidate.decode("ascii", errors="strict")
    return {
        "schema": "opennv-vyos-lacp-8023ad-single-guest/v3",
        **decode(progress, probe_sha256, return_code, paired=True, actors=True),
        "stimulus": "QEMU set_link on both endpoints of one private link at a time",
        "carrier_script_sha256": hashlib.sha256(
            (REFERENCE_DIR / "carrier.tcl").read_bytes()
        ).hexdigest(),
        "candidate_sha256": hashlib.sha256(candidate).hexdigest(),
        "iso": "vyos-2026.12.24-0014-rolling-generic-amd64.iso",
        "iso_sha256": "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7",
        "pings_per_direction": 3,
        "virtio_advertised_mbps": 1000,
        "virtio_advertised_duplex": "full",
        "topology_script_sha256": hashlib.sha256(
            (REFERENCE_DIR.parent / "macsec/run.exp").read_bytes()
        ).hexdigest(),
        "guest": {"vcpus": 1, "memory_mib": 2048, "emulation": "qemu-system-x86_64 TCG"},
        "container": {"network": "none", "cpus": 1, "memory_gib": 3},
        "topology": "one VyOS guest with two bonded members and two peer ports on private guest-only links",
        "physical_failover_asserted": False,
        "physical_interfaces_or_identifiers_exported": False,
        "observed_utc": datetime.now(UTC).isoformat(),
    }


def main() -> int:
    if len(sys.argv) != 4:
        print("Usage: report.py SCRATCH OUTPUT_DIR RETURN_CODE", file=sys.stderr)
        return 2
    try:
        scratch, output = Path(sys.argv[1]), Path(sys.argv[2])
        return_code = int(sys.argv[3])
        if not scratch.is_dir():
            raise ValueError("scratch unavailable")
        report = build_report(scratch, return_code)
        output.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (output / "trial.json").open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print("VyOS LACP 802.3ad trial", report["status"])
        return 0 if report["status"] == "pass" else 1
    except (OSError, ValueError, TypeError, KeyError):
        print("LACP report rejected incomplete or invalid evidence", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
