"""Test the fixed IOS XE to OpenConfig to EOS neighbor on a fresh isolated guest."""

import json
import re
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignError, CliPty, verify_owned_container
from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[3]
EXPECTED = (
    "router bgp 64512",
    " router-id 192.0.2.101",
    " neighbor 192.0.2.102 remote-as 64513",
    " neighbor 192.0.2.102 description EXTRANET-PEER",
    " neighbor 192.0.2.102 timers 20 60",
    " address-family ipv4",
    "  neighbor 192.0.2.102 activate",
    "!",
)
FILTERED = (
    "ip prefix-list BLOCKED seq 10 permit 203.0.113.128/25 le 32",
    "ip prefix-list PARTNER seq 10 permit 203.0.113.0/24 ge 25 le 26",
    "ip prefix-list LOCAL seq 10 permit 198.51.100.0/25",
    "route-map FROM-PARTNER deny 10",
    " match ip address prefix-list BLOCKED",
    "!",
    "route-map FROM-PARTNER permit 20",
    " match ip address prefix-list PARTNER",
    "!",
    "route-map TO-PARTNER permit 10",
    " match ip address prefix-list LOCAL",
    "!",
    "router bgp 64512",
    " router-id 192.0.2.101",
    " neighbor 192.0.2.102 remote-as 64513",
    " address-family ipv4",
    "  neighbor 192.0.2.102 activate",
    "  neighbor 192.0.2.102 route-map FROM-PARTNER in",
    "  neighbor 192.0.2.102 route-map TO-PARTNER out",
    "!",
)
# The lab supplies the link and originates the local routes separately.
NETWORK = "network 198.51.100.0/24"


ROUTES = ("network 198.51.100.0/25", "network 198.51.100.128/25")


def candidate(filtered=False):
    filename = "iosxe-bgp-filters.cfg" if filtered else "iosxe-bgp-peer.cfg"
    source = (BASE / "examples" / filename).read_text()
    data = to_openconfig(parse("iosxe", source), platform="iosxe")
    rendered = translate("eos", from_openconfig(data, platform="eos"))
    if rendered != "\n".join(FILTERED if filtered else EXPECTED) + "\n":
        raise CampaignError("Translated commands differ from the approved lab session")
    return data, rendered


def _model(text):
    device = parse("eos", text)
    # EOS can reorder independent named lists. Keep the statements inside each map ordered.
    for groups in device["opennv-rosetta:device"].get("routing-policy", {}).values():
        groups.sort(key=lambda row: row["name"])
    return device


def select(running, filtered=False):
    """Require exact commands in the expected BGP scopes. Do not save other sections."""
    expected_lines = FILTERED if filtered else EXPECTED
    networks = ROUTES if filtered else (NETWORK,)
    return select_policy(running, expected_lines, networks)


def select_policy(running, expected_lines, networks=()):
    allowed = {line.strip() for line in expected_lines} | set(networks)
    lines = []
    root = False
    for line in running.splitlines():
        command = line.strip()
        if not command or command.startswith("!"):
            continue
        if command == line:
            root = command == EXPECTED[0] or (
                expected_lines != EXPECTED and command.startswith(("ip prefix-list ", "route-map "))
            )
        if root:
            if command not in allowed:
                raise CampaignError("Unexpected command in the BGP readback")
            lines.append(line.rstrip())
    if not lines:
        raise CampaignError("Missing BGP readback")
    readback = "\n".join(lines) + "\n!\n"
    expected = "\n".join((*expected_lines[:-1], *("  " + cmd for cmd in networks), "!")) + "\n"
    if _model(readback) != _model(expected):
        raise CampaignError("BGP settings changed on readback")
    return readback


def send_policy(send, rendered):
    mode = "global"
    for line in rendered.splitlines()[:-1]:
        if line == "!":
            send("exit", "global")
            mode = "global"
            continue
        if line.startswith("route-map "):
            mode = "route-map"
        elif line.startswith("router bgp "):
            mode = "bgp"
        elif line.strip() == "address-family ipv4":
            mode = "bgp-af"
        send(line.strip(), mode)


def run(cid, directory, filtered=False):
    verify_owned_container(cid)
    data, rendered = candidate(filtered)
    networks = ROUTES if filtered else (NETWORK,)
    static = ["ip route " + cmd.split()[1] + " Null0" for cmd in networks]
    session = CliPty(cid)
    try:
        prompt, _ = session.wait_prompt(timeout=90)
        match = re.fullmatch(r"([A-Za-z0-9_.:-]+)#", prompt)
        if not match:
            raise CampaignError("Expected privileged EXEC")
        hostname = match[1]

        def send(command, mode="exec"):
            return session.command(command, mode, hostname)

        send("terminal length 0")
        ports = re.findall(r"(?m)^\s*Et(?:hernet)?(1(?:/1)?)\s", send("show interfaces status"))
        if len(ports) != 1:
            raise CampaignError("Expected one isolated peer port")
        port = "interface Ethernet" + ports[0]
        send("configure", "global")
        for attempt in range(7):
            try:
                send("ip routing", "global")
                break
            except RuntimeError as exc:
                if "unavailable command" not in str(exc).lower() or attempt == 6:
                    raise
                time.sleep(15)
        send(port, "interface")
        send("no switchport", "interface")
        send("ip address 192.0.2.101/30", "interface")
        send("exit", "global")
        for command in static:
            send(command, "global")
        send_policy(send, rendered)
        for command in networks:
            send(command, "bgp-af")
        send("end")
        observed = select(send("show running-config"), filtered)
    finally:
        session.close()
    (directory / "openconfig.json").write_text(json.dumps(data, indent=2) + "\n")
    (directory / "translated.cfg").write_text(rendered)
    (directory / "observed.cfg").write_text(observed)
    (directory / "support.cfg").write_text(
        f"ip routing\n{port}\n no switchport\n ip address 192.0.2.101/30\n!\n"
        + "\n".join(static)
        + "\nrouter bgp 64512\n address-family ipv4\n"
        + "".join("  " + cmd + "\n" for cmd in networks)
        + "!\n"
    )


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4) or sys.argv[3:] not in ([], ["--filters"]):
        raise SystemExit(2)
    run(sys.argv[1], Path(sys.argv[2]), filtered=len(sys.argv) == 4)
