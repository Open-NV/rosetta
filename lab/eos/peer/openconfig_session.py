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
# The lab supplies the link and originates one synthetic prefix separately.
NETWORK = "network 198.51.100.0/24"


def candidate():
    source = (BASE / "examples/iosxe-bgp-peer.cfg").read_text()
    data = to_openconfig(parse("iosxe", source), platform="iosxe")
    rendered = translate("eos", from_openconfig(data, platform="eos"))
    if rendered != "\n".join(EXPECTED) + "\n":
        raise CampaignError("Translated commands differ from the approved lab session")
    return data, rendered


def select(running):
    """Require exact commands in the expected BGP scopes. Do not save other sections."""
    lines = []
    root = False
    for line in running.splitlines():
        command = line.strip()
        if not command or command.startswith("!"):
            continue
        if command == line:
            root = command == EXPECTED[0]
        if root:
            if command not in {x.strip() for x in EXPECTED} | {NETWORK}:
                raise CampaignError("Unexpected command in the BGP readback")
            lines.append(line.rstrip())
    if not lines:
        raise CampaignError("Missing BGP readback")
    readback = "\n".join(lines) + "\n!\n"
    expected = "\n".join((*EXPECTED[:-1], "  " + NETWORK, "!")) + "\n"
    if parse("eos", readback) != parse("eos", expected):
        raise CampaignError("BGP settings changed on readback")
    return readback


def run(cid, directory):
    verify_owned_container(cid)
    data, rendered = candidate()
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
        send("ip route 198.51.100.0/24 Null0", "global")
        mode = "bgp"
        for line in rendered.splitlines()[:-1]:
            if line.strip() == "address-family ipv4":
                mode = "bgp-af"
            send(line.strip(), mode)
        send(NETWORK, "bgp-af")
        send("end")
        observed = select(send("show running-config"))
    finally:
        session.close()
    (directory / "openconfig.json").write_text(json.dumps(data, indent=2) + "\n")
    (directory / "translated.cfg").write_text(rendered)
    (directory / "observed.cfg").write_text(observed)
    (directory / "support.cfg").write_text(
        f"ip routing\n{port}\n no switchport\n ip address 192.0.2.101/30\n!\n"
        f"ip route 198.51.100.0/24 Null0\nrouter bgp 64512\n address-family ipv4\n  {NETWORK}\n!\n"
    )


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
