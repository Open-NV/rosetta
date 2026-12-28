#!/usr/bin/env python3
"""One-guest DHCPv4 DORA probe using an isolated client namespace and veth."""

from __future__ import annotations

import ipaddress
import json
import os
import shlex
import socket
import struct
import subprocess
import sys
from pathlib import Path

NAMESPACE = "rosetta-dhcp-client"
BRIDGE = "br192"
SERVER_IF = "dhcp-peer"
CLIENT_IF = "dhcp-client"
VYOS_IF = "eth0"
VYOS_MAC = "52:54:00:12:34:56"
CLIENT_MAC = "02:00:00:00:00:21"
SERVER_ADDRESS = "192.0.2.1"
CLIENT_DNS = "192.0.2.53"
POOL_LOW = ipaddress.IPv4Address("192.0.2.100")
POOL_HIGH = ipaddress.IPv4Address("192.0.2.150")
LEASE_SECONDS = 3600
CANDIDATE = """set interfaces bridge br192 address 192.0.2.1/24
set interfaces bridge br192 member interface eth0
set service dhcp-server shared-network-name LAB-DHCP authoritative
set service dhcp-server shared-network-name LAB-DHCP subnet 192.0.2.0/24 subnet-id 10
set service dhcp-server shared-network-name LAB-DHCP subnet 192.0.2.0/24 range 0 start 192.0.2.100
set service dhcp-server shared-network-name LAB-DHCP subnet 192.0.2.0/24 range 0 stop 192.0.2.150
set service dhcp-server shared-network-name LAB-DHCP subnet 192.0.2.0/24 option default-router 192.0.2.1
set service dhcp-server shared-network-name LAB-DHCP subnet 192.0.2.0/24 option name-server 192.0.2.53
set service dhcp-server shared-network-name LAB-DHCP subnet 192.0.2.0/24 option domain-name lab.invalid
set service dhcp-server shared-network-name LAB-DHCP subnet 192.0.2.0/24 lease 3600
set protocols rpki cache '198.51.100.20' port '3323'
set protocols rpki cache '198.51.100.20' preference '100'
set protocols rpki cache '203.0.113.20' port '3323'
set protocols rpki cache '203.0.113.20' preference '200'
set protocols rpki polling-period '600'
"""
EXPECTED = tuple(tuple(shlex.split(line)) for line in CANDIDATE.splitlines() if line)
FAILURES = frozenset(
    {
        "preflight",
        "preflight_interfaces",
        "preflight_routes",
        "preflight_namespace",
        "configure",
        "commit",
        "readback",
        "bridge_validation",
        "namespace",
        "peer_setup",
        "broadcast_send",
        "discover_timeout",
        "offer_invalid",
        "request_timeout",
        "ack_invalid",
        "client_address",
        "client_route",
        "client_readback",
        "cleanup",
        "internal",
    }
)
BOOT_PORT = ("set", "interfaces", "ethernet", VYOS_IF)


class Failed(Exception):
    def __init__(self, reason: str):
        self.reason = reason if reason in FAILURES else "internal"
        super().__init__(self.reason)


