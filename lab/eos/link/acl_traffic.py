#!/usr/bin/env python3
"""Measure fixed IPv4 and IPv6 ACL traffic on an isolated cEOS link."""

import json
import re
import subprocess
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.c8000v.acl_portable_peer import PHASES as COMMON
from lab.eos.campaign.run import CampaignCli, CampaignError, verify_owned_container
from lab.eos.link import acl, acl_frames
from lab.eos.static_paths import probe as static_paths

PHASES = COMMON + acl_frames.ORDERING
EXCEPTIONS = {
    acl.ACL4: (
        "deny tcp host 192.0.2.53 host 198.51.100.10 eq 443",
        "deny udp host 192.0.2.53 host 198.51.100.10 eq 5300",
    ),
    acl.ACL6: (
        "deny tcp host 2001:db8:1::53 host 2001:db8:2::10 eq 443",
        "deny udp host 2001:db8:1::53 host 2001:db8:2::10 eq 5300",
    ),
}
SEQUENCES = {"early": (5, 15), "late": (25, 30)}

PORT1 = "interface Ethernet1"
PORT2 = "interface Ethernet2"
BINDINGS = (acl.ATTACH4, acl.ATTACH6)
DETACH = ("no " + acl.ATTACH4, "no " + acl.ATTACH6)
PEERS = {
    "labdata0": ("192.0.2.53/24", "2001:db8:2::10/64", "2001:db8:2::11/64"),
    "labaccess2": ("198.51.100.10/24", "198.51.100.11/24", "2001:db8:1::53/64"),
}
ROUTING_SETUP = (
    ("ip routing", "global"),
    ("ipv6 unicast-routing", "global"),
    (PORT1, "interface"),
    ("no switchport", "interface"),
    ("ip address 192.0.2.1/24", "interface"),
    ("ipv6 address 2001:db8:2::1/64", "interface"),
    ("no shutdown", "interface"),
    ("exit", "global"),
    (PORT2, "interface"),
    ("no switchport", "interface"),
    ("ip address 198.51.100.1/24", "interface"),
    ("ipv6 address 2001:db8:1::1/64", "interface"),
    ("no shutdown", "interface"),
    ("exit", "global"),
)


def prepare_peers(cid):
    """Replace the static-path peer addresses with only this ACL trial's endpoints."""
    static_paths.prepare_peers(cid)
    script = """
for peer in labdata0 labaccess2 labaccess3 labaccess4 labaccess5; do
    echo 0 > "/proc/sys/net/ipv6/conf/$peer/disable_ipv6"
    ip -4 addr flush dev "$peer"
    ip -6 addr flush dev "$peer"
    ip link set dev "$peer" up
done
"""
    for port, addresses in PEERS.items():
        for address in addresses:
            version, flag = ("-6", " nodad") if ":" in address else ("-4", "")
            script += f"ip {version} addr add {address} dev {port}{flag}\n"
    subprocess.run(
        ["docker", "exec", cid, *static_paths.PEER_NS, "sh", "-ec", script],
        capture_output=True,
        check=True,
        timeout=15,
    )


def rules(phase):
    expected = {acl.ACL4: acl.LINES4, acl.ACL6: acl.LINES6}
    if phase in SEQUENCES:
        for name, entries in expected.items():
            extra = [f"{n} {rule}" for n, rule in zip(SEQUENCES[phase], EXCEPTIONS[name])]
            expected[name] = tuple(
                sorted([*entries, *extra], key=lambda line: int(line.split()[0]))
            )
    return expected


def edits(phase):
    """Allow only the two reviewed insertions per family, then undo both."""
    from opennv_rosetta import parse, translate
    from opennv_rosetta.openconfig import from_openconfig, to_openconfig

    previous = {"early": "reapplied", "late": "early", "restored": "late"}[phase]
    expected = rules(phase)
    if phase in SEQUENCES:
        path = (
            Path(__file__).resolve().parents[3] / f"fixtures/devices/acl/ordering/ios-{phase}.cfg"
        )
        data = to_openconfig(parse("ios", path.read_text()), platform="ios")
        native = from_openconfig(
            data, platform="eos", interface_map={"GigabitEthernet0/1": "Ethernet1"}
        )
        lines = [
            s.strip() for s in translate("eos", native).splitlines() if s.strip() not in {"", "!"}
        ]
        if lines != [
            acl.ACL4,
            *expected[acl.ACL4],
            acl.ACL6,
            *expected[acl.ACL6],
            PORT1,
            acl.MARKER,
            *BINDINGS,
        ]:
            raise CampaignError("unexpected translated ACL variant")
    commands = []
    for name, entries in expected.items():
        commands.append(name)
        commands.extend(f"no {n}" for n in SEQUENCES.get(previous, ()))
        commands.extend(line for line in entries if line not in rules("reapplied")[name])
    return commands


