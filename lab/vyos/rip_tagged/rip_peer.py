"""Tagged RIPv2 peer wrapper around the untagged worker protocol."""

from __future__ import annotations

import json

import base_peer

INTERFACE = "eth1.217"
NAMESPACE = "rosetta-peer"
VLAN_ID = 217
PEER_IP = "192.0.2.2"


def _require(condition, code="interface_state_mismatch"):
    if not condition:
        raise base_peer._fail(code)


def verify_namespace_interface():
    """Check the moved interface remains the expected VLAN before opening RIP."""
    if base_peer._run_ip("netns", "identify").strip() != NAMESPACE:
        raise base_peer._fail("peer_namespace_mismatch")
    names = set()
    peer_up = False
    for line in base_peer._run_ip("-o", "link", "show").splitlines():
        fields = line.split(":", 2)
        if len(fields) != 3:
            raise base_peer._fail("interface_state_mismatch")
        name = fields[1].strip().split("@", 1)[0]
        flags = set(fields[2].strip().split(">", 1)[0].lstrip("<").split(","))
        names.add(name)
        if name == INTERFACE:
            peer_up = "UP" in flags
    if names != {"lo", INTERFACE} or not peer_up:
        raise base_peer._fail("interface_state_mismatch")
    try:
        links = json.loads(base_peer._run_ip("-d", "-j", "link", "show", "dev", INTERFACE))
    except (ValueError, TypeError):
        raise base_peer._fail("interface_state_mismatch") from None
    if not isinstance(links, list) or len(links) != 1 or not isinstance(links[0], dict):
        raise base_peer._fail("interface_state_mismatch")
    linkinfo = links[0].get("linkinfo")
    detail = linkinfo.get("info_data") if isinstance(linkinfo, dict) else None
    if (
        links[0].get("ifname") != INTERFACE
        or not isinstance(linkinfo, dict)
        or linkinfo.get("info_kind") != "vlan"
        or not isinstance(detail, dict)
        or type(detail.get("id")) is not int
        or detail["id"] != VLAN_ID
    ):
        raise base_peer._fail("interface_state_mismatch")
    addresses = {}
    for line in base_peer._run_ip("-4", "-o", "addr", "show").splitlines():
        fields = line.split()
        try:
            name, address = fields[1].split("@", 1)[0], fields[3]
        except (IndexError, ValueError):
            raise base_peer._fail("ip_inspection_failed") from None
        addresses.setdefault(name, []).append(address)
    if addresses != {INTERFACE: [f"{PEER_IP}/30"]}:
        raise base_peer._fail("address_mismatch")


def main() -> int:
    base_peer.INTERFACE = INTERFACE
    base_peer.verify_namespace_interface = verify_namespace_interface
    return base_peer.main()


if __name__ == "__main__":
    raise SystemExit(main())