def _env() -> dict[str, str]:
    return {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C", "HISTFILE": "/dev/null"}


def run(args, reason: str, *, stdin: bytes | None = None, timeout: float = 8.0) -> str:
    try:
        result = subprocess.run(
            args,
            input=stdin,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
            check=False,
            env=_env(),
        )
        if result.returncode:
            raise Failed(reason)
        return result.stdout.decode("ascii", errors="strict")
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        raise Failed(reason) from None


def _json(args, reason: str):
    try:
        value = json.loads(run(args, reason))
    except (ValueError, TypeError):
        raise Failed(reason) from None
    return value


def _all_set_lines(source: str) -> list[tuple[str, ...]]:
    rows = []
    for line in source.splitlines():
        if not line.strip().startswith("set "):
            continue
        try:
            words = tuple(shlex.split(line.strip()))
        except ValueError:
            raise Failed("readback") from None
        if not words or words[0] != "set":
            raise Failed("readback")
        rows.append(words)
    return rows


def _initial_config() -> list[tuple[str, ...]]:
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    source = run(
        launch,
        "readback",
        stdin=b"unset HISTFILE\nsource /opt/vyatta/etc/functions/script-template\nrun show configuration commands\n",
        timeout=40,
    )
    return _all_set_lines(source)


def encode_readback(source: str, initial: list[tuple[str, ...]]) -> str:
    baseline = list(initial)
    if len(baseline) != len(set(baseline)):
        raise Failed("readback")
    if any(row in EXPECTED for row in baseline):
        raise Failed("preflight")
    observed = []
    for row in _all_set_lines(source):
        if row in baseline:
            baseline.remove(row)
        elif row in EXPECTED and row not in observed:
            observed.append(row)
        else:
            raise Failed("readback")
    # A fresh live ISO may omit the empty Ethernet parent once br192 owns it.
    baseline = [row for row in baseline if row != BOOT_PORT]
    if baseline or set(observed) != set(EXPECTED) or len(observed) != len(EXPECTED):
        raise Failed("readback")
    source_lines = [line.strip() for line in source.splitlines() if line.strip().startswith("set ")]
    rendered = {}
    for line in source_lines:
        try:
            words = tuple(shlex.split(line))
        except ValueError:
            raise Failed("readback") from None
        if words in EXPECTED:
            if words in rendered or len(line.split()) != len(words):
                raise Failed("readback")
            mask = 0
            for index, (raw, word) in enumerate(zip(line.split(), words, strict=True)):
                if raw == "'" + word + "'":
                    mask |= 1 << index
                elif raw != word:
                    raise Failed("readback")
            rendered[words] = mask
    if set(rendered) != set(EXPECTED):
        raise Failed("readback")
    return ",".join(str(rendered[row]) for row in EXPECTED)


def verify_preflight() -> list[tuple[str, ...]]:
    if os.geteuid() != 0 or Path(__file__).resolve() != Path("/run/rosetta.py"):
        raise Failed("preflight")
    if not Path("/opt/vyatta/etc/functions/script-template").is_file():
        raise Failed("preflight")
    for name in ("ip", "python3", "sudo"):
        if not any((Path(directory) / name).exists() for directory in _env()["PATH"].split(":")):
            raise Failed("preflight")
    links = _json(["ip", "-j", "link", "show"], "preflight_interfaces")
    if not isinstance(links, list):
        raise Failed("preflight_interfaces")
    by_name = {row.get("ifname"): row for row in links if isinstance(row, dict)}
    eth = {name for name in by_name if isinstance(name, str) and name.startswith("eth")}
    if eth != {VYOS_IF} or by_name[VYOS_IF].get("address", "").lower() != VYOS_MAC:
        raise Failed("preflight_interfaces")
    routes = _json(["ip", "-j", "route", "show", "default"], "preflight_routes")
    if not isinstance(routes, list) or routes:
        raise Failed("preflight_routes")
    namespaces = run(["ip", "netns", "list"], "preflight_namespace")
    if any(line.split()[:1] == [NAMESPACE] for line in namespaces.splitlines()):
        raise Failed("preflight_namespace")
    for device in (BRIDGE, SERVER_IF):
        if device in by_name:
            raise Failed("preflight_interfaces")
    return _initial_config()


def configure_and_readback(initial: list[tuple[str, ...]]) -> str:
    commands = [
        "unset HISTFILE",
        "set +o history",
        "source /opt/vyatta/etc/functions/script-template",
        "configure || exit 20",
        *(line + " || exit 21" for line in CANDIDATE.splitlines() if line),
        "printf '\\nROSETTA_CONFIGURED\\n'",
        "commit || exit 22",
        "printf '\\nROSETTA_COMMITTED\\n'",
        "exit",
    ]
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    output = run(
        launch, "configure", stdin=("\n".join(commands) + "\n").encode("ascii"), timeout=120
    )
    if "ROSETTA_CONFIGURED" not in output:
        raise Failed("configure")
    if "ROSETTA_COMMITTED" not in output:
        raise Failed("commit")
    readback = run(
        launch,
        "readback",
        stdin=b"unset HISTFILE\nsource /opt/vyatta/etc/functions/script-template\nrun show configuration commands\n",
        timeout=40,
    )
    return encode_readback(readback, initial)


def _v4(raw: bytes) -> str:
    if len(raw) != 4:
        raise ValueError("address option width")
    return str(ipaddress.IPv4Address(raw))


def parse_options(packet: bytes) -> dict[int, bytes]:
    if len(packet) < 240 or packet[236:240] != b"\x63\x82\x53\x63":
        raise ValueError("short or invalid DHCP packet")
    result = {}
    offset = 240
    ended = False
    while offset < len(packet):
        code = packet[offset]
        offset += 1
        if code == 0:
            continue
        if code == 255:
            ended = True
            break
        if offset >= len(packet):
            raise ValueError("truncated option")
        length = packet[offset]
        offset += 1
        if offset + length > len(packet) or code in result:
            raise ValueError("invalid or duplicate option")
        result[code] = packet[offset : offset + length]
        offset += length
    if not ended:
        raise ValueError("missing end option")
    return result


def parse_response(packet: bytes, xid: int) -> tuple[str, dict[int, bytes]]:
    if len(packet) < 240:
        raise ValueError("short DHCP response")
    op, htype, hlen = packet[0], packet[1], packet[2]
    response_xid = struct.unpack_from("!I", packet, 4)[0]
    expected_mac = bytes.fromhex(CLIENT_MAC.replace(":", ""))
    if op != 2 or htype != 1 or hlen != 6 or response_xid != xid or packet[28:34] != expected_mac:
        raise ValueError("unexpected DHCP response")
    yiaddr = _v4(packet[16:20])
    options = parse_options(packet)
    if len(options.get(53, b"")) != 1 or len(options.get(54, b"")) != 4:
        raise ValueError("missing DHCP type or server identifier")
    return yiaddr, options


def build_packet(
    xid: int, message_type: int, *, requested: str | None = None, server: str | None = None
) -> bytes:
    chaddr = bytes.fromhex(CLIENT_MAC.replace(":", ""))
    bootp = struct.pack(
        "!BBBBIHH4s4s4s4s16s64s128s",
        1,
        1,
        6,
        0,
        xid,
        0,
        0x8000,
        b"\0" * 4,
        b"\0" * 4,
        b"\0" * 4,
        b"\0" * 4,
        chaddr + b"\0" * 10,
        b"\0" * 64,
        b"\0" * 128,
    )
    options = bytearray((53, 1, message_type, 55, 4, 1, 3, 6, 51, 61, 7, 1))
    options.extend(chaddr)
    if requested:
        options.extend((50, 4))
        options.extend(ipaddress.IPv4Address(requested).packed)
    if server:
        options.extend((54, 4))
        options.extend(ipaddress.IPv4Address(server).packed)
    options.append(255)
    return bootp + b"\x63\x82\x53\x63" + bytes(options)


def _check_fields(
    yiaddr: str, options: dict[int, bytes], expected_type: int
) -> dict[str, str | int]:
    if options.get(53) != bytes((expected_type,)):
        raise Failed("offer_invalid" if expected_type == 2 else "ack_invalid")
    yiaddr_address = ipaddress.IPv4Address(yiaddr)
    if (
        yiaddr_address not in ipaddress.IPv4Network("192.0.2.0/24")
        or not POOL_LOW <= yiaddr_address <= POOL_HIGH
    ):
        raise Failed("offer_invalid" if expected_type == 2 else "ack_invalid")
    try:
        server = _v4(options[54])
        mask = _v4(options[1])
        routers = options[3]
        dns = options[6]
        lease = struct.unpack("!I", options[51])[0]
        if len(routers) != 4 or len(dns) != 4:
            raise ValueError
        router, resolver = _v4(routers), _v4(dns)
    except (KeyError, ValueError, struct.error):
        raise Failed("offer_invalid" if expected_type == 2 else "ack_invalid") from None
    if (
        server != SERVER_ADDRESS
        or mask != "255.255.255.0"
        or router != SERVER_ADDRESS
        or resolver != CLIENT_DNS
        or lease != LEASE_SECONDS
    ):
        raise Failed("offer_invalid" if expected_type == 2 else "ack_invalid")
    return {"address": yiaddr, "router": router, "dns": resolver, "lease": lease}


def _broadcast(client, packet):
    try:
        if client.sendto(packet, ("255.255.255.255", 67)) != len(packet):
            raise Failed("broadcast_send")
    except OSError:
        raise Failed("broadcast_send") from None


def dhcp_exchange() -> dict[str, str | int]:
    xid = int.from_bytes(os.urandom(4), "big")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP) as client:
        client.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        client.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, CLIENT_IF.encode() + b"\0")
        client.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 0)
        client.bind(("0.0.0.0", 68))
        client.settimeout(5.0)
        offer = None
        for _ in range(3):
            _broadcast(client, build_packet(xid, 1))
            try:
                packet, source = client.recvfrom(1500)
            except socket.timeout:
                continue
            if source != (SERVER_ADDRESS, 67):
                continue
            try:
                yiaddr, options = parse_response(packet, xid)
                offer = _check_fields(yiaddr, options, 2)
                break
            except ValueError:
                continue
        if offer is None:
            raise Failed("discover_timeout")
        _broadcast(client, build_packet(xid, 3, requested=offer["address"], server=SERVER_ADDRESS))
        try:
            packet, source = client.recvfrom(1500)
        except socket.timeout:
            raise Failed("request_timeout") from None
        if source != (SERVER_ADDRESS, 67):
            raise Failed("ack_invalid")
        try:
            yiaddr, options = parse_response(packet, xid)
        except ValueError:
            raise Failed("ack_invalid") from None
        acknowledged = _check_fields(yiaddr, options, 5)
        if acknowledged != offer:
            raise Failed("ack_invalid")
        return acknowledged


