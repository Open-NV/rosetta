"""Read back isolated EOS Ethernet1 edge and spanning-tree guard settings."""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lab.eos.campaign.run import CampaignCli, CampaignError, StepError, verify_owned_container

PHASES = {
    "access_edge_bpdu_on": (
        "switchport mode access",
        "switchport access vlan 53",
        "spanning-tree portfast edge",
        "spanning-tree bpduguard enable",
    ),
    "bpdu_guard_disable": ("spanning-tree bpduguard disable",),
    "remove_edge_and_bpdu": (
        "no spanning-tree portfast",
        "no spanning-tree bpduguard",
    ),
    "root_guard": ("spanning-tree guard root",),
    "remove_root_guard": ("no spanning-tree guard",),
    "loop_guard": ("spanning-tree guard loop",),
    "remove_loop_guard": ("no spanning-tree guard",),
}
FILTER_PHASES = {
    "filter_on": (
        "switchport mode access",
        "switchport access vlan 53",
        "spanning-tree bpdufilter enable",
    ),
    "filter_off": ("spanning-tree bpdufilter disable",),
    "filter_inherit": ("no spanning-tree bpdufilter",),
    "guard_none": ("spanning-tree guard none",),
    "guard_inherit": ("no spanning-tree guard",),
}
PLANS = {"stp-guard": PHASES, "stp-filter": FILTER_PHASES}
DIGESTS = {
    name: hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()
    for name, plan in PLANS.items()
}
BASE = {"interface Ethernet1", "   switchport mode access", "   switchport access vlan 53"}
EXPECTED = {
    "access_edge_bpdu_on": {"   spanning-tree portfast edge", "   spanning-tree bpduguard enable"},
    "bpdu_guard_disable": {"   spanning-tree portfast edge", "   spanning-tree bpduguard disable"},
    "remove_edge_and_bpdu": set(),
    "root_guard": {"   spanning-tree guard root"},
    "remove_root_guard": set(),
    "loop_guard": {"   spanning-tree guard loop"},
    "remove_loop_guard": set(),
    "filter_on": {"   spanning-tree bpdufilter enable"},
    "filter_off": {"   spanning-tree bpdufilter disable"},
    "filter_inherit": set(),
    "guard_none": {"   spanning-tree guard none"},
    "guard_inherit": set(),
}
ALLOWED = BASE.union(*EXPECTED.values(), {"   spanning-tree portfast"})


def select(text: str) -> dict:
    """Keep only recognized Ethernet1 settings and count other STP lines."""
    selected: list[str] = []
    unknown = 0
    in_interface = False
    headers = 0
    ended = banner = False
    for raw in text.splitlines():
        if banner:
            banner = raw != "EOF"
            continue
        if ended and raw.strip():
            raise CampaignError("Unexpected text after configuration")
        if raw.startswith("banner "):
            banner = True
            in_interface = False
            continue
        if raw == "end":
            ended = True
            in_interface = False
            continue
        if raw == "interface Ethernet1":
            in_interface = True
            headers += 1
            selected.append(raw)
            continue
        if raw and not raw[0].isspace():
            in_interface = False
        if not in_interface or not raw.strip():
            continue
        if raw in ALLOWED:
            selected.append(raw)
        elif raw.strip().startswith(
            ("spanning-tree ", "switchport mode ", "switchport access vlan ")
        ):
            unknown += 1
    if not ended or banner or headers != 1 or len(set(selected)) != len(selected):
        raise CampaignError("Incomplete or duplicate Ethernet1 configuration")
    return {"lines": selected, "unknown": unknown}


def status(text):
    fields = {}
    for line in text.splitlines():
        key, _, value = line.strip().partition(":")
        value = value.strip()
        if key in fields:
            raise CampaignError("Duplicate switchport status field")
        if key in ("Administrative Mode", "Operational Mode") and value.lower() in (
            "static access",
            "access",
            "trunk",
            "down",
        ):
            fields[key] = value.lower()
        elif key == "Access Mode VLAN" and re.fullmatch(r"53(?: \(VLAN0*53\))?", value, re.I):
            fields[key] = "53"
    return fields