def selected(text, phase):
    """Select the fixed ACL definitions and Ethernet1 bindings for one phase."""
    if phase not in PHASES:
        raise CampaignError("unexpected ACL traffic phase")
    expected = rules(phase)
    want_bound = phase not in {"unbound", "detached"}
    got = {}
    selected_lines = []
    port_lines = []
    context = None
    seen_port = False
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if not raw[0].isspace():
            if line.startswith(("ip access-list ", "ipv6 access-list ")):
                if line not in expected or line in got:
                    raise CampaignError("unexpected or repeated ACL section")
                context = line
                got[context] = []
                selected_lines.append(line)
            elif line.startswith("interface "):
                context = line
                if context == PORT1 and seen_port:
                    raise CampaignError("repeated Ethernet1 section")
                if context == PORT1:
                    seen_port = True
                    selected_lines.append(line)
            else:
                context = None
            continue
        if context in expected:
            got[context].append(line)
            selected_lines.append("   " + line)
        elif context == PORT1:
            if line in {acl.NO_SWITCHPORT, acl.MARKER} or line in BINDINGS or line in DETACH:
                if line in BINDINGS and not want_bound:
                    raise CampaignError("unexpected ACL binding")
                if line in DETACH:
                    raise CampaignError("unexpected removal command in readback")
                port_lines.append(line)
                selected_lines.append("   " + line)
            elif (
                "access-group" in line or "traffic-filter" in line or line.startswith("description")
            ):
                raise CampaignError("unexpected Ethernet1 ACL state")
        elif (
            isinstance(context, str)
            and context.startswith("interface ")
            and ("access-group" in line or "traffic-filter" in line)
        ):
            raise CampaignError("unexpected ACL binding on another interface")
    expected_rules = {} if phase == "unbound" else expected
    if got.keys() != expected_rules.keys():
        raise CampaignError("unexpected or missing ACL section")
    for name, entries in expected_rules.items():
        if tuple(line.replace(" eq https", " eq 443") for line in got[name]) != entries:
            raise CampaignError("missing, reordered or changed ACL entries")
    required = [acl.NO_SWITCHPORT]
    if phase != "unbound":
        required.append(acl.MARKER)
    if want_bound:
        required.extend(BINDINGS)
    if sorted(port_lines) != sorted(required):
        raise CampaignError("missing or ambiguous Ethernet1 ACL binding")
    return "\n".join(selected_lines) + ("\n" if selected_lines else "")


def _apply(cli, commands):
    modes = {
        acl.ACL4: "portable-acl4",
        acl.ACL6: "portable-acl6",
        PORT1: "interface",
    }
    mode = None
    for command in commands:
        if command in modes:
            if mode is not None:
                cli.command("exit", "global")
            mode = modes[command]
        cli.command(command, mode)


def _warm_neighbors(cli):
    """Resolve all fixed IPv4 and IPv6 peers while both ACL directions are open."""
    for addresses in PEERS.values():
        for prefix in addresses:
            cli.command(f"ping {prefix.split('/')[0]} repeat 2 timeout 1", "exec")


def run(cid, out):
    if not re.fullmatch(r"[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected a new isolated lab and capture path")
    verify_owned_container(cid)
    report = {"complete": False, "network_mode": "none", "phases": {}}
    cli = CampaignCli(cid, time.monotonic() + 320)
    try:
        prepare_peers(cid)
        cli.command("terminal length 0", "exec")
        cli.command("configure", "global")
        for command, mode in ROUTING_SETUP:
            cli.command(command, mode)
        cli.command("end", "exec")
        time.sleep(1)

        for phase in PHASES:
            row = {"selected": ""}
            report["phases"][phase] = row
            if phase == "attached" or phase in acl_frames.ORDERING:
                commands = acl.translated() if phase == "attached" else edits(phase)
                cli.command("configure", "global")
                _apply(cli, commands)
                cli.command("end", "exec")
            elif phase in {"detached", "reapplied"}:
                cli.command("configure", "global")
                cli.command(PORT1, "interface")
                for command in DETACH if phase == "detached" else BINDINGS:
                    cli.command(command, "interface")
                cli.command("end", "exec")
            time.sleep(1)
            row["selected"] = selected(cli.command("show running-config", "exec"), phase)
            if phase == "unbound":
                _warm_neighbors(cli)
            row["traffic"] = acl_frames.measure(cid, phase)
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
