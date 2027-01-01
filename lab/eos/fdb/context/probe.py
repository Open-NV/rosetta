"""Isolated access/trunk static-FDB transition probe for cEOS."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from lab.eos.apis.probe import signature
from lab.eos.campaign.run import CampaignCli, CampaignError, StepError, verify_owned_container
from lab.eos.fdb.context.frames import COUNT, RECEIVERS

WORKER = Path(__file__).with_name("frames.py")
MAC = "0200.0000.0010"
CONTROL = "0200.0000.00fe"
VLAN100 = "vlan 100"
VLAN101 = "vlan 101"
VLAN999 = "vlan 999"

BASELINE = (
    ("vlan", VLAN100),
    ("global", "exit"),
    ("vlan", VLAN101),
    ("global", "exit"),
    ("vlan", VLAN999),
    ("global", "exit"),
    ("interface", "interface Ethernet2"),
    ("interface", "switchport"),
    ("interface", "switchport mode access"),
    ("interface", "switchport access vlan 100"),
    ("global", "exit"),
    ("interface", "interface Ethernet3"),
    ("interface", "switchport"),
    ("interface", "switchport mode access"),
    ("interface", "switchport access vlan 100"),
    ("global", "exit"),
    ("interface", "interface Ethernet4"),
    ("interface", "switchport"),
    ("interface", "switchport mode trunk"),
    ("interface", "switchport trunk native vlan 999"),
    ("interface", "switchport trunk allowed vlan 100,999"),
    ("global", "exit"),
    ("interface", "interface Ethernet5"),
    ("interface", "switchport"),
    ("interface", "switchport mode access"),
    ("interface", "switchport access vlan 101"),
)
STATIC_ACCESS = ("global", f"mac address-table static {MAC} vlan 100 interface ethernet 3")
STATIC_TRUNK = ("global", f"mac address-table static {MAC} vlan 100 interface Ethernet4")
REMOVE = ("global", f"no mac address-table static {MAC} vlan 100")
PHASES = {
    "baseline": BASELINE,
    "access-pinned": (STATIC_ACCESS,),
    "access-removed": (REMOVE,),
    "trunk-pinned": (STATIC_TRUNK,),
    "trunk-removed": (REMOVE,),
}

_VLANS = {100, 101, 999}


def vlans(line: str) -> list[int]:
    if not re.fullmatch(r"vlan (?:100(?:-101)?|101|999)(?:,(?:100(?:-101)?|101|999)){0,2}", line):
        return []
    return [
        n
        for item in line[5:].split(",")
        for n in ([100, 101] if item == "100-101" else [int(item)])
    ]


_INTERFACE_LINES = {
    "Ethernet2": {"switchport", "switchport mode access", "switchport access vlan 100"},
    "Ethernet3": {"switchport", "switchport mode access", "switchport access vlan 100"},
    "Ethernet4": {
        "switchport",
        "switchport mode trunk",
        "switchport trunk native vlan 999",
        "switchport trunk allowed vlan 100,999",
    },
    "Ethernet5": {"switchport", "switchport mode access", "switchport access vlan 101"},
}
_FDB = re.compile(
    r"^mac address-table static 0200\.0000\.0010 vlan 100 interface (?:Et(?:hernet)? ?)([34])$",
    re.IGNORECASE,
)


def project(output: str) -> dict:
    """Keep only this plan's VLAN, interface and exact static FDB lines."""
    selected: list[str] = []
    unexpected = 0
    parent: str | None = None
    for raw in output.splitlines():
        stripped = raw.strip()
        if not stripped or stripped == "!":
            parent = None
            continue
        if not raw[0].isspace():
            parent = None
            if vlans(stripped) or _FDB.fullmatch(stripped):
                selected.append(stripped)
            elif stripped.startswith("interface "):
                candidate = stripped.removeprefix("interface ")
                if candidate in _INTERFACE_LINES:
                    parent = candidate
                    selected.append(stripped)
            elif (stripped.startswith("mac address-table static ") and MAC in stripped.lower()) or (
                stripped.startswith("vlan ") and re.search(r"\b(?:100|101|999)\b", stripped)
            ):
                unexpected += 1
        elif parent:
            if stripped in _INTERFACE_LINES[parent]:
                selected.append("   " + stripped)
            elif stripped.startswith(("switchport", "no switchport")):
                unexpected += 1
    return {"lines": selected, "unexpected": unexpected}