def counts(report: dict, mode_name="stp-guard") -> tuple[int, int]:
    phases = PLANS[mode_name]
    if (
        set(report) != {"plan", "baseline", "phases"}
        or report["plan"] != DIGESTS[mode_name]
        or report["baseline"] != {"lines": ["interface Ethernet1"], "unknown": 0}
        or list(report["phases"]) != list(phases)
    ):
        raise ValueError("Invalid STP guard experiment")
    passed = 0
    for name, commands in phases.items():
        row = report["phases"][name]
        if set(row) != {"commands", "first", "repeat"} or len(row["commands"]) != len(commands):
            raise ValueError("Incomplete STP guard phase")
        if not isinstance(row["commands"], list) or not set(row["commands"]) <= {
            "accepted",
            "rejected",
        }:
            raise ValueError("Invalid STP guard command result")
        ok = "rejected" not in row["commands"]
        for key in ("first", "repeat"):
            snapshot = row[key]
            if (
                set(snapshot) != {"lines", "unknown", "switchport"}
                or type(snapshot["unknown"]) is not int
                or snapshot["unknown"] < 0
                or not isinstance(snapshot["lines"], list)
            ):
                raise ValueError("Unrecognized STP guard snapshot")
            actual = snapshot["lines"]
            if not actual or actual[0] != "interface Ethernet1":
                raise ValueError("Missing Ethernet1 header")
            if any(line not in ALLOWED for line in actual) or len(set(actual)) != len(actual):
                raise ValueError("Unexpected Ethernet1 command")
            port = snapshot["switchport"]
            if (
                not isinstance(port, dict)
                or not set(port) <= {"Administrative Mode", "Operational Mode", "Access Mode VLAN"}
                or any(
                    value
                    not in (
                        {"53"}
                        if key == "Access Mode VLAN"
                        else {"static access", "access", "trunk", "down"}
                    )
                    for key, value in port.items()
                )
            ):
                raise ValueError("Unexpected status field")
            mode = port.get("Administrative Mode")
            if (
                mode not in {"static access", "access"}
                or mode != port.get("Operational Mode")
                or port.get("Access Mode VLAN") != "53"
            ):
                ok = False
            # An access port can omit its default mode from running-config.
            ok &= not snapshot["unknown"] and set(actual) | {"   switchport mode access"} == (
                BASE | EXPECTED[name]
            )
        passed += int(ok)
    return passed, len(phases)


def run(cid: str, out: Path) -> None:
    mode_name = out.parent.name
    phases = PLANS[mode_name]
    if not re.fullmatch(r"[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected an owned guest and fresh output")
    verify_owned_container(cid)
    cli = CampaignCli(cid, time.monotonic() + 300)
    try:
        cli.command("terminal length 0", "exec", retries=0)

        def read() -> dict:
            return select(cli.command("show running-config", "exec", retries=0))

        baseline = read()
        if baseline != {"lines": ["interface Ethernet1"], "unknown": 0}:
            raise CampaignError("STP guard probe requires a clean Ethernet1")
        report = {"plan": DIGESTS[mode_name], "baseline": baseline, "phases": {}}
        for name, commands in phases.items():
            row = {"commands": []}
            cli.command("configure", "global", retries=0)
            cli.command("interface Ethernet1", "interface", retries=0)
            for command in commands:
                try:
                    cli.command(command, "interface", retries=0)
                except StepError as exc:
                    if exc.category != "cli_rejected":
                        raise
                    row["commands"].append("rejected")
                else:
                    row["commands"].append("accepted")
            cli.command("end", "exec", retries=0)
            for key in ("first", "repeat"):
                time.sleep(1)
                row[key] = read()
                row[key]["switchport"] = status(
                    cli.command("show interfaces Ethernet1 switchport", "exec", retries=0)
                )
            report["phases"][name] = row
        counts(report, mode_name)
        with out.open("x", encoding="ascii") as stream:
            stream.write(json.dumps(report, indent=2) + "\n")
    finally:
        cli.close()


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
