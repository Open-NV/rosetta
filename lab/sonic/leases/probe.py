"""Fixed relay and server on an isolated veth pair inside the disposable lab."""

import csv
import hashlib
import json
import os
import socket
import subprocess
import time
from pathlib import Path

CONFIG = Path("/tmp/lease/config.json")
LOG = Path("/var/log/kea/kea-dhcp4.log")
LEASES = Path("/var/lib/kea/leases.csv")
CONTROL = Path("/run/kea/kea4-ctrl-socket")
HOOK = "/usr/lib/x86_64-linux-gnu/kea/hooks/libdhcp_run_script.so"
SERVER = "198.18.0.2"
RELAY = "192.0.2.1"
OTHER = "198.51.100.1"
LEFT = "02:00:00:00:00:01"
RIGHT = "02:00:00:00:00:02"


class Tables:
    def __init__(self, source):
        self.data = {**source, "DEVICE_METADATA": {"localhost": {"hostname": "switch0"}}}

    def get_config_db_table(self, table):
        return self.data.get(table, {})


def render(tables):
    from dhcp_cfggen import DhcpServCfgGenerator

    generator = DhcpServCfgGenerator(
        Tables(tables),
        HOOK,
        str(LEASES),
        "/bin/true",
        "dhcp_option.csv",
        str(CONFIG.parent / "kea-dhcp4.conf.j2"),
    )
    return generator.generate()[0]


def link():
    commands = [
        "link add eth0 type veth peer name relay0",
        f"link set eth0 address {LEFT}",
        f"link set relay0 address {RIGHT}",
        "link set eth0 up",
        "link set relay0 up",
        f"address add {SERVER}/30 dev eth0",
    ]
    for relay in (RELAY, OTHER):
        commands.extend(
            [
                f"route add {relay}/32 dev eth0",
                f"neigh add {relay} lladdr {RIGHT} dev eth0 nud permanent",
            ]
        )
    for line in commands:
        subprocess.run(["ip", *line.split()], check=True, timeout=4)


def exchange(sock, request, wait=1):
    from scapy.all import BOOTP, DHCP, Ether

    sock.send(bytes(request))
    end = time.monotonic() + wait
    while time.monotonic() < end:
        sock.settimeout(max(0.001, end - time.monotonic()))
        try:
            response = Ether(sock.recv(4096))
        except TimeoutError:
            break
        if (
            DHCP in response
            and response[BOOTP].op == 2
            and response[BOOTP].xid == request[BOOTP].xid
            and response[BOOTP].chaddr[:6] == request[BOOTP].chaddr[:6]
            and response[BOOTP].giaddr == request[BOOTP].giaddr
        ):
            return response
    return None


def message(request, kind, address=None, identifier=None):
    from scapy.all import BOOTP, DHCP, IP, UDP, Ether

    client, port, vendor, relay, requested = request
    options = [("message-type", kind), ("param_req_list", [1, 3, 6, 42, 51, 54, *requested])]
    if port:
        circuit = ("switch0:" + port).encode()
        options.append((82, bytes([1, len(circuit)]) + circuit))
    if vendor:
        options.append(("vendor_class_id", vendor.encode()))
    if identifier:
        options.append(("server_id", identifier))
    if address and identifier and kind == "request":
        options.append(("requested_addr", address))
    assigned = address if address and (not identifier or kind == "release") else "0.0.0.0"
    return (
        Ether(src=RIGHT, dst=LEFT)
        / IP(src=relay, dst=SERVER)
        / UDP(sport=67, dport=67)
        / BOOTP(
            op=1,
            hops=1,
            xid=1000 * client + (1 if assigned == "0.0.0.0" else 2),
            giaddr=relay,
            ciaddr=assigned,
            chaddr=bytes([2, 1, 0, 0, 1, client]),
        )
        / DHCP(options=[*options, "end"])
    )


def command(name, **args):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(2)
        s.connect(str(CONTROL))
        s.sendall(json.dumps({"command": name, "arguments": args}).encode())
        reply = json.loads(s.recv(65536))
        if reply["result"] != 0:
            raise RuntimeError("Kea command failed")
        return reply.get("arguments", {})


def stats():
    data = command("statistic-get-all")
    return {
        key: data[f"pkt4-{key}"][0][0]
        for key in ("discover-received", "offer-sent", "ack-sent", "release-received")
    }


def observe(reply):
    from ipaddress import IPv4Address

    from scapy.all import BOOTP, DHCP

    if not reply:
        return None
    # Read the option bytes independently of Scapy's option names.
    pkt = reply[BOOTP]
    opts = bytes(reply[DHCP])
    fields = {}
    while opts and opts[0] != 255:
        if opts[0] == 0:
            opts = opts[1:]
            continue
        code, length = opts[:2]
        if code in fields or len(opts) < length + 2:
            raise ValueError("Unexpected repeated or truncated DHCP option")
        fields[code] = opts[2 : 2 + length]
        opts = opts[2 + length :]
    result = {
        "message": fields[53][0],
        "address": pkt.yiaddr,
        "relay": pkt.giaddr,
        "lifetime": int.from_bytes(fields[51], "big"),
        "mask": str(IPv4Address(fields[1])),
        "server": str(IPv4Address(fields[54])),
    }
    for code in (3, 6, 42, 147, 148, 149, 224):
        if code in fields:
            result[str(code)] = fields[code].hex()
    return result


