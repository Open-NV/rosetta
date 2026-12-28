"""Tagged guest-only RIP exchange using the shared untagged probe module."""

from __future__ import annotations

import subprocess
import sys

if __package__:
    from lab.vyos.rip import probe as base_probe
else:
    import base_probe


FAILURES = base_probe.FAILURES

NAMESPACE = "rosetta-peer"
LOCAL = "198.51.100.0/24"
EXCLUDED_LOCAL = "198.19.0.0/24"
ACCEPT = "203.0.113.0/24"
DENY = "198.18.0.0/24"
VID = 217
VYOS_LINK = "eth0.217"
PEER_PARENT = "eth1"
PEER_LINK = "eth1.217"
CANDIDATE = """set interfaces ethernet eth0 vif 217 address '192.0.2.1/30'
set interfaces ethernet eth2 address '198.51.100.1/24'
set interfaces ethernet eth3 address '198.19.0.1/24'
set policy prefix-list PARTNER-IN rule 10 action 'permit'
set policy prefix-list PARTNER-IN rule 10 prefix '203.0.113.0/24'
set policy prefix-list PARTNER-IN rule 20 action 'deny'
set policy prefix-list PARTNER-IN rule 20 prefix '0.0.0.0/0'
set policy prefix-list PARTNER-IN rule 20 le '32'
set policy prefix-list PARTNER-OUT rule 10 action 'permit'
set policy prefix-list PARTNER-OUT rule 10 prefix '198.51.100.0/24'
set policy prefix-list PARTNER-OUT rule 20 action 'deny'
set policy prefix-list PARTNER-OUT rule 20 prefix '0.0.0.0/0'
set policy prefix-list PARTNER-OUT rule 20 le '32'
set protocols rip network '192.0.2.0/30'
set protocols rip network '198.51.100.0/24'
set protocols rip network '198.19.0.0/24'
set protocols rip passive-interface 'eth2'
set protocols rip passive-interface 'eth3'
set protocols rip interface eth0.217 send version '2'
set protocols rip interface eth0.217 receive version '2'
set protocols rip distribute-list interface eth0.217 prefix-list in 'PARTNER-IN'
set protocols rip distribute-list interface eth0.217 prefix-list out 'PARTNER-OUT'
set protocols rip timers update '10'
set protocols rip timers timeout '180'
set protocols rip timers garbage-collection '120'
"""
EXPECTED = [tuple(base_probe.shlex.split(line)) for line in CANDIDATE.splitlines()]
EMPTY_PARENTS = {("set", "interfaces", "ethernet", port) for port in ("eth0", "eth2", "eth3")}


def _require(condition):
    if not condition:
        raise base_probe.Failed("peer_setup")


def verify_host_vlan(parent_rows, vlan_rows):
    """Require a real VLAN link on eth1 before moving it into the peer namespace."""
    _require(isinstance(parent_rows, list) and len(parent_rows) == 1)
    _require(isinstance(vlan_rows, list) and len(vlan_rows) == 1)
    parent, vlan = parent_rows[0], vlan_rows[0]
    _require(isinstance(parent, dict) and parent.get("ifname") == PEER_PARENT)
    _require(type(parent.get("ifindex")) is int)
    _require(isinstance(vlan, dict) and vlan.get("ifname") == PEER_LINK)
    linkinfo = vlan.get("linkinfo")
    _require(isinstance(linkinfo, dict) and linkinfo.get("info_kind") == "vlan")
    detail = linkinfo.get("info_data")
    _require(isinstance(detail, dict) and type(detail.get("id")) is int and detail["id"] == VID)
    _require(vlan.get("link") == PEER_PARENT or vlan.get("link_index") == parent["ifindex"])


def connected():
    for prefix, port in (("192.0.2.0/30", VYOS_LINK), (LOCAL, "eth2"), (EXCLUDED_LOCAL, "eth3")):
        rows = base_probe.routes(prefix)
        if len(rows) != 1 or rows[0].get("dev") != port or "gateway" in rows[0]:
            raise base_probe.Failed("connected")


def learned():
    if base_probe.routes(DENY):
        raise base_probe.Failed("denied_route")
    selected = base_probe.routes(ACCEPT)
    if not selected:
        return False
    if len(selected) != 1 or selected[0].get("gateway") != "192.0.2.2" or selected[0].get("dev") != VYOS_LINK:
        raise base_probe.Failed("wrong_next_hop")
    return True


def run_peer():
    created = False
    moved = False
    try:
        base_probe.run(["ip", "link", "set", "dev", PEER_PARENT, "up"], "peer_setup")
        parent = base_probe._json(["ip", "-j", "link", "show", "dev", PEER_PARENT], "peer_setup")
        addresses = base_probe._json(
            ["ip", "-j", "address", "show", "dev", PEER_PARENT], "peer_setup"
        )
        _require(
            isinstance(addresses, list)
            and len(addresses) == 1
            and isinstance(addresses[0], dict)
            and addresses[0].get("ifname") == PEER_PARENT
            and isinstance(addresses[0].get("addr_info"),list)
            and all(isinstance(item,dict) and item.get("family") == "inet6" and item.get("scope")=="link" for item in addresses[0]["addr_info"])
        )
        base_probe.run(
            ["ip", "link", "add", "link", PEER_PARENT, "name", PEER_LINK, "type", "vlan", "id", str(VID)],
            "peer_setup",
        )
        created = True
        tagged = base_probe._json(["ip", "-d", "-j", "link", "show", "dev", PEER_LINK], "peer_setup")
        verify_host_vlan(parent, tagged)
        base_probe.run(["ip", "link", "set", "dev", PEER_LINK, "netns", NAMESPACE], "peer_setup")
        moved = True
        base = ["ip", "-n", NAMESPACE]
        base_probe.run([*base, "address", "add", "192.0.2.2/30", "dev", PEER_LINK], "peer_setup")
        base_probe.run([*base, "link", "set", "dev", PEER_LINK, "up"], "peer_setup")
        cmd = ["ip", "netns", "exec", NAMESPACE, sys.executable, "-I", "/run/rosetta.py", "peer"]
        with subprocess.Popen(
            cmd,
            env=base_probe._env(),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=0,
        ) as child:
            try:
                base_probe.exchange(child)
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=4)
    finally:
        if created and not moved:
            base_probe.run(["ip", "link", "del", "dev", PEER_LINK], "cleanup")


def install():
    base_probe.CANDIDATE = CANDIDATE
    base_probe.EXPECTED = EXPECTED
    base_probe.EMPTY_PARENTS = EMPTY_PARENTS
    base_probe.connected = connected
    base_probe.learned = learned
    base_probe.run_peer = run_peer


def main():
    install()
    return base_probe.main()


if __name__ == "__main__":
    raise SystemExit(main())
