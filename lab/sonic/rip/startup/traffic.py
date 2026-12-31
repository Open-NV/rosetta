"""Fixed IPv4 probes on two private SONiC VS Ethernet pairs, with no host connections."""

import json
import select
import socket
import struct
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path

MARKER = b"OpenNV/SONiC/static/"
STAGES = ("plain", "tagged", "withdrawn")
HOST = "192.0.2.1"
HOPS = {"first": "203.0.113.2", "second": "203.0.113.3"}
DEST = {"route": "198.51.100.129", "outside": "198.51.100.1", **HOPS, "return": HOST}
MACS = {k: bytes.fromhex("02000004000" + v[-1]) for k, v in HOPS.items()}
CLIENT = bytes.fromhex("020000000011")
PREFIX = "198.51.100.128/25"
VLAN = bytes.fromhex("810000d9")
IPV4 = b"\x08\x00"
COUNT = 8


def require(ok):
    if not ok:
        raise ValueError("Unexpected lab condition")


def checksum(data):
    data += b"\x00" * (len(data) % 2)
    total = sum(struct.unpack("!%dH" % (len(data) // 2), data))
    while total >> 16:
        total = (total & 65535) + (total >> 16)
    return total ^ 65535


def datagram(stage, kind, index, ttl):
    src = socket.inet_aton(HOPS["first"] if kind == "return" else HOST)
    dst = socket.inet_aton(DEST[kind])
    payload = MARKER + bytes((STAGES.index(stage), list(DEST).index(kind), index))
    length = 8 + len(payload)
    udp = struct.pack("!HHHH", 41700 + index, 42700, length, 0) + payload
    pseudo = src + dst + struct.pack("!HH", 17, length)
    udp = udp[:6] + struct.pack("!H", checksum(pseudo + udp) or 65535) + payload
    header = struct.pack("!BBHHHBBH4s4s", 69, 0, 20 + length, index, 0x4000, ttl, 17, 0, src, dst)
    return header[:10] + struct.pack("!H", checksum(header)) + header[12:] + udp


def ip(*args):
    result = subprocess.run(
        ["ip", *args],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=5,
    )
    require(result.returncode == 0)
    return result.stdout


def verify_links(stage):
    require(stage in STAGES and Path("/.dockerenv").is_file())
    require(Path("/dev/net/tun").is_char_device() and not ip("route", "show", "default"))
    require(Path("/proc/sys/net/ipv4/ip_forward").read_text().strip() == "1")
    base = Path("/sys/class/net")
    for idx in (1, 2):
        pair = (base / f"eth{idx}", base / f"peer{idx}")
        for a, b in (pair, pair[::-1]):
            require((a / "iflink").read_text() == (b / "ifindex").read_text())
            require((a / "carrier").read_text().strip() == "1")
    addresses = json.loads(ip("-j", "-4", "address", "show"))
    actual = {row["ifname"]: {a["local"] for a in row["addr_info"]} for row in addresses}
    ingress = "Ethernet0" if stage == "plain" else "Ethernet0.217"
    require(actual.get(ingress) == {"192.0.2.2"} and actual.get("Ethernet4") == {"203.0.113.1"})
    require(not any(actual.get(port) for port in ("eth1", "eth2", "peer1", "peer2")))
    require(set(DEST.values()).isdisjoint(set().union(*actual.values())))
    macs = {}
    for port in (ingress, "Ethernet4"):
        macs[port] = bytes.fromhex((base / port / "address").read_text().strip().replace(":", ""))
        require(macs[port] != bytes(6) and not macs[port][0] & 1)
    return ingress, macs


def neighbors(ingress):
    # Supply only L2 identities for simulated hosts. Leave routing to SONiC.
    for port, addr, mac in [
        (ingress, HOST, CLIENT),
        *[("Ethernet4", ip_, MACS[k]) for k, ip_ in HOPS.items()],
    ]:
        ip("neigh", "replace", addr, "lladdr", mac.hex(":"), "nud", "permanent", "dev", port)


def snapshot():
    import redis

    def table(index):
        return redis.Redis(
            unix_socket_path="/var/run/redis/redis.sock",
            db=index,
            decode_responses=True,
            socket_timeout=4,
        )

    app, asic, config = map(table, (0, 1, 4))

    def gateway(hop):
        return next((name for name, value in HOPS.items() if value == hop), "other")

    def lookup(db, key):
        if not db.exists(key):
            return []
        return [gateway(db.hget(key, "nexthop"))]

    keys = asic.scan_iter(match="ASIC_STATE:SAI_OBJECT_TYPE_ROUTE_ENTRY:*")
    exact = [key for key in keys if json.loads(key.split(":", 2)[2]).get("dest") == PREFIX]
    paths = []
    for key in exact:
        target = asic.hget(key, "SAI_ROUTE_ENTRY_ATTR_NEXT_HOP_ID")
        hop = asic.hget(
            "ASIC_STATE:SAI_OBJECT_TYPE_NEXT_HOP:" + (target or ""), "SAI_NEXT_HOP_ATTR_IP"
        )
        paths.append(gateway(hop))
    routes = json.loads(ip("-j", "-4", "route", "show", "table", "main"))
    return {
        "config_db": lookup(config, "STATIC_ROUTE|" + PREFIX),
        "app_db": lookup(app, "ROUTE_TABLE:" + PREFIX),
        "asic": sorted(paths),
        "linux": [
            gateway(r.get("gateway")) if r.get("dev") == "Ethernet4" else "other"
            for r in routes
            if r.get("dst") == PREFIX
        ],
        "neighbors": [k for k, addr in HOPS.items() if app.exists("NEIGH_TABLE:Ethernet4:" + addr)],
        "fpm_configured": fpm_configured(),
        "fpm_session": any(
            line.split()[2:4] == ["0100007F:0A3C", "01"]
            for line in Path("/proc/net/tcp").read_text().splitlines()[1:]
        ),
    }


def fpm_configured():
    cmd = subprocess.run(
        ["vtysh", "-c", "show running-config"],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=12,
    )
    if cmd.returncode or "end" not in cmd.stdout.splitlines():
        return None
    return any(line.strip().startswith("fpm address ") for line in cmd.stdout.splitlines())


def observe(stage, ingress, macs):
    counts = {
        kind: {"sent": 0, "ingress": 0, "egress": 0, "first": 0, "second": 0, "client": 0}
        for kind in DEST
    }
    errors = {"unexpected": 0, "duplicates": 0, "wrong_mac": 0, "wrong_link": 0}
    pending = {}
    seen = set()
    for kind in DEST:
        for index in range(COUNT):
            for ttl in (63, 64):
                pending[datagram(stage, kind, index, ttl)] = (kind, index, ttl)

    def record(port, frame, direction):
        # Only count the exact inner IPv4/UDP datagram. An ICMP error may quote a probe.
        if MARKER not in frame:
            return
        head = 18 if frame[12:16] == VLAN else 14
        if frame[head - 2 : head] != IPV4 or frame[head + 9 : head + 10] == b"\x01":
            return
        packet = frame[head:]
        if packet not in pending:
            errors["unexpected"] += 1
            return
        kind, index, ttl = pending[packet]
        reverse = kind == "return"
        incoming, outgoing = ("Ethernet4", ingress) if reverse else (ingress, "Ethernet4")
        if port in ("peer1", "peer2") and direction == socket.PACKET_OUTGOING:
            return
        if (kind, index, port) in seen:
            errors["duplicates"] += 1
            return
        seen.add((kind, index, port))
        if port == incoming and ttl == 64 and direction != socket.PACKET_OUTGOING:
            counts[kind]["ingress"] += 1
        elif port == outgoing and ttl == 63 and direction == socket.PACKET_OUTGOING:
            counts[kind]["egress"] += 1
        elif port == ("peer1" if reverse else "peer2") and ttl == 63:
            if frame[6:12] != macs[outgoing] or (not reverse and head != 14):
                errors["wrong_mac"] += 1
                return
            peer = next(
                (label for label, mac in {**MACS, "client": CLIENT}.items() if frame[:6] == mac),
                None,
            )
            if not peer or (peer == "client") != reverse:
                errors["wrong_mac"] += 1
                return
            counts[kind][peer] += 1
        else:
            errors["wrong_link"] += 1

    with ExitStack() as stack:
        sockets = {}
        for port in ("peer1", "peer2", ingress, "Ethernet4"):
            s = stack.enter_context(
                socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3))
            )
            s.bind((port, 0))
            s.setblocking(False)
            sockets[port] = s

        def collect(duration):
            deadline = time.monotonic() + duration
            while time.monotonic() < deadline:
                ready, _, _ = select.select(
                    list(sockets.values()), [], [], max(0, deadline - time.monotonic())
                )
                for channel in ready:
                    frame, address = channel.recvfrom(2048)
                    record(address[0], frame, address[2])

        for n in range(COUNT):
            for kind in DEST:
                if kind == "return":
                    port = "peer2"
                    prefix = macs["Ethernet4"] + MACS["first"]
                else:
                    port = "peer1"
                    prefix = macs[ingress] + CLIENT + (VLAN if stage != "plain" else b"")
                frame = prefix + IPV4 + datagram(stage, kind, n, 64)
                require(sockets[port].send(frame) == len(frame))
                counts[kind]["sent"] += 1
            collect(0.06)
        collect(2)
    return {"counts": counts, "errors": errors}


def trial(stage):
    ingress, macs = verify_links(stage)
    before = snapshot()
    neighbors(ingress)
    time.sleep(3)
    ready = snapshot()
    result = observe(stage, ingress, macs)
    return {"before": before, "ready": ready, **result, "after": snapshot()}


if __name__ == "__main__":
    try:
        print(json.dumps(trial(sys.argv[1])))
    except Exception as exc:
        trace = exc.__traceback__
        line = trace.tb_lineno
        while trace is not None:
            if trace.tb_frame.f_code.co_filename == "<string>":
                line = trace.tb_lineno
            trace = trace.tb_next
        print(json.dumps({"failed": "probe", "line": line, "type": type(exc).__name__}))
