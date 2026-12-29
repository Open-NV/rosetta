"""Bounded declaration-only Cisco application-hosting projections."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError
from .native import Statement

PROFILES = {"iosxe", "nxos", "iosxr"}
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}", re.ASCII)
_IOSXE_APP = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}", re.ASCII)
_IP = re.compile(r"[0-9.]+", re.ASCII)


def _fail(message="Invalid or unsupported Cisco application-hosting declaration"):
    raise ConfigError(message) from None


def _name(value, *, iosxe=False):
    regex = _IOSXE_APP if iosxe else _NAME
    if not isinstance(value, str) or not regex.fullmatch(value):
        _fail("Invalid Cisco application or VRF name")
    return value


def _ipv4(address, mask=None):
    try:
        if not isinstance(address, str) or not _IP.fullmatch(address):
            _fail("Invalid IPv4 application-hosting address")
        ip = ipaddress.IPv4Address(address)
        if mask is None:
            _fail("IPv4 address requires an explicit prefix or subnet mask")
        if type(mask) is int:
            if not 0 <= mask <= 32:
                _fail("Invalid IPv4 prefix length")
            network = ipaddress.IPv4Network(f"{ip}/{mask}", strict=False)
        else:
            if not isinstance(mask, str):
                _fail("Expected an explicit dotted subnet mask")
            netmask = ipaddress.IPv4Address(mask)
            network = ipaddress.IPv4Network(f"{ip}/{netmask}", strict=False)
            if netmask != network.netmask:
                _fail("Expected a subnet mask, not an inverse mask")
    except (TypeError, ValueError):
        _fail("Invalid IPv4 application-hosting address or subnet mask")
    if ip.is_unspecified or ip.is_multicast or ip == ipaddress.IPv4Address("255.255.255.255"):
        _fail("Application-hosting address must be a unicast IPv4 host")
    if network.prefixlen < 31 and ip in {network.network_address, network.broadcast_address}:
        _fail("Application-hosting address must be usable within its subnet")
    return str(ip), network


def _parse_prefix(value):
    if not isinstance(value, str) or value.count("/") != 1:
        _fail("Expected an IPv4 prefix")
    address, prefix = value.split("/", 1)
    if not re.fullmatch(r"(?:0|[1-9][0-9]?)", prefix, re.ASCII):
        _fail("Invalid IPv4 prefix length")
    ip, network = _ipv4(address, int(prefix))
    return ip, network


def validate(data):
    if not isinstance(data, dict) or not isinstance(data.get("profile"), str):
        _fail("Expected one Cisco platform application-hosting declaration")
    profile = data["profile"]
    if profile == "iosxe":
        if (
            set(data) != {"profile", "application"}
            or not isinstance(data["application"], list)
            or not data["application"]
        ):
            _fail("IOS XE requires application declarations")
        seen = set()
        assigned_ips = set()
        for app in data["application"]:
            if not isinstance(app, dict) or set(app) != {"id", "management-vnic"}:
                _fail("Only IOS XE app IDs and management vNIC declarations are modeled")
            app_id = _name(app["id"], iosxe=True)
            if app_id in seen:
                _fail("Duplicate IOS XE application ID")
            seen.add(app_id)
            vnic = app["management-vnic"]
            if not isinstance(vnic, dict) or set(vnic) - {
                "guest-interface",
                "ip-address",
                "netmask",
            }:
                _fail("Unsupported IOS XE management vNIC fields")
            if type(vnic.get("guest-interface")) is not int or vnic["guest-interface"] != 0:
                _fail("Only the documented IOS XE management guest-interface 0 is modeled")
            if ("ip-address" in vnic) != ("netmask" in vnic):
                _fail("IOS XE management IP address requires its dotted subnet mask")
            if "ip-address" in vnic:
                if not isinstance(vnic["netmask"], str):
                    _fail("Expected a dotted management subnet mask")
                _ipv4(vnic["ip-address"], vnic["netmask"])
                if vnic["ip-address"] in assigned_ips:
                    _fail("IOS XE application management addresses must be unique")
                assigned_ips.add(vnic["ip-address"])
        return data

    if profile == "nxos":
        if set(data) != {"profile", "feature-app-hosting", "host-bridge", "application"}:
            _fail("Expected NX-OS feature, bridge, and application declaration fields")
        if data["feature-app-hosting"] is not True:
            _fail("NX-OS app-hosting feature must be explicitly enabled")
        bridges, apps = data["host-bridge"], data["application"]
        if not isinstance(bridges, list) or not isinstance(apps, list) or not apps:
            _fail("NX-OS application declarations are required")
        bridge_map = {}
        assigned_ips = set()
        for row in bridges:
            if (
                not isinstance(row, dict)
                or set(row) - {"id", "address", "vrf"}
                or not {"id", "address"} <= set(row)
            ):
                _fail("Invalid NX-OS app-hosting bridge declaration")
            bridge_id = row["id"]
            if type(bridge_id) is not int or not 1 <= bridge_id <= 8 or bridge_id in bridge_map:
                _fail("NX-OS app-hosting bridge index must be unique and between 1 and 8")
            ip, network = _parse_prefix(row["address"])
            if network.prefixlen > 30 or ipaddress.IPv4Address(ip) in {
                network.network_address,
                network.broadcast_address,
            }:
                _fail("NX-OS bridge subnet must provide two assignable host addresses")
            if "vrf" in row:
                _name(row["vrf"])
                if row["vrf"].lower() == "management":
                    _fail("NX-OS app-hosting bridge does not support the management VRF")
            if ip in assigned_ips:
                _fail("NX-OS app-hosting bridge addresses must be unique")
            assigned_ips.add(ip)
            bridge_map[bridge_id] = (ip, network)
        seen = set()
        for app in apps:
            if not isinstance(app, dict) or set(app) not in ({"id"}, {"id", "vnic"}):
                _fail("Only NX-OS app IDs and an optional single vNIC declaration are modeled")
            app_id = _name(app["id"])
            if app_id in seen:
                _fail("Duplicate NX-OS application ID")
            seen.add(app_id)
            vnic = app.get("vnic")
            # An app ID alone is a useful declaration and is the shape in the
            # existing research fixture. It does not imply an install or start.
            if vnic is None:
                if "vnic" in app:
                    _fail("NX-OS absent vNIC must be omitted, not null")
                continue
            if not isinstance(vnic, dict) or "type" not in vnic:
                _fail("NX-OS application requires an explicit management or bridge vNIC")
            if vnic["type"] == "management":
                if (
                    set(vnic) != {"type", "guest-interface"}
                    or type(vnic.get("guest-interface")) is not int
                    or vnic["guest-interface"] != 0
                ):
                    _fail("Only the documented NX-OS management guest-interface 0 is modeled")
            elif vnic["type"] == "bridge":
                required = {
                    "type",
                    "bridge",
                    "guest-interface",
                    "guest-ip-address",
                    "default-gateway",
                }
                if not required <= set(vnic) or set(vnic) - (required | {"gateway-keyword"}):
                    _fail("NX-OS bridge vNIC requires bridge, guest address, and gateway fields")
                if "gateway-keyword" in vnic and vnic["gateway-keyword"] is not True:
                    _fail("NX-OS gateway-keyword is represented only when explicitly configured")
                bridge_id = vnic["bridge"]
                if (
                    type(bridge_id) is not int
                    or bridge_id not in bridge_map
                    or type(vnic.get("guest-interface")) is not int
                    or vnic["guest-interface"] != 0
                ):
                    _fail("NX-OS bridge vNIC references an undefined bridge or interface")
                guest_ip, guest_network = _parse_prefix(vnic["guest-ip-address"])
                gateway = vnic["default-gateway"]
                bridge_ip, bridge_network = bridge_map[bridge_id]
                if (
                    guest_network != bridge_network
                    or not isinstance(gateway, str)
                    or gateway != bridge_ip
                    or guest_ip == bridge_ip
                    or guest_ip in assigned_ips
                ):
                    _fail("NX-OS bridge and guest addresses must share the declared bridge subnet")
                assigned_ips.add(guest_ip)
            else:
                _fail("Unsupported NX-OS application vNIC type")
        return data

    if profile == "iosxr":
        if set(data) not in ({"profile", "peer"}, {"profile", "peer", "memory-limit-percent"}):
            _fail("Expected IOS XR appmgr peer and optional memory limit fields")
        peer = data["peer"]
        if not isinstance(peer, dict) or set(peer) != {"active", "standby"}:
            _fail("IOS XR appmgr requires active and standby peer addresses")
        parsed = {}
        for role in ("active", "standby"):
            parsed[role] = _parse_prefix(peer[role])
        if (
            parsed["active"][0] == parsed["standby"][0]
            or parsed["active"][1] != parsed["standby"][1]
        ):
            _fail("IOS XR active and standby peers must be distinct addresses in one subnet")
        limit = data.get("memory-limit-percent")
        if "memory-limit-percent" in data and (type(limit) is not int or not 1 <= limit <= 25):
            _fail("IOS XR memory limit must be an integer percentage from 1 through 25")
        return data
    _fail("Unsupported Cisco application-hosting profile")


class Projection:
    """Consume only documented app-hosting declaration commands."""

    def __init__(self, profile):
        if profile not in PROFILES:
            _fail("Expected iosxe, nxos, or iosxr application-hosting profile")
        self.profile = profile
        self.applications = {}
        self.bridges = {}
        self.feature = False
        self.peers = {}
        self.memory_limit = None
        self.saw_appmgr = False

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement):
            return False
        line, parents = statement.command, statement.parents
        if self.profile == "iosxe":
            if not parents and line.startswith("app-hosting appid "):
                match = re.fullmatch(
                    r"app-hosting appid ([A-Za-z0-9][A-Za-z0-9_-]{0,31})", line, re.ASCII
                )
                if not match:
                    _fail()
                app_id = match[1]
                if app_id in self.applications:
                    _fail("Duplicate IOS XE application declaration")
                self.applications[app_id] = {"id": app_id, "management-vnic": None}
                return True
            if len(parents) == 1 and parents[0].startswith("app-hosting appid "):
                app_id = parents[0].split()[-1]
                if app_id not in self.applications:
                    _fail("Malformed IOS XE application context")
                app = self.applications[app_id]
                match = re.fullmatch(r"app-vnic management guest-interface (0)", line, re.ASCII)
                if match:
                    if app["management-vnic"] is not None:
                        _fail("Duplicate IOS XE management vNIC")
                    app["management-vnic"] = {"guest-interface": int(match[1])}
                    return True
                if line.startswith("app-vnic "):
                    _fail("Only the IOS XE management vNIC declaration is modeled")
            if len(parents) == 2 and parents[0].startswith("app-hosting appid "):
                app_id = parents[0].split()[-1]
                if (
                    app_id not in self.applications
                    or self.applications[app_id]["management-vnic"] is None
                ):
                    _fail("Malformed IOS XE management vNIC context")
                vnic = self.applications[app_id]["management-vnic"]
                match = re.fullmatch(r"guest-ipaddress ([0-9.]+) netmask ([0-9.]+)", line, re.ASCII)
                if match:
                    if "ip-address" in vnic:
                        _fail("Duplicate IOS XE guest IP address")
                    _ipv4(match[1], match[2])
                    vnic["ip-address"], vnic["netmask"] = match.groups()
                    return True
                _fail("Unsupported IOS XE management vNIC command")
            if parents and parents[0].startswith("app-hosting appid "):
                _fail("Unsupported IOS XE application-hosting command")
            return False

        if self.profile == "nxos":
            if not parents and line == "feature app-hosting":
                if self.feature:
                    _fail("Duplicate NX-OS app-hosting feature declaration")
                self.feature = True
                return True
            if not parents and line.startswith("feature ") and "app-hosting" in line:
                _fail("Unsupported NX-OS app-hosting feature command")
            if not parents and line.startswith("app-hosting bridge "):
                if not self.feature:
                    _fail("NX-OS app-hosting feature must precede declarations")
                match = re.fullmatch(r"app-hosting bridge ([1-8])", line, re.ASCII)
                if not match:
                    _fail("Invalid NX-OS app-hosting bridge index")
                bridge_id = int(match[1])
                if bridge_id in self.bridges:
                    _fail("Duplicate NX-OS app-hosting bridge")
                self.bridges[bridge_id] = {"id": bridge_id}
                return True
            if not parents and line.startswith("app-hosting appid "):
                if not self.feature:
                    _fail("NX-OS app-hosting feature must precede declarations")
                match = re.fullmatch(
                    r"app-hosting appid ([A-Za-z0-9][A-Za-z0-9_-]{0,31})", line, re.ASCII
                )
                if not match:
                    _fail("Invalid NX-OS app ID declaration")
                app_id = match[1]
                if app_id in self.applications:
                    _fail("Duplicate NX-OS app ID")
                self.applications[app_id] = {"id": app_id}
                return True
            if len(parents) == 1 and parents[0].startswith("app-hosting bridge "):
                parent = re.fullmatch(r"app-hosting bridge ([1-8])", parents[0])
                if not parent:
                    _fail("Invalid NX-OS bridge context")
                bridge_id = int(parent[1])
                if bridge_id not in self.bridges:
                    _fail("Malformed NX-OS bridge context")
                bridge = self.bridges[bridge_id]
                if line.startswith("ip address "):
                    match = re.fullmatch(r"ip address ([0-9.]+/[0-9]{1,2})", line, re.ASCII)
                    if not match or "address" in bridge:
                        _fail("Invalid or duplicate NX-OS bridge IP address")
                    ip, network = _parse_prefix(match[1])
                    bridge["address"] = f"{ip}/{network.prefixlen}"
                    return True
                if line.startswith("vrf member "):
                    match = re.fullmatch(
                        r"vrf member ([A-Za-z0-9][A-Za-z0-9_.-]{0,63})", line, re.ASCII
                    )
                    if not match or "vrf" in bridge:
                        _fail("Invalid or duplicate NX-OS bridge VRF")
                    bridge["vrf"] = match[1]
                    return True
                _fail("Unsupported NX-OS app-hosting bridge setting")
            if len(parents) == 1 and parents[0].startswith("app-hosting appid "):
                app_id = parents[0].split()[-1]
                if app_id not in self.applications:
                    _fail("Malformed NX-OS application context")
                app = self.applications[app_id]
                management = re.fullmatch(
                    r"app-vnic management guest-interface (0)", line, re.ASCII
                )
                bridge = re.fullmatch(
                    r"app-vnic (gateway )?bridge ([1-8]) guest-interface (0)", line, re.ASCII
                )
                if management:
                    if "vnic" in app:
                        _fail("Duplicate NX-OS application vNIC")
                    app["vnic"] = {"type": "management", "guest-interface": int(management[1])}
                    return True
                if bridge:
                    if "vnic" in app:
                        _fail("Duplicate NX-OS application vNIC")
                    app["vnic"] = {
                        "type": "bridge",
                        "bridge": int(bridge[2]),
                        "guest-interface": int(bridge[3]),
                    }
                    if bridge[1]:
                        app["vnic"]["gateway-keyword"] = True
                    return True
                if line.startswith("app-vnic "):
                    _fail("Unsupported NX-OS application vNIC")
                if line.startswith("app-default-gateway "):
                    match = re.fullmatch(
                        r"app-default-gateway ([0-9.]+) guest-interface (0)", line, re.ASCII
                    )
                    if not match or app.get("vnic") is None or app["vnic"]["type"] != "bridge":
                        _fail("NX-OS app default gateway requires a bridge vNIC")
                    vnic = app["vnic"]
                    if "default-gateway" in vnic or int(match[2]) != vnic["guest-interface"]:
                        _fail("Duplicate or mismatched NX-OS app default gateway")
                    try:
                        vnic["default-gateway"] = str(ipaddress.IPv4Address(match[1]))
                    except ValueError:
                        _fail("Invalid NX-OS app default gateway")
                    return True
            if len(parents) == 2 and parents[0].startswith("app-hosting appid "):
                app_id = parents[0].split()[-1]
                app = self.applications.get(app_id)
                if not app or not app.get("vnic") or app["vnic"]["type"] != "bridge":
                    _fail("Malformed NX-OS bridge vNIC context")
                match = re.fullmatch(r"guest-ipaddress ([0-9.]+/[0-9]{1,2})", line, re.ASCII)
                if not match or "guest-ip-address" in app["vnic"]:
                    _fail("Invalid or duplicate NX-OS guest address")
                ip, network = _parse_prefix(match[1])
                app["vnic"]["guest-ip-address"] = f"{ip}/{network.prefixlen}"
                return True
            if parents and (
                parents[0].startswith("app-hosting appid ")
                or parents[0].startswith("app-hosting bridge ")
            ):
                _fail("Unsupported NX-OS app-hosting declaration")
            return False

        if not parents and line == "appmgr":
            if self.saw_appmgr:
                _fail("Duplicate IOS XR appmgr header")
            self.saw_appmgr = True
            return True
        if not parents and line.startswith("appmgr resources containers limit memory "):
            match = re.fullmatch(
                r"appmgr resources containers limit memory ([0-9]{1,2})", line, re.ASCII
            )
            if not match or self.memory_limit is not None:
                _fail("Invalid or duplicate IOS XR appmgr memory limit")
            self.memory_limit = int(match[1])
            if not 1 <= self.memory_limit <= 25:
                _fail("IOS XR appmgr memory limit must be between 1 and 25 percent")
            return True
        if parents == ("appmgr",):
            match = re.fullmatch(
                r"peer (active|standby) ([0-9.]+(?:/[0-9]{1,2}| [0-9.]+))", line, re.ASCII
            )
            if match:
                role, value = match.groups()
                if role in self.peers:
                    _fail("Duplicate IOS XR appmgr peer address")
                if " " in value:
                    address, mask = value.split()
                    ip, network = _ipv4(address, mask)
                else:
                    ip, network = _parse_prefix(value)
                self.peers[role] = f"{ip}/{network.prefixlen}"
                return True
            _fail("Unsupported IOS XR appmgr setting")
        if parents and parents[0] == "appmgr":
            _fail("Unsupported nested IOS XR appmgr setting")
        return False

    def data(self):
        if self.profile == "iosxe":
            if not self.applications:
                return None
            data = {"profile": self.profile, "application": list(self.applications.values())}
        elif self.profile == "nxos":
            if not self.feature and not self.applications and not self.bridges:
                return None
            data = {
                "profile": self.profile,
                "feature-app-hosting": self.feature,
                "host-bridge": list(self.bridges.values()),
                "application": list(self.applications.values()),
            }
        else:
            if not self.peers and self.memory_limit is None and not self.saw_appmgr:
                return None
            if set(self.peers) != {"active", "standby"}:
                _fail("IOS XR appmgr requires both active and standby peer addresses")
            data = {
                "profile": self.profile,
                "peer": dict(self.peers),
            }
            if self.memory_limit is not None:
                data["memory-limit-percent"] = self.memory_limit
        validate(data)
        return data


def render(profile, data):
    if not isinstance(data, dict) or profile != data.get("profile"):
        _fail("Cisco application-hosting data does not match its profile")
    validate(data)
    lines = []
    if profile == "iosxe":
        for app in data["application"]:
            lines.append(f"app-hosting appid {app['id']}")
            vnic = app["management-vnic"]
            lines.append(f" app-vnic management guest-interface {vnic['guest-interface']}")
            if "ip-address" in vnic:
                lines.append(f"  guest-ipaddress {vnic['ip-address']} netmask {vnic['netmask']}")
    elif profile == "nxos":
        if data["feature-app-hosting"]:
            lines.append("feature app-hosting")
        for bridge in data["host-bridge"]:
            lines.append(f"app-hosting bridge {bridge['id']}")
            lines.append(f" ip address {bridge['address']}")
            if "vrf" in bridge:
                lines.append(f" vrf member {bridge['vrf']}")
        for app in data["application"]:
            lines.append(f"app-hosting appid {app['id']}")
            vnic = app.get("vnic")
            if vnic is None:
                continue
            if vnic["type"] == "management":
                lines.append(f" app-vnic management guest-interface {vnic['guest-interface']}")
            else:
                gateway = "gateway " if vnic.get("gateway-keyword") is True else ""
                lines.append(
                    f" app-vnic {gateway}bridge {vnic['bridge']} guest-interface {vnic['guest-interface']}"
                )
                lines.append(f"  guest-ipaddress {vnic['guest-ip-address']}")
                lines.append(
                    f" app-default-gateway {vnic['default-gateway']} guest-interface {vnic['guest-interface']}"
                )
    else:
        lines.append("appmgr")
        lines.append(f" peer active {data['peer']['active']}")
        lines.append(f" peer standby {data['peer']['standby']}")
        if "memory-limit-percent" in data:
            lines.append(f"appmgr resources containers limit memory {data['memory-limit-percent']}")
    return "\n".join(lines) + "\n"