def table(output: str) -> dict:
    """Return only the exact synthetic MAC/VLAN row and recognized egress."""
    ports = []
    matches = 0
    for line in output.splitlines():
        if not re.search(r"\b0200\.0000\.0010\b", line, re.IGNORECASE):
            continue
        m = re.fullmatch(
            r"\s*\*?\s*100\s+0200\.0000\.0010\s+STATIC\s+Et(?:hernet)?([34])"
            r"(?:\s+(?:0|-)(?:\s+(?:-|Never|N/A|[0-9:]+(?:\.[0-9]+)?(?:\s+ago)?))?)?\s*",
            line,
            re.IGNORECASE,
        )
        matches += 1
        ports.append("Ethernet" + m[1] if m else "unsupported")
    return {"matches": matches, "ports": ports}


def validate_measurement(result: object) -> dict:
    if type(result) is not dict or set(result) != {
        "sent_per_destination",
        "unexpected",
        "received",
    }:
        raise ValueError("unknown frame measurement")
    if type(result["sent_per_destination"]) is not int or result["sent_per_destination"] != COUNT:
        raise ValueError("invalid transmission count")
    if type(result["unexpected"]) is not int or result["unexpected"] < 0:
        raise ValueError("invalid duplicate or unexpected frame count")
    received = result["received"]
    if type(received) is not dict or set(received) != {"target", "control"}:
        raise ValueError("invalid destination observations")
    for destination in received.values():
        if type(destination) is not dict or set(destination) != set(RECEIVERS):
            raise ValueError("invalid receiver set")
        for port in destination.values():
            if type(port) is not dict or set(port) != {"untagged", "vlan100", "other_tagged"}:
                raise ValueError("invalid receive classes")
            if any(type(value) is not int or not 0 <= value <= COUNT for value in port.values()):
                raise ValueError("invalid receive count")
    return result


def measure(cid: str) -> dict:
    verify_owned_container(cid)
    proc = subprocess.run(
        ["docker", "exec", "-i", cid, "python3", "-"],
        capture_output=True,
        timeout=16,
        input=WORKER.read_bytes(),
        check=False,
    )
    if proc.returncode:
        raise CampaignError("private frame worker failed")
    return validate_measurement(json.loads(proc.stdout))


def _command(cli: CampaignCli, mode: str, command: str) -> None:
    cli.command(command, mode, retries=0)


def apply(cli: CampaignCli, steps: tuple[tuple[str, str], ...]) -> list:
    try:
        for mode, command in steps:
            _command(cli, mode, command)
        return ["accepted"]
    except StepError as error:
        if error.category != "cli_rejected":
            raise
        return ["rejected", error.reason]


def expected_counts(phase: str) -> dict:
    """Canonical frame topology. Receiver maps have untagged/VLAN100/other counts."""
    flood = {
        "labsw3": {"untagged": COUNT, "vlan100": 0, "other_tagged": 0},
        "labsw4": {"untagged": 0, "vlan100": COUNT, "other_tagged": 0},
        "labsw5": {"untagged": 0, "vlan100": 0, "other_tagged": 0},
    }
    empty = {port: {"untagged": 0, "vlan100": 0, "other_tagged": 0} for port in RECEIVERS}
    if phase in {"baseline", "access-removed", "trunk-removed"}:
        target = flood
    elif phase == "access-pinned":
        target = {**empty, "labsw3": {"untagged": COUNT, "vlan100": 0, "other_tagged": 0}}
    elif phase == "trunk-pinned":
        target = {**empty, "labsw4": {"untagged": 0, "vlan100": COUNT, "other_tagged": 0}}
    else:
        raise ValueError("unknown transition phase")
    return {"target": target, "control": flood}


