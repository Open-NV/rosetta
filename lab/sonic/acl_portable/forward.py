"""Fixed Ethernet packet trial inside an isolated SONiC VS image with TAP ports."""

import hashlib
import json
import select
import socket
import struct
import sys
import time
from contextlib import ExitStack
from ipaddress import ip_address
from pathlib import Path

if __package__:
    from lab.c8000v import acl_portable_peer as peer
    from lab.sonic.acl_portable import guest
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import acl_portable_peer as peer
    import guest

PORTS = ("Ethernet0", "Ethernet4")
PEERS = ("peer1", "peer2")
ROUTERS = (("192.0.2.1/24", "2001:db8:2::1/64"), ("198.51.100.1/24", "2001:db8:1::1/64"))
HOSTS = (
    ("192.0.2.53", "2001:db8:2::10", "2001:db8:2::11"),
    ("198.51.100.10", "198.51.100.11", "2001:db8:1::53"),
)
INTERFACES = {
    "PORT": {port: {"admin_status": "up"} for port in PORTS},
    "INTERFACE": {
        key: {}
        for port, prefixes in zip(PORTS, ROUTERS)
        for key in (port, *(f"{port}|{prefix}" for prefix in prefixes))
    },
}


def verify_links(*, require_carrier=True):
    guest.require(
        Path("/.dockerenv").is_file() and Path("/dev/net/tun").is_char_device(), "isolation"
    )
    for family in ("-4", "-6"):
        guest.require(not guest.command("ip", family, "route", "show", "default"), "default route")
    root = Path("/sys/class/net")
    for index, name in enumerate(PEERS, 1):
        left, right = root / f"eth{index}", root / name
        for a, b in ((left, right), (right, left)):
            guest.require((a / "iflink").read_text() == (b / "ifindex").read_text(), "peer link")
            if require_carrier:
                guest.require((a / "carrier").read_text().strip() == "1", "link down")
    for key in ("ipv4/ip_forward", "ipv6/conf/all/forwarding"):
        guest.require(
            (Path("/proc/sys/net") / key).read_text().strip() == "1", "forwarding disabled"
        )


def setup(app, state):
    # SONiC initially keeps unconfigured front-panel ports down.
    verify_links(require_carrier=False)
    Path("/tmp/rosetta-acl/links.json").write_text(json.dumps(INTERFACES))
    guest.command("sonic-cfggen", "-j", "/tmp/rosetta-acl/links.json", "--write-to-db")
    guest.wait_for(
        lambda: all(
            state.hget("INTERFACE_TABLE|" + key, "state") == "ok"
            for key in INTERFACES["INTERFACE"]
            if "|" in key
        ),
        "connected interfaces",
        45,
    )
    for mode in ("down", "up"):
        for name in PEERS:
            guest.command("ip", "link", "set", name, mode)
        time.sleep(1)
    guest.wait_for(
        lambda: all(app.hget("PORT_TABLE:" + p, "oper_status") == "up" for p in PORTS),
        "front-panel carrier",
        30,
    )
    verify_links()
    records = json.loads(guest.command("ip", "-j", "address", "show"))
    actual = {r["ifname"]: {a["local"] for a in r["addr_info"]} for r in records}
    guest.require(
        set().union(*actual.values()).isdisjoint(HOSTS[0] + HOSTS[1]),
        "local destination",
    )
    for i, port in enumerate(PORTS):
        guest.require(all(x.split("/")[0] in actual[port] for x in ROUTERS[i]), "addresses")
        for addr in HOSTS[i]:
            # Static neighbors avoid an ACL on discovery hiding a transport result.
            family = "-6" if ip_address(addr).version == 6 else "-4"
            guest.command(
                "ip",
                family,
                "neigh",
                "replace",
                addr,
                "lladdr",
                peer.MAC[i].hex(":"),
                "nud",
                "permanent",
                "dev",
                port,
            )
            route = json.loads(guest.command("ip", "-j", family, "route", "get", addr))
            guest.require(len(route) == 1 and route[0]["dev"] == port, "unexpected connected route")
    peer.ROUTER_MAC = tuple(
        bytes.fromhex(
            (Path("/sys/class/net") / port / "address").read_text().strip().replace(":", "")
        )
        for port in PORTS
    )
    guest.require(
        all(len(mac) == 6 and mac != bytes(6) and not mac[0] & 1 for mac in peer.ROUTER_MAC),
        "router identity",
    )
    time.sleep(3)


