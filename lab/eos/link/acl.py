#!/usr/bin/env python3
"""Read back fixed IPv4 and IPv6 ACL configuration on isolated cEOS Ethernet1."""

import json
import re
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, CampaignError, verify_owned_container
from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

PORT = "interface Ethernet1"
MARKER = "description ROSETTA-ACL"
ACL4 = "ip access-list WEB4"
ACL6 = "ipv6 access-list WEB6"
LINES4 = (
    "10 permit tcp 192.0.2.0/24 host 198.51.100.10 eq 443",
    "20 permit udp host 192.0.2.53 any range 5300 5310",
    "90 deny ip any any",
)
LINES6 = (
    "10 permit tcp 2001:db8:1::/64 host 2001:db8:2::10 eq 443",
    "20 permit udp host 2001:db8:1::53 any range 5300 5310",
    "90 deny ipv6 any any",
)
NO_SWITCHPORT = "no switchport"
ATTACH4 = "ip access-group WEB4 in"
ATTACH6 = "ipv6 access-group WEB6 out"


SERVICES = {
    "tcp": (20, 21, 22, 23, 25, 49, 53, 80, 110, 143, 179, 443, 465, 636, 993, 995, 8080),
    "udp": (49, 53, 67, 68, 69, 123, 161, 162, 500, 514, 520, 546, 547, 1812, 1813, 4789),
}


def translated():
    """Check both filters and bindings before touching the guest."""
    raw = (Path(__file__).resolve().parents[3] / "fixtures/devices/acl/ios.cfg").read_text()
    data = to_openconfig(parse("ios", raw), platform="ios")
    model = from_openconfig(data, platform="eos", interface_map={"GigabitEthernet0/1": "Ethernet1"})
    commands = tuple(
        line.strip()
        for line in translate("eos", model).splitlines()
        if line.strip() not in ("", "!")
    )
    expected = (ACL4, *LINES4, ACL6, *LINES6, PORT, MARKER, ATTACH4, ATTACH6)
    if commands != expected:
        raise CampaignError("Unexpected ACL translation")
    return commands


def selected(text):
    """Return only the two named ACLs and the marked Ethernet1 stanza."""
    expected = {ACL4: LINES4, ACL6: LINES6}
    selected_lines = []
    got = {}
    context = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if not raw[0].isspace():
            context = line if line in (ACL4, ACL6, PORT) else None
            if context:
                if context in got:
                    raise CampaignError("Repeated ACL section")
                got[context] = []
                selected_lines.append(line)
        elif context:
            if context == PORT and line not in {NO_SWITCHPORT, MARKER, ATTACH4, ATTACH6}:
                if "access-group" in line or line.startswith("description"):
                    raise CampaignError("Unexpected port binding")
                continue
            got[context].append(line)
            selected_lines.append("   " + line)
    for name, entries in expected.items():
        if tuple(line.replace(" eq https", " eq 443") for line in got.get(name, [])) != entries:
            raise CampaignError("Missing, reordered or changed ACL entries")
    if sorted(got.get(PORT, [])) != sorted([NO_SWITCHPORT, MARKER, ATTACH4, ATTACH6]):
        raise CampaignError("Missing or ambiguous Ethernet1 ACL binding")
    return "\n".join(selected_lines) + "\n"


def aliases(cli):
    """Read the service names EOS uses on an unbound list before the attachment trial."""
    commands = []
    for proto, ports in SERVICES.items():
        for port in ports:
            commands.append(f"{10 * (len(commands) + 1)} permit {proto} any any eq {port}")
    cli.command("configure terminal", "global")
    cli.command(ACL4, "portable-acl4")
    for line in commands:
        cli.command(line, "portable-acl4")
    cli.command("end", "exec")
    time.sleep(1)
    selected_rows = []
    inside = False
    for raw in cli.command("show running-config", "exec").splitlines():
        if raw and not raw[0].isspace():
            inside = raw.strip() == ACL4
        elif inside and raw.strip():
            selected_rows.append(raw.strip())
    if len(selected_rows) != len(commands):
        raise CampaignError("Incomplete service list")
    for observed, sent in zip(selected_rows, commands):
        if not re.fullmatch(re.escape(sent.rsplit(" ", 1)[0]) + " [a-z0-9-]{1,24}", observed):
            raise CampaignError("Unexpected service readback")
    cli.command("configure terminal", "global")
    cli.command("no " + ACL4, "global")
    cli.command("end", "exec")
    return {"input": commands, "output": selected_rows}


def collect(cli, report):
    candidate = translated()
    cli.command("terminal length 0", "exec")
    report["services"] = aliases(cli)
    cli.command("configure terminal", "global")
    mode = None
    for command in candidate:
        if command in {ACL4, ACL6, PORT}:
            if mode:
                cli.command("exit", "global")
            mode = {ACL4: "portable-acl4", ACL6: "portable-acl6", PORT: "interface"}[command]
        cli.command(command, mode)
        if command == PORT:
            cli.command(NO_SWITCHPORT, mode)
    cli.command("end", "exec")
    time.sleep(1)
    return selected(cli.command("show running-config", "exec"))


def run(cid, out):
    if not re.fullmatch(r"[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected a new isolated lab and capture path")
    verify_owned_container(cid)
    report = {"complete": False, "network_mode": "none", "selected": ""}
    cli = CampaignCli(cid, time.monotonic() + 180)
    try:
        report["selected"] = collect(cli, report)
        report["complete"] = True
    finally:
        cli.close()
        with out.open("x", encoding="utf-8") as file:
            json.dump(report, file, indent=2)
            file.write("\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    run(sys.argv[1], Path(sys.argv[2]))
