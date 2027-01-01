"""Run one translated two-client iBGP configuration on isolated Arista cEOS."""

import json
import re
import subprocess
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import LAB_NAME, CampaignError, CliPty, verify_owned_container
from lab.eos.peer import invoke, prepare
from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import _ordered, from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[3]
EXAMPLE = BASE / "examples/iosxe-bgp-reflector.cfg"
PEERS = ("192.0.2.102", "192.0.2.99")
PREFIXES = ("203.0.113.0/24", "198.51.100.0/24")
EXPECTED = """router bgp 64512
 router-id 192.0.2.101
 neighbor 192.0.2.102 remote-as 64512
 neighbor 192.0.2.102 route-reflector-client
 neighbor 192.0.2.99 remote-as 64512
 neighbor 192.0.2.99 route-reflector-client
 address-family ipv4
  neighbor 192.0.2.102 activate
  neighbor 192.0.2.99 activate
!
"""


def candidate():
    data = to_openconfig(parse("iosxe", EXAMPLE.read_text()), platform="iosxe")
    rendered = translate("eos", from_openconfig(data, platform="eos"))
    if data != json.loads(EXAMPLE.with_suffix(".json").read_bytes()) or rendered != EXPECTED:
        raise CampaignError("Unexpected route reflector commands")
    return data, rendered


def select(output, data):
    """Keep only the BGP section and check the roles under their actual scopes."""
    lines = []
    active = False
    allowed = {line.strip() for line in EXPECTED.splitlines()}
    for line in output.splitlines():
        command = line.strip()
        if not command or command.startswith("!"):
            continue
        if line == command:
            active = command.startswith("router bgp ")
        if active:
            if command not in allowed:
                raise CampaignError("Unexpected BGP command")
            lines.append(line.rstrip())
    observed = "\n".join([*lines, "!", ""])
    if _ordered(to_openconfig(parse("eos", observed), platform="eos")) != _ordered(data):
        raise CampaignError("Readback changed the intended route reflector")
    return observed


def configure(cid, folder):
    data, rendered = candidate()
    session = CliPty(cid)
    try:
        prompt, _ = session.wait_prompt(timeout=90)
        match = re.fullmatch(r"([A-Za-z0-9_.:-]+)#", prompt)
        if not match:
            raise CampaignError("Expected privileged EXEC")

        def send(command, mode="exec"):
            return session.command(command, mode, match[1])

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
        send("ip address 192.0.2.101/29", "interface")
        send("exit", "global")
        mode = "bgp"
        for line in rendered.splitlines()[:-1]:
            if line.strip() == "address-family ipv4":
                mode = "bgp-af"
            send(line.strip(), mode)
        send("end")
        observed = select(send("show running-config"), data)
    finally:
        session.close()
    (folder / "translated.cfg").write_text(rendered)
    (folder / "observed.cfg").write_text(observed)
    (folder / "support.cfg").write_text(
        f"ip routing\n{port}\n no switchport\n ip address 192.0.2.101/29\n!\n"
    )


def worker_source():
    here = Path(__file__).parent
    base = (here / "peer_worker.py").read_text().split('if __name__ == "__main__":')[0]
    worker = (
        (here / "reflect_wire.py").read_text().replace("from __future__ import annotations", "")
    )
    return base + "\n" + worker + "\nraise SystemExit(reflect_main())\n"


def counts(report):
    expected = {"status": "ok", "sessions": list(PEERS), "reflections": []}
    for i, (source, prefix) in enumerate(zip(PEERS, PREFIXES, strict=True)):
        expected["reflections"].append(
            {
                "from": source,
                "to": PEERS[1 - i],
                "prefix": prefix,
                "withdrawal": True,
                "originator_id": source,
                "next_hop": source,
                "local_pref": 100,
                "cluster_list": ["192.0.2.101"],
            }
        )
    if json.dumps(report, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError("Missing or changed route reflector observations")
    return len(PEERS), len(PEERS)


def run(cid, folder):
    verify_owned_container(cid)
    configure(cid, folder)
    # Both original peer helpers enforce the exact standalone container name.
    # In this isolated process use the same fixed name as the verified launcher.
    prepare.CONTAINER_NAME = invoke.LAB_NAME = LAB_NAME
    prepare.prepare(cid)
    invoke.verify_container(cid)
    result = invoke.docker(
        "exec",
        cid,
        "ip",
        "-n",
        "rosetta-peer",
        "addr",
        "add",
        "192.0.2.99/32",
        "dev",
        "labdata0",
        capture_output=True,
    )
    if result.returncode:
        raise CampaignError("Cannot add the isolated second peer")
    command = invoke.peer_command(cid, worker_source())
    check = subprocess.run(command, capture_output=True, timeout=115)
    if check.returncode:
        # Only a fixed worker milestone can appear in the private session log.
        marker = re.fullmatch(rb"ERROR reflector_[a-z_]+_failed [A-Za-z]+ [0-9]+\n", check.stderr)
        if marker:
            print(marker[0].decode().strip(), file=sys.stderr)
        raise CampaignError("The isolated client exchange failed")
    report = json.loads(check.stdout)
    counts(report)
    (folder / "observations.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    run(sys.argv[1], Path(sys.argv[2]))