class Observe(peer.Endpoints):
    """Record the switch CPU port separately from what arrived at the remote peer."""

    def __init__(self, stack):
        links = []
        for name in (*PEERS, *PORTS):
            link = stack.enter_context(socket.socket(socket.AF_PACKET, socket.SOCK_RAW, 0))
            link.bind((name, 3))
            links.append(link)
        super().__init__(stack, links[:2])
        self.all_links = links
        self.transit = {"ingress": set(), "egress": set()}
        self.expected = {}

    def send(self, phase, family, case, attempt):
        super().send(phase, family, case, attempt)
        if attempt:
            key = family, case, attempt
            i = peer.ingress(family, case)
            self.expected[i, False, peer.probe(phase, *key)] = ("ingress", key)
            self.expected[1 - i, True, peer.probe(phase, *key, routed=True)] = ("egress", key)

    def listen(self, seconds, phase):
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            for sock in select.select(self.all_links, [], [], left)[0]:
                frame, addr = sock.recvfrom(65536)
                outgoing = addr[2] == socket.PACKET_OUTGOING
                port = self.all_links.index(sock)
                if port < 2:
                    if not outgoing:
                        self.record(port, frame, phase)
                elif item := self.expected.get((port - 2, outgoing, frame)):
                    where, key = item
                    if key in self.transit[where]:
                        self.duplicates = True
                    self.transit[where].add(key)


def measure(phase):
    verify_links()
    with ExitStack() as stack:
        sample = Observe(stack)
        ready = sample.run(phase)
        drops = sum(struct.unpack("II", link.getsockopt(263, 6, 8))[1] for link in sample.all_links)
    return {
        "traffic": dict(
            ready=ready, counts=sample.counts, duplicates=sample.duplicates, drops=drops
        ),
        "cpu_port": {key: len(value) for key, value in sample.transit.items()},
    }


def run(plan):
    import redis
    from swsscommon import swsscommon

    canonical = json.dumps(plan, sort_keys=True, separators=(",", ":")).encode()
    guest.require(hashlib.sha256(canonical).hexdigest() == guest.EXPECTED, "unexpected ACLs")
    sock = "/var/run/redis/redis.sock"
    guest.wait_for(lambda: Path(sock).is_socket(), "redis", 75)
    app, asic, counters, config, state = [
        redis.Redis(unix_socket_path=sock, db=i, decode_responses=True, socket_timeout=5)
        for i in (0, 1, 2, 4, 6)
    ]
    guest.wait_for(lambda: counters.hlen("COUNTERS_PORT_NAME_MAP") == 32, "port map", 95)
    guest.wait_for(lambda: app.exists("PORT_TABLE:PortInitDone"), "port initialization", 30)
    cfg = swsscommon.ConfigDBConnector()
    cfg.connect()
    setup(app, state)
    cfg.mod_entry("PORT", "Ethernet0", plan["PORT"]["Ethernet0"].copy())

    def clear():
        return (
            not config.keys("ACL_*|WEB*")
            and not state.keys("ACL_*|WEB*")
            and not asic.keys("ASIC_STATE:SAI_OBJECT_TYPE_ACL_ENTRY:*")
        )

    guest.require(clear(), "dirty baseline")
    result = {"interfaces": INTERFACES, "phases": {}}
    for phase in peer.PHASES:
        bound = phase in ("attached", "reapplied")
        if bound:
            for name, fields in plan["ACL_TABLE"].items():
                cfg.set_entry("ACL_TABLE", name, fields.copy())
            guest.wait_for(
                lambda: all(
                    state.hget("ACL_TABLE_TABLE|" + n, "status") == "Active"
                    for n in plan["ACL_TABLE"]
                ),
                "active tables",
                25,
            )
            observed = guest.observe(cfg, state, asic, plan)
            guest.require(observed["asic_counts"]["ACL_ENTRY"] == 6, "ACL entries")
            if "installation" in result:
                guest.require(result["installation"] == observed, "changed installation")
            result["installation"] = observed
        elif phase == "detached":
            for name in plan["ACL_RULE"]:
                cfg.set_entry("ACL_RULE", tuple(name.split("|")), None)
            guest.wait_for(lambda: not state.keys("ACL_RULE_TABLE|WEB*"), "rule removal", 20)
            for name in plan["ACL_TABLE"]:
                cfg.set_entry("ACL_TABLE", name, None)
            guest.wait_for(clear, "ACL removal", 20)
        time.sleep(2)
        sample = measure(phase)
        entries = len(asic.keys("ASIC_STATE:SAI_OBJECT_TYPE_ACL_ENTRY:*"))
        guest.require(entries == (6 if bound else 0), "unstable ACL state")
        sample["entries"] = entries
        result["phases"][phase] = sample
    return result


if __name__ == "__main__":
    print(json.dumps(run(json.loads(sys.argv[1]))))
