"""Project only the fixed static-RIP commit/readback result."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from lab.vyos.rip import report as base_report
from lab.vyos.rip_static import bundle, probe

FIXTURE = Path(__file__).resolve().parents[3] / "fixtures/research/vyos.json"
CASE_IDS = (
    "vyos-rip-static-redistribution-rfc5737-24",
    "vyos-rip-static-redistribution-rfc5737-25",
)


def _decode(index, masks):
    expected=probe.CASE_EXPECTED[index]
    fields=masks.split(",")
    if len(fields)!=len(expected):
        raise ValueError("partial readback")
    if fields[2]=="-":
        expected=expected[:2]+expected[3:]
        fields.pop(2)
    return base_report.decode_readback(",".join(fields),profile=SimpleNamespace(EXPECTED=expected))


def evidence(scratch: Path, code: int):
    packed = bundle.archive()
    if (scratch / "probe.py").read_bytes() != packed:
        raise ValueError("archive changed")
    fixture = json.loads(FIXTURE.read_bytes())
    rows = {row.get("id"): row for row in fixture if isinstance(row, dict)}
    if any(case_id not in rows for case_id in CASE_IDS):
        raise ValueError("fixed cases missing")
    candidate = probe.CANDIDATE.encode("ascii")
    expected_fixture = "".join(rows[case_id]["native"] for case_id in CASE_IDS).encode("ascii")
    if candidate != expected_fixture or tuple(rows[key]["native"] for key in CASE_IDS) != probe.CASE_CANDIDATES:
        raise ValueError("fixture drift")
    lines = (scratch / "progress").read_text(encoding="ascii").splitlines()
    if not lines or lines.pop(0) != "start " + hashlib.sha256(packed).hexdigest():
        raise ValueError("archive digest mismatch")
    milestones = ("login", "shell", "verified", "started")
    last = "start"
    for milestone in milestones:
        if not lines or lines[0] != milestone:
            break
        last = lines.pop(0)
    readbacks: list[str] = []
    reason = None
    if last == "started" and lines and lines[0].startswith("readback "):
        for case_index in range(2):
            if not lines or not lines[0].startswith(f"readback {case_index} "):
                break
            masks = lines.pop(0).split(" ", 2)[2]
            readbacks.append(_decode(case_index,masks))
            last = f"readback-{case_index}"
    if code == 0:
        if last != "readback-1" or lines != ["pass"] or len(readbacks) != 2:
            raise ValueError("incomplete two-case evidence")
    else:
        if code < 0 or len(lines) > 1:
            raise ValueError("invalid status")
        if lines and (last not in {"started", "readback-0", "readback-1"} or not lines[0].startswith("fail ") or lines[0][5:] not in probe.FAILURES):
            raise ValueError("unexpected marker")
        reason = lines[0][5:] if lines else "incomplete"
    result = {
        "schema": "opennv-vyos-ripv2-static-route-map/v1",
        "observed_utc": datetime.now(timezone.utc).isoformat(),
        "status": "pass" if code == 0 else "fail",
        "reason": reason,
        "last_step": last,
        "fixture_cases": list(CASE_IDS),
        "archive_sha256": hashlib.sha256(packed).hexdigest(),
        "candidate_sha256": {key:hashlib.sha256(rows[key]["native"].encode("ascii")).hexdigest() for key in CASE_IDS},
        "container": {"cpus": 1, "memory_gib": 3, "network": "none"},
        "guest": {"vcpus": 1, "memory_mib": 2048, "emulation": "qemu-system-x86_64 TCG"},
        "topology": "One VyOS guest with six isolated Ethernet ports and an administratively disabled test interface in each case",
        "readback_statements": sum(len(part.splitlines()) for part in readbacks),
        "omitted_interface_parents": [CASE_IDS[i] for i,part in enumerate(readbacks) if len(part.splitlines())==10],
        "commits_confirmed": len(readbacks),
        "observations": {
            "both_static_route_map_cases_committed_and_read_back": True,
            "static_redistribution_leaf_replaced_between_cases": True,
            "route_export_or_neighbor_behavior_tested": False,
        } if code == 0 else {},
    }
    return result, tuple(readbacks)


def main() -> int:
    try:
        result, readbacks = evidence(Path(sys.argv[1]), int(sys.argv[3]))
        folder = Path(sys.argv[2])
        folder.mkdir(exist_ok=True, parents=True, mode=0o700)
        folder.chmod(0o700)
        for prefix, readback in zip((24,25),readbacks,strict=False):
            with (folder / f"case-{prefix}.set").open("x", encoding="ascii") as stream:
                stream.write(readback)
        with (folder / "trial.json").open("x", encoding="ascii") as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print("VyOS static RIPv2 route-map commit/readback", result["status"])
        return 0 if result["status"] == "pass" else 1
    except (ValueError, IndexError, TypeError, OSError, KeyError):
        print("Static RIPv2 report rejected invalid evidence", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
