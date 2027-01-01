"""Check emitted ACL probes against the translated OpenConfig rule order."""

import json
from ipaddress import ip_address, ip_network
from pathlib import Path

import pytest

from lab import acl_delivery
from lab.c8000v import acl_portable_peer as peer
from opennv_rosetta import parse
from opennv_rosetta.openconfig import to_openconfig

BASE = Path(__file__).resolve().parents[2]
MODEL = json.loads((BASE / "fixtures/devices/acl/openconfig.json").read_text())[
    "openconfig-acl:acl"
]


def _packet(frame):
    version = frame[14] >> 4
    if version == 4:
        header_len = (frame[14] & 15) * 4
        src, dst = ip_address(frame[26:30]), ip_address(frame[30:34])
        proto = frame[23]
        segment = frame[14 + header_len :]
    else:
        src, dst = ip_address(frame[22:38]), ip_address(frame[38:54])
        proto = frame[20]
        segment = frame[54:]
    port = int.from_bytes(segment[2:4], "big") if proto in (6, 17) else None
    return version, src, dst, proto, port


def _first_match(model, name, packet):
    version, src, dst, proto, port = packet
    acl_set = next(row for row in model["acl-sets"]["acl-set"] if row["name"] == name)
    family = "ipv4" if version == 4 else "ipv6"
    for entry in sorted(acl_set["acl-entries"]["acl-entry"], key=lambda row: row["sequence-id"]):
        match = entry[family]["config"]
        if src not in ip_network(match["source-address"]):
            continue
        if dst not in ip_network(match["destination-address"]):
            continue
        if "protocol" in match and proto != match["protocol"]:
            continue
        transport = entry.get("transport", {}).get("config", {})
        if "destination-port" in transport:
            wanted = transport["destination-port"]
            if isinstance(wanted, str):
                low, high = map(int, wanted.split(".."))
                if port is None or not low <= port <= high:
                    continue
            elif port != wanted:
                continue
        return entry["actions"]["config"]["forwarding-action"].rsplit(":", 1)[-1]
    pytest.fail("A terminal rule is missing")


@pytest.mark.parametrize(
    ("platform", "port"),
    [
        ("ios", "GigabitEthernet0/1"),
        ("iosxe", "GigabitEthernet1"),
        ("iosxe_sdwan", "GigabitEthernet1"),
        ("iosxr", "GigabitEthernet0/0/0/1"),
        ("nxos", "Ethernet1/1"),
        ("eos", "Ethernet1"),
        ("sonic", "Ethernet0"),
    ],
)
def test_generated_wire_follows_first_match_acl_intent_and_binding_direction(platform, port):
    suffix = "json" if platform == "sonic" else "cfg"
    native = (BASE / f"fixtures/devices/acl/{platform}.{suffix}").read_text()
    model = to_openconfig(parse(platform, native), platform=platform)["openconfig-acl:acl"]
    assert model["acl-sets"] == MODEL["acl-sets"]
    (interface,) = model["interfaces"]["interface"]
    assert interface["id"] == port
    for phase in peer.PHASES:
        for family in peer.FAMILIES:
            for case in peer.CASES:
                direction = "ingress" if peer.ingress(family, case) == 0 else "egress"
                key = f"{direction}-acl-set"
                (binding,) = interface[key + "s"][key]
                attached = phase in acl_delivery.BOUND and binding["type"].endswith(family.upper())
                assert attached == (phase in acl_delivery.BOUND and case != "reverse")
                for attempt in range(1, 4):
                    packet = _packet(peer.probe(phase, family, case, attempt))
                    delivered = (
                        not attached or _first_match(model, binding["set-name"], packet) == "ACCEPT"
                    )
                    assert delivered == (
                        phase not in acl_delivery.BOUND or case in acl_delivery.PERMITTED
                    )