def _client_address_state(expected_address: str) -> tuple[bool, bool]:
    address_rows = _json(
        ["ip", "-n", NAMESPACE, "-j", "address", "show", "dev", CLIENT_IF], "client_readback"
    )
    if (
        not isinstance(address_rows, list)
        or len(address_rows) != 1
        or not isinstance(address_rows[0], dict)
    ):
        raise Failed("client_readback")
    address_info = address_rows[0].get("addr_info")
    if not isinstance(address_info, list):
        raise Failed("client_readback")
    if not any(
        isinstance(row, dict)
        and row.get("family") == "inet"
        and row.get("local") == expected_address
        and row.get("prefixlen") == 24
        for row in address_info
    ):
        raise Failed("client_readback")
    route_rows = _json(["ip", "-n", NAMESPACE, "-j", "route", "show", "default"], "client_readback")
    if (
        not isinstance(route_rows, list)
        or len(route_rows) != 1
        or not isinstance(route_rows[0], dict)
    ):
        raise Failed("client_readback")
    row = route_rows[0]
    return True, row.get("gateway") == SERVER_ADDRESS and row.get("dev") == CLIENT_IF


def _bridge_ready() -> None:
    links = _json(["ip", "-d", "-j", "link", "show", "dev", BRIDGE], "bridge_validation")
    if not isinstance(links, list) or len(links) != 1 or not isinstance(links[0], dict):
        raise Failed("bridge_validation")
    linkinfo = links[0].get("linkinfo")
    if not isinstance(linkinfo, dict) or linkinfo.get("info_kind") != "bridge":
        raise Failed("bridge_validation")
    addresses = _json(["ip", "-j", "address", "show", "dev", BRIDGE], "bridge_validation")
    if not isinstance(addresses, list) or len(addresses) != 1:
        raise Failed("bridge_validation")
    infos = addresses[0].get("addr_info", [])
    if not any(
        row.get("family") == "inet"
        and row.get("local") == SERVER_ADDRESS
        and row.get("prefixlen") == 24
        for row in infos
        if isinstance(row, dict)
    ):
        raise Failed("bridge_validation")
    ports = _json(["ip", "-j", "link", "show", "master", BRIDGE], "bridge_validation")
    if not isinstance(ports, list) or {
        row.get("ifname") for row in ports if isinstance(row, dict)
    } != {VYOS_IF}:
        raise Failed("bridge_validation")