def check_phase(phase: str, readback: dict, fdb_table: dict, frames: dict) -> None:
    if (
        type(readback) is not dict
        or set(readback) != {"lines", "unexpected"}
        or type(readback["unexpected"]) is not int
        or readback["unexpected"] != 0
        or type(readback["lines"]) is not list
        or not all(type(line) is str for line in readback["lines"])
    ):
        raise CampaignError("unexpected switching configuration line")
    lines = readback["lines"]
    if project("\n".join(lines)) != readback:
        raise CampaignError("unrecognized projection data")
    expected_entry = {"access-pinned": ["Ethernet3"], "trunk-pinned": ["Ethernet4"]}.get(phase, [])
    vlan_ids = []
    ports = {}
    static = []
    parent = None
    for line in lines:
        if line.startswith("interface "):
            parent = line[10:]
            if parent in ports:
                raise CampaignError("duplicate interface")
            ports[parent] = set()
        elif line.startswith("   ") and parent:
            if line.strip() in ports[parent]:
                raise CampaignError("duplicate interface command")
            ports[parent].add(line.strip())
        elif match := _FDB.fullmatch(line):
            static.append("Ethernet" + match[1])
        else:
            vlan_ids.extend(vlans(line))
    if (
        sorted(vlan_ids) != sorted(_VLANS)
        or ports.keys() != _INTERFACE_LINES.keys()
        or any(
            not (commands - {"switchport", "switchport mode access"}) <= ports[port]
            for port, commands in _INTERFACE_LINES.items()
        )
    ):
        raise CampaignError("VLAN or port membership readback mismatch")
    if static != expected_entry:
        raise CampaignError("incorrect static MAC configuration")
    if (
        type(fdb_table) is not dict
        or type(fdb_table.get("matches")) is not int
        or fdb_table != {"matches": len(expected_entry), "ports": expected_entry}
    ):
        raise CampaignError("static MAC table mismatch")
    validate_measurement(frames)
    if frames["unexpected"] or frames["received"] != expected_counts(phase):
        raise CampaignError("forwarding observation mismatch")


def run(cid: str, output: Path, *, portable: bool = False) -> None:
    if not re.fullmatch(r"[0-9a-f]{64}", cid) or output.exists():
        raise ValueError("expected immutable guest ID and new report path")
    verify_owned_container(cid)
    worker_bytes = WORKER.read_bytes()
    phases = PHASES
    report = {}
    if portable:
        from lab.eos.ethernet_security.probe import status as switchport_status
        from lab.eos.fdb.context.portable import QUERIES, build

        phases, report["conversions"] = build(PHASES)
    report.update(
        {
            "plan_sha256": signature(phases),
            "worker_sha256": hashlib.sha256(worker_bytes).hexdigest(),
            "complete": False,
            "phases": {},
        }
    )
    cli = CampaignCli(cid, time.monotonic() + 360)
    try:
        _command(cli, "exec", "terminal length 0")
        original = cli.command("show running-config", "exec", retries=0)
        if project(original)["unexpected"] or any(
            not line.startswith("interface ") for line in project(original)["lines"]
        ):
            raise CampaignError("context collision in fresh guest")
        report["preflight"] = True
        for phase, paths in phases.items():
            result = {"commands": []}
            report["phases"][phase] = result
            _command(cli, "global", "configure")
            try:
                status = apply(cli, paths)
            finally:
                _command(cli, "exec", "end")
            result["commands"].append(status)
            if status[0] != "accepted":
                raise CampaignError("fixed FDB transition command was rejected")
            if phase == "baseline":
                time.sleep(70)
            for attempt in ("first", "repeat"):
                time.sleep(2)
                raw = cli.command("show running-config", "exec", retries=0)
                projection = project(raw)
                result[attempt] = {"config": projection}
                if portable:
                    result[attempt]["ports"] = switchport_status(cli, QUERIES)
                result[attempt]["table"] = table(
                    cli.command("show mac address-table static", "exec", retries=0)
                )
                result[attempt]["frames"] = measure(cid)
        report["complete"] = True
    finally:
        cli.close()
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x", encoding="ascii") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[3:] not in ([], ["--openconfig"]):
        raise SystemExit(2)
    run(sys.argv[1], Path(sys.argv[2]), portable=len(sys.argv) == 4)