def clients(name):
    # Each tuple describes one independent synthetic client on this server.
    default = ("Ethernet0", "opennv-lab", RELAY, [147, 148, 149, 224])
    matching = ("Et1", *default[1:]) if name in ("alias", "port-alias") else default
    if name == "option60-address":
        # Send the nonmatching client while the single address is still free.
        yield (default[0], None, *default[2:])
    yield matching
    if name in (
        "port-ips",
        "two-access-ports",
        "two-circuits",
        "fallback",
        "fallback-reversed",
        "and-ranges",
    ):
        yield ("Ethernet4", *default[1:])
    if name in ("alias", "port-alias"):
        yield default
    if name in ("independent-classes", "shared-pool"):
        yield (default[0], "opennv-second", *default[2:])
    if name == "two-vlans":
        yield (*default[:2], OTHER, default[3])
    if name in ("and-ranges", "circuit-range"):
        yield (default[0], None, *default[2:])
    if name in ("circuit-range", "and-ranges"):
        yield (None, *default[1:])
    if name in ("custom-requested", "custom-always"):
        yield (*default[:3], [])
    if name == "custom-port":
        yield default


def client(sock, request):
    # A fresh transaction follows an offer. A later relayed DHCPREQUEST uses
    # ciaddr and omits both requested-address and server-identifier options.
    result = {}
    for _ in range(2):
        reply = exchange(sock, message(request, "discover"), wait=0.32)
        if reply:
            break
    result["offer"] = offer = observe(reply)
    if not offer:
        return result
    key = offer["address"]
    result["ack"] = observe(exchange(sock, message(request, "request", key, offer["server"])))
    if result["ack"]:
        result["rebind"] = observe(exchange(sock, message(request, "request", key)))
    return result


def run_case(name, source, sock):
    CONFIG.write_text(render(source))
    LEASES.unlink(missing_ok=True)
    CONTROL.unlink(missing_ok=True)
    LOG.unlink(missing_ok=True)
    server = subprocess.Popen(
        ["kea-dhcp4", "-c", str(CONFIG)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    try:
        for _ in range(160):
            if server.poll() is not None:
                raise RuntimeError("Kea failed to start: " + name)
            if CONTROL.exists():
                try:
                    command("status-get")
                    break
                except (ConnectionRefusedError, FileNotFoundError):
                    pass
            time.sleep(0.05)
        else:
            raise RuntimeError("Kea was not ready")
        result = {"config_sha256": hashlib.sha256(CONFIG.read_bytes()).hexdigest()}
        requests = [(i, *args) for i, args in enumerate(clients(name), 1)]
        result["clients"] = [client(sock, r) for r in requests]
        if name == "custom-port":
            first = result["clients"][0].get("ack")
            if first:
                sock.send(bytes(message(requests[0], "release", first["address"], first["server"])))
                for _ in range(40):
                    if stats()["release-received"] == 1:
                        break
                    time.sleep(0.025)
                result["after_release"] = client(sock, requests[1])
        result["counts"] = stats()
    finally:
        server.terminate()
        server.wait(timeout=5)
    if server.returncode != 0:
        raise RuntimeError("Kea did not stop cleanly")
    with LEASES.open() as handle:
        rows = list(csv.DictReader(handle))
        result["last_lifetimes"] = sorted(
            {row["address"]: int(row["valid_lifetime"]) for row in rows}.items()
        )
        if name == "custom-port":
            result["released"] = any(
                row["address"] == "192.0.2.55" and row["valid_lifetime"] == "0" for row in rows
            )
            result["changed_client"] = bool(rows) and rows[0]["hwaddr"] != rows[-1]["hwaddr"]
    return result


def main():
    if (
        not Path("/.dockerenv").is_file()
        or os.getcwd() != "/tmp/lease"
        or socket.if_nametoindex("lo") != 1
    ):
        raise RuntimeError("Run through the isolated launcher")
    if any(p.name.startswith(("eth", "relay")) for p in Path("/sys/class/net").iterdir()):
        raise RuntimeError("Requires an empty network")
    cases = json.loads(Path("inputs.json").read_bytes())
    link()
    from scapy.all import conf

    conf.verb = 0
    with socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3)) as sock:
        sock.bind(("relay0", 0))
        results = {k: run_case(k, v, sock) for k, v in cases.items()}
    print(
        json.dumps(
            {
                "version": subprocess.check_output(["kea-dhcp4", "-v"], text=True).strip(),
                "results": results,
            }
        )
    )


if __name__ == "__main__":
    main()
