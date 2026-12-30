"""Read the pinned, redacted C8000V management projection."""

import hashlib
import re
from pathlib import Path

from . import replay_routing

PLAN = Path(__file__).with_name("management.psv")
PLAN_SHA256 = "437d2577adf5cb1cf61074eba83c9e77e08703704d5d44da3e6af0144b98b233"
SETUP = (
    "monitor capture LAB-CAP interface GigabitEthernet 1 both",
    "monitor capture LAB-CAP match ipv4 host 192.0.2.10 host 198.51.100.10",
    "monitor capture LAB-CAP buffer circular size 10",
)
_SETUP_STATUS = {"accepted", "rejected", "error"}
_PARAM_STATUS = {"absent", "input", "alias"}


def plan():
    """Return the pinned five-column management plan as split rows."""
    data = PLAN.read_bytes()
    if hashlib.sha256(data).hexdigest() != PLAN_SHA256:
        raise ValueError("unrecognized management plan")
    rows = [line.split("|") for line in data.decode("ascii").splitlines()]
    if not rows or any(len(row) != 5 for row in rows):
        raise ValueError("invalid management plan")
    return rows


def _epc(rows):
    if len(rows) != 4:
        raise ValueError("incomplete management EPC projection")
    setup_row, first_row, second_row, cleanup_row = rows
    if setup_row[0] != "setup" or len(setup_row) != 4:
        raise ValueError("invalid management EPC setup")
    if not set(setup_row[1:]) <= _SETUP_STATUS:
        raise ValueError("invalid management EPC command status")
    snapshots = []
    for row in (first_row, second_row):
        if len(row) != 6 or row[0] not in {"first", "second"}:
            raise ValueError("invalid management EPC snapshot")
        _, *fields = row
        params = fields[:3]
        if not re.fullmatch("0|[1-9][0-9]{0,5}", fields[3]) or fields[4] not in {"0", "1"}:
            raise ValueError("invalid management EPC counts")
        other, diagnostic = map(int, fields[3:])
        if not set(params) <= _PARAM_STATUS or "alias" in params[1:]:
            raise ValueError("invalid management EPC snapshot values")
        snapshots.append({"parameters": params, "other": other, "diagnostic": bool(diagnostic)})
    if first_row[0] != "first" or second_row[0] != "second":
        raise ValueError("invalid management EPC snapshot order")
    if len(cleanup_row) != 2 or cleanup_row[0] != "cleanup" or cleanup_row[1] not in _SETUP_STATUS:
        raise ValueError("invalid management EPC cleanup")

    matching = snapshots[0] == snapshots[1]
    commands = []
    for index, command in enumerate(SETUP):
        status = setup_row[index + 1]
        observed = snapshots[0]["parameters"][index] if matching else None
        commands.append(
            {
                "command": command,
                "status": status,
                "observed": observed,
                "confirmed": status == "accepted"
                and matching
                and observed in {"input", "alias"}
                and not snapshots[0]["diagnostic"]
                and not snapshots[0]["other"],
            }
        )
    return {
        "commands": commands,
        "first": snapshots[0],
        "second": snapshots[1],
        "matching": matching,
        "other": snapshots[0]["other"] + snapshots[1]["other"],
        "cleanup": cleanup_row[1],
    }


def replay(path):
    """Return ``(observed, epc)`` from a complete selected management capture."""
    data = Path(path).read_bytes()
    steps = plan()
    lines = data.splitlines(keepends=True)
    if len(lines) != len(steps) + 4 or any(not line.endswith(b"\n") for line in lines):
        raise ValueError("incomplete management capture")
    declaration_data = b"".join(lines[: len(steps)])
    declaration_rows = [
        line.decode("ascii").rstrip("\n").split("|") for line in lines[: len(steps)]
    ]
    if any(len(row) != 6 or row[2] != "absent" for row in declaration_rows):
        raise ValueError("preexisting management declaration")
    observed = replay_routing.replay_rows(declaration_data, steps, transport=True)
    epc_rows = [line.decode("ascii").rstrip("\n").split("|") for line in lines[len(steps) :]]
    return observed, _epc(epc_rows)


def selected(path):
    """Reconstruct only complete, confirmed paths. The account is a redacted stub."""
    observed, _ = replay(path)
    lines = []
    for name, parent, *_ in plan():
        if text := observed[name]["observed"]:
            lines.append(("" if parent == "-" else " ") + text + "\n")
    return "".join(lines)


def capture_parameters(path):
    """Return an inert plan only when both reads confirm every command."""
    _, epc = replay(path)
    lines = []
    for entry in epc["commands"]:
        if not entry["confirmed"]:
            return None
        text = entry["command"]
        if entry["observed"] == "alias":
            text = text.replace("GigabitEthernet 1", "GigabitEthernet1")
        lines.append(text + "\n")
    return "".join(lines)
