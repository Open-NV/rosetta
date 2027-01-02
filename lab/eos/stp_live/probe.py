"""Check an IOS XE to EOS edge port against a real, isolated Linux bridge."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.apis.probe import signature
from lab.eos.campaign.run import CampaignCli, CampaignError, verify_owned_container

SAMPLE = Path(__file__).resolve().parents[3] / "fixtures/devices/stp"
WORKER = Path(__file__).with_name("peer.py")
PORT = "interface Ethernet2"
EDGE = "spanning-tree portfast edge"
GUARD = "spanning-tree bpduguard "
GLOBAL = "spanning-tree edge-port bpduguard default"
FILTER = "spanning-tree edge-port bpdufilter default"
ACCESS = ("switchport", "switchport mode access", "switchport access vlan 53", EDGE)
PROTECTED = (PORT, *ACCESS, GUARD + "enable")
RESET = ((PORT, "shutdown"), (PORT, "no shutdown"))
SETUP = (
    ("vlan 53",),
    ("vlan 54",),
    PROTECTED,
    ("interface Ethernet3", *ACCESS),
    ("interface Ethernet4", *ACCESS),
    ("interface Ethernet6", *ACCESS[:2], "switchport access vlan 54", EDGE),
)
# Each peer is removed before any recovery or reconfiguration.
PHASES = {
    "translated": SETUP,
    "explicit": (),
    "recovered": RESET,
    "override": ((GLOBAL,), (PORT, GUARD + "disable")),
    "inherited": ((PORT, "no spanning-tree bpduguard"), *RESET),
    "restored": RESET,
    "global-filter": (("no " + GLOBAL,), (FILTER,)),
    "defaults-removed": (("no " + FILTER,),),
}
WITH_BRIDGE = {"explicit", "override", "inherited"}
BLOCKED = {"explicit", "inherited"}


def translated():
    from opennv_rosetta import parse, translate
    from opennv_rosetta.openconfig import from_openconfig, to_openconfig

    source = parse("iosxe", (SAMPLE / "iosxe.cfg").read_text())
    tree = to_openconfig(source, platform="iosxe")
    if tree != json.loads((SAMPLE / "openconfig.json").read_text()):
        raise ValueError("Unexpected OpenConfig translation")
    model = from_openconfig(
        tree, platform="eos", interface_map={"GigabitEthernet1/0/9": "Ethernet2"}
    )
    commands = tuple(
        line.strip()
        for line in translate("eos", model).splitlines()
        if line.strip() not in {"", "!"}
    )
    if commands != PROTECTED:
        raise ValueError("Translation differs from fixed lab plan")
    return commands


def peer(cid, action):
    verify_owned_container(cid)
    if action not in {"test", "on", "off"}:
        raise ValueError("Unsupported bridge test")
    result = subprocess.run(
        ["docker", "exec", "-i", cid, "python3", "-", action],
        input=WORKER.read_bytes(),
        capture_output=True,
        timeout=25,
    )
    if result.returncode:
        print(result.stderr.decode("utf-8", "replace"), file=sys.stderr)
        raise CampaignError("Isolated peer failure")
    return json.loads(result.stdout)


def settings(raw, *, globals_allowed=(), port_allowed=()):
    selected = []
    port = False
    found = 0
    end = False
    banner = False
    for line in raw.splitlines():
        if banner:
            banner = line != "EOF"
            continue
        if end and line.strip():
            raise CampaignError("Unexpected content after configuration")
        if line.startswith("banner "):
            banner = True
            port = False
            continue
        if line and not line[0].isspace():
            port = line == PORT
            found += int(port)
            if line == "end":
                end = True
            elif line in {GLOBAL, FILTER, *globals_allowed}:
                selected.append(line)
            elif globals_allowed and line.startswith(
                ("errdisable recovery", "no errdisable recovery")
            ):
                raise CampaignError("Unexpected recovery setting")
            elif line.startswith(("spanning-tree ", "no spanning-tree ")) and "bpdu" in line:
                raise CampaignError("Unexpected global BPDU setting")
        elif port and line.strip():
            cmd = line.strip()
            if cmd in {*ACCESS, GUARD + "enable", GUARD + "disable", *port_allowed}:
                selected.append(cmd)
            elif cmd.startswith(("switchport", "spanning-tree", "no ", "shutdown")):
                raise CampaignError("Unexpected test port setting")
    if found != 1 or not end or banner or len(set(selected)) != len(selected):
        raise CampaignError("Incomplete switch configuration")
    return sorted(selected)


def port_status(text):
    matches = re.findall(
        r"(?im)^[ \t]*Et(?:hernet)?2[ \t]+(connected|notconnect|errdisabled|disabled|inactive)[ \t]+53(?:[ \t]|$)",
        text,
    )
    if len(matches) != 1:
        raise CampaignError("Ambiguous Ethernet2 status")
    return matches[0].lower()


def expected_settings(name):
    lines = [ACCESS[2], EDGE]
    if name in {"translated", "explicit", "recovered"}:
        lines.append(GUARD + "enable")
    if name in {"override", "inherited", "restored"}:
        lines.append(GLOBAL)
    if name == "override":
        lines.append(GUARD + "disable")
    if name == "global-filter":
        lines.append(FILTER)
    return sorted(lines)


def counts(report):
    if (
        set(report) != {"plan", "peer", "phases"}
        or report["plan"] != signature(PHASES)
        or report["peer"] != hashlib.sha256(WORKER.read_bytes()).hexdigest()
        or list(report["phases"]) != list(PHASES)
    ):
        raise ValueError("Unexpected bridge experiment")
    passed = 0
    for name, row in report["phases"].items():
        if (
            set(row) != {"before", "after", "status", "bpdu_sent", "detached", "received"}
            or any(
                not isinstance(row[key], list)
                or any(
                    cmd not in {*ACCESS, GLOBAL, FILTER, GUARD + "enable", GUARD + "disable"}
                    for cmd in row[key]
                )
                for key in ("before", "after")
            )
            or type(row["bpdu_sent"]) is not int
            or not 0 <= row["bpdu_sent"] <= 10
            or type(row["detached"]) is not bool
            or row["status"]
            not in {"connected", "errdisabled", "notconnect", "inactive", "disabled"}
            or not isinstance(row["received"], list)
            or len(row["received"]) != 3
            or not all(type(n) is int and 0 <= n <= 4 for n in row["received"])
        ):
            raise ValueError("Invalid bridge observation")
        blocked = name in BLOCKED
        passed += int(
            row["before"] == row["after"] == expected_settings(name)
            and row["status"] == ("errdisabled" if blocked else "connected")
            and row["received"] == [0 if blocked else 4, 4, 0]
            and (row["bpdu_sent"] > 0) == (name in WITH_BRIDGE)
            and row["detached"] == (name in WITH_BRIDGE)
        )
    return passed, len(PHASES)


def run(cid, output):
    if not re.fullmatch("[0-9a-f]{64}", cid) or output.exists():
        raise ValueError("Fresh report and immutable container ID required")
    verify_owned_container(cid)
    commands = translated()
    cli = CampaignCli(cid, time.monotonic() + 375)
    report = {
        "plan": signature(PHASES),
        "peer": hashlib.sha256(WORKER.read_bytes()).hexdigest(),
        "phases": {},
    }

    def command(line, mode="exec"):
        return cli.command(line, mode, retries=0)

    def read():
        return settings(command("show running-config"))

    try:
        command("terminal length 0")
        if read():
            raise CampaignError("Unexpected non-default Ethernet2 configuration")
        for name, changes in PHASES.items():
            print(name, flush=True)
            for path in changes:
                if path == PROTECTED:
                    path = commands
                command("configure", "global")
                mode = (
                    "interface"
                    if path[0].startswith("interface ")
                    else ("vlan" if path[0].startswith("vlan ") else "global")
                )
                for line in path:
                    command(line, mode)
                command("end")
                if path[-1] == "shutdown":
                    time.sleep(2)
            time.sleep(10 if name == "translated" else 3)
            row = {"before": read(), "bpdu_sent": 0, "detached": False}
            attached = name in WITH_BRIDGE
            if attached:
                row["bpdu_sent"] = peer(cid, "on")
            try:
                # A peer can cause a transition from an edge port to ordinary STP.
                if name == "override":
                    time.sleep(35)
                raw = command("show interfaces Ethernet2 status")
                print(raw, flush=True)
                row["status"] = port_status(raw)
                row["received"] = peer(cid, "test")
                row["after"] = read()
            finally:
                if attached:
                    row["detached"] = peer(cid, "off")
            report["phases"][name] = row
            print(row, flush=True)
        counts(report)
        with output.open("x", encoding="ascii") as file:
            file.write(json.dumps(report, indent=2) + "\n")
    finally:
        cli.close()


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