def _cleanup(namespace_created: bool, peer_created: bool) -> bool:
    ok = True
    # Delete the root-namespace veth endpoint first. Removing that endpoint
    # also removes its peer from the client namespace.
    if peer_created:
        try:
            result = subprocess.run(
                ["ip", "link", "del", "dev", SERVER_IF],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=8,
                check=False,
                env=_env(),
            )
            ok = ok and result.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            ok = False
    if namespace_created:
        try:
            result = subprocess.run(
                ["ip", "netns", "del", NAMESPACE],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=8,
                check=False,
                env=_env(),
            )
            ok = ok and result.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            ok = False
    return ok


def probe() -> tuple[str, str | dict[str, int]]:
    namespace_created = False
    peer_created = False
    reason = None
    details = None
    try:
        initial = verify_preflight()
        readback = configure_and_readback(initial)
        print("\nROSETTA_DHCP_READBACK " + readback, flush=True)
        _bridge_ready()
        run(["ip", "netns", "add", NAMESPACE], "namespace")
        namespace_created = True
        run(
            ["ip", "link", "add", SERVER_IF, "type", "veth", "peer", "name", CLIENT_IF],
            "peer_setup",
        )
        peer_created = True
        run(["ip", "link", "set", "dev", SERVER_IF, "master", BRIDGE], "peer_setup")
        run(["ip", "link", "set", "dev", SERVER_IF, "up"], "peer_setup")
        run(["ip", "link", "set", "dev", CLIENT_IF, "address", CLIENT_MAC], "peer_setup")
        run(["ip", "link", "set", "dev", CLIENT_IF, "netns", NAMESPACE], "peer_setup")
        run(["ip", "-n", NAMESPACE, "link", "set", "lo", "up"], "peer_setup")
        run(["ip", "-n", NAMESPACE, "link", "set", "dev", CLIENT_IF, "up"], "peer_setup")
        # The client exchange occurs entirely inside this newly created namespace.
        output = run(
            [
                "ip",
                "netns",
                "exec",
                NAMESPACE,
                sys.executable,
                "-I",
                "/run/rosetta.py",
                "--dhcp-client",
            ],
            "peer_setup",
            timeout=25,
        )
        try:
            lease = json.loads(output)
        except (ValueError, TypeError):
            raise Failed("ack_invalid") from None
        if not isinstance(lease, dict) or set(lease) != {"address", "router", "dns", "lease"}:
            if (
                isinstance(lease, dict)
                and set(lease) == {"failure"}
                and lease["failure"] in FAILURES
            ):
                raise Failed(lease["failure"])
            raise Failed("ack_invalid")
        try:
            in_pool = (
                isinstance(lease["address"], str)
                and POOL_LOW <= ipaddress.IPv4Address(lease["address"]) <= POOL_HIGH
            )
        except (KeyError, ValueError, TypeError):
            in_pool = False
        if (
            lease["router"] != SERVER_ADDRESS
            or lease["dns"] != CLIENT_DNS
            or lease["lease"] != LEASE_SECONDS
            or not in_pool
        ):
            raise Failed("ack_invalid")
        run(
            ["ip", "-n", NAMESPACE, "address", "add", lease["address"] + "/24", "dev", CLIENT_IF],
            "client_address",
        )
        run(
            [
                "ip",
                "-n",
                NAMESPACE,
                "route",
                "add",
                "default",
                "via",
                SERVER_ADDRESS,
                "dev",
                CLIENT_IF,
            ],
            "client_route",
        )
        address_configured, default_route_configured = _client_address_state(lease["address"])
        if not address_configured or not default_route_configured:
            raise Failed("client_readback")
        details = {
            "offer": 1,
            "ack": 1,
            "address_in_pool": 1,
            "subnet_mask": 1,
            "router_option": 1,
            "dns_option": 1,
            "lease_option": LEASE_SECONDS,
            "client_address": 1,
            "client_default_route": 1,
            "cleanup": 1,
        }
    except Failed as exc:
        reason = exc.reason
    except Exception:
        reason = "internal"
    finally:
        if not _cleanup(namespace_created, peer_created):
            reason = "cleanup"
    return ("FAIL", reason or "internal") if reason else ("PASS", details or {})


def marker(status: str, details: dict[str, int] | str) -> str:
    keys = (
        "offer",
        "ack",
        "address_in_pool",
        "subnet_mask",
        "router_option",
        "dns_option",
        "lease_option",
        "client_address",
        "client_default_route",
        "cleanup",
    )
    if status == "PASS" and isinstance(details, dict) and set(details) == set(keys):
        if (
            all(
                type(details[key]) is int and details[key] == 1
                for key in keys
                if key != "lease_option"
            )
            and details["lease_option"] == LEASE_SECONDS
        ):
            return "ROSETTA_DHCP status=PASS " + " ".join(f"{key}={details[key]}" for key in keys)
    reason = details if isinstance(details, str) and details in FAILURES else "internal"
    return f"ROSETTA_DHCP status=FAIL reason={reason}"


def _client_main() -> int:
    try:
        result = dhcp_exchange()
    except Failed as exc:
        result = {"failure": exc.reason}
    except Exception:
        result = {"failure": "internal"}
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


def main() -> int:
    if sys.argv[1:] == ["--dhcp-client"]:
        return _client_main()
    print("\nROSETTA_STARTED", flush=True)
    status, details = probe()
    print("\n" + marker(status, details), flush=True)
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
