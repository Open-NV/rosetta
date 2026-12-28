"""Typed MPLS forwarding and LDP configuration subset."""

from __future__ import annotations

import re

from . import eos_carrier
from .model import ConfigError, ip
from .native import Statement

PROFILES = {"ios", "iosxe", "iosxe_sdwan", "eos", "iosxr", "nxos", "vyos"}


class Projection:
    """Consume only documented MPLS and LDP settings for one native profile."""

    def __init__(self, profile: str):
        if profile not in PROFILES:
            raise ConfigError("Unsupported MPLS profile")
        self.profile = profile
        self._nxos_context = False
        self.config: dict = {"profile": profile}
        self._pending_transport: set[str] = set()

    def _set(self, key: str, value) -> None:
        if key in self.config:
            raise ConfigError("Conflicting MPLS setting")
        self.config[key] = value

    def _iface(self, name: str) -> dict:
        rows = self.config.setdefault("interface", [])
        for row in rows:
            if row["name"] == name:
                return row
        row = {"name": name}
        rows.append(row)
        return row

    @staticmethod
    def _assign_once(row: dict, key: str, value) -> None:
        if key in row:
            raise ConfigError("Duplicate MPLS interface setting")
        row[key] = value

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement):
            return False
        line, parents = statement.command, statement.parents
        p = self.profile

        if p == "iosxe_sdwan":
            # A cEdge uses BGP labels. Do not infer autonomous LDP or CEF.
            if not parents and (
                family := re.fullmatch(
                    r"mpls label mode all-vrfs protocol bgp-(vpnv[46]) per-vrf", line
                )
            ):
                self._set(family[1] + "-per-vrf", True)
                return True
            if not parents and (
                numbers := re.fullmatch(
                    r"mpls label range ([1-9][0-9]{0,6}) ([1-9][0-9]{0,6}) static ([1-9][0-9]{0,6}) ([1-9][0-9]{0,6})",
                    line,
                )
            ):
                self._set(
                    "label-range", dict(zip(LABEL_KEYS, map(int, numbers.groups()), strict=True))
                )
                return True
            if (
                len(parents) == 1
                and parents[0].startswith("interface ")
                and line == "mpls bgp forwarding"
            ):
                self._assign_once(self._iface(parents[0][10:]), "bgp-forwarding", True)
                return True
            return False

        if p in {"ios", "iosxe", "eos"}:
            if not parents and line == "mpls ip":
                self._set("forwarding", True)
                return True
        if p in {"ios", "iosxe"} and not parents and line == "ip cef":
            self._set("cef-enabled", True)
            return True
        if p in {"ios", "iosxe"}:
            if not parents and line == "mpls label protocol ldp":
                self._set("label-protocol", "ldp")
                return True
            if not parents and (m := re.fullmatch(r"mpls ldp router-id (\S+)( force)?", line)):
                self._set("router-id", m[1])
                if m[2]:
                    self._set("router-id-force", True)
                return True
            if (
                len(parents) == 1
                and (m := re.fullmatch(r"interface (\S+)", parents[0]))
                and line == "mpls ip"
            ):
                self._assign_once(self._iface(m[1]), "mpls-forwarding", True)
                return True

        if p == "eos":
            if eos_carrier.consume(self.config, parents, line):
                return True
            if not parents and line == "mpls ldp":
                self._set("ldp-enabled", True)
                return True
            if len(parents) == 1 and parents[0] == "mpls ldp":
                if line in {"shutdown", "no shutdown"}:
                    self._set("ldp-admin-enabled", line == "no shutdown")
                    return True
                if m := re.fullmatch(r"neighbor ([0-9.]+) targeted", line):
                    self._targeted(m[1])
                    return True

        if p == "nxos":
            if not parents and line == "install feature-set mpls":
                self._set("nxos-feature-set-installed", True)
                return True
            if not parents and line == "feature-set mpls":
                self._set("nxos-feature-set-enabled", True)
                return True
            if not parents and line == "feature mpls static":
                self._set("nxos-static-enabled", True)
                return True
            if not parents and line == "feature mpls ldp":
                self._set("ldp-enabled", True)
                return True
            if not parents and line == "mpls ldp configuration":
                if self._nxos_context:
                    raise ConfigError("Duplicate NX-OS LDP configuration context")
                self._nxos_context = True
                return True
            if parents == ("mpls ldp configuration",) and (
                m := re.fullmatch(r"router-id (loopback[0-9]+) force", line, re.IGNORECASE)
            ):
                self._set("router-id", m[1])
                self._set("router-id-force", True)
                return True

        if p == "iosxr":
            if not parents and line == "mpls ldp":
                self._set("ldp-enabled", True)
                return True
            if parents == ("mpls ldp",):
                if m := re.fullmatch(r"router-id ([0-9.]+)", line):
                    self._set("router-id", ip(m[1], family=4))
                    return True
                if line == "discovery targeted-hello accept":
                    self._set("targeted-hello-accept", True)
                    return True
                if m := re.fullmatch(r"interface (\S+)", line):
                    self._assign_once(self._iface(m[1]), "ldp-enabled", True)
                    return True
                if m := re.fullmatch(r"vrf (\S+)", line):
                    self._vrf(m[1])
                    return True
            if (
                len(parents) == 2
                and parents[0] == "mpls ldp"
                and parents[1].startswith("vrf ")
                and (m := re.fullmatch(r"router-id ([0-9.]+)", line))
            ):
                self._assign_once(
                    self._vrf(parents[1].removeprefix("vrf ")),
                    "router-id",
                    ip(m[1], family=4),
                )
                return True
            if (
                len(parents) == 3
                and parents[0] == "mpls ldp"
                and (m := re.fullmatch(r"discovery transport-address ([0-9.]+)", line))
            ):
                if (
                    re.fullmatch(r"interface \S+", parents[1])
                    and parents[2] == "address-family ipv4"
                ):
                    name = parents[1].removeprefix("interface ")
                    self._assign_once(self._iface(name), "transport-address", ip(m[1], family=4))
                    self._pending_transport.discard(name)
                    return True
            if (
                parents[:1] == ("mpls ldp",)
                and len(parents) == 2
                and (m := re.fullmatch(r"interface (\S+)", parents[1]))
                and line == "address-family ipv4"
            ):
                self._pending_transport.add(m[1])
                return True

        if p == "vyos" and statement.fields:
            return self._vyos(tuple(statement.fields))
        return False

    def _targeted(self, address: str) -> None:
        address = ip(address, family=4)
        rows = self.config.setdefault("targeted-neighbor", [])
        if any(row["address"] == address for row in rows):
            raise ConfigError("Duplicate targeted LDP neighbor")
        rows.append({"address": address})

    def _vrf(self, name: str) -> dict:
        rows = self.config.setdefault("ldp-vrf", [])
        row = next((item for item in rows if item["name"] == name), None)
        if row is None:
            row = {"name": name}
            rows.append(row)
        return row

    def _vyos(self, fields: tuple[str, ...]) -> bool:
        if len(fields) >= 4 and fields[:3] == ("set", "protocols", "mpls"):
            tail = fields[3:]
            if len(tail) == 2 and tail[0] == "interface":
                self._assign_once(self._iface(tail[1]), "mpls-forwarding", True)
                return True
            if tail == ("parameters", "no-propagate-ttl"):
                self._set("no-propagate-ttl", True)
                return True
            if len(tail) == 3 and tail[:2] == ("parameters", "maximum-ttl"):
                value = _integer(tail[2], 1, 255)
                self._set("maximum-ttl", value)
                return True
            if tail[:1] == ("ldp",):
                ldp = tail[1:]
                if len(ldp) == 2 and ldp[0] == "router-id":
                    self._set("router-id", ip(ldp[1], family=4))
                    return True
                if len(ldp) == 2 and ldp[0] == "interface":
                    self._assign_once(self._iface(ldp[1]), "ldp-enabled", True)
                    return True
                if len(ldp) == 3 and ldp[:2] == ("discovery", "transport-ipv4-address"):
                    self._set("transport-address", ip(ldp[2], family=4))
                    return True
                if ldp == ("targeted-neighbor", "ipv4", "enable"):
                    self._set("targeted-ipv4-enabled", True)
                    return True
                if len(ldp) == 4 and ldp[:3] == ("targeted-neighbor", "ipv4", "address"):
                    self._targeted(ldp[3])
                    return True
                if (
                    len(ldp) == 4
                    and ldp[:2] == ("targeted-neighbor", "ipv4")
                    and ldp[2] in {"hello-interval", "hello-holdtime"}
                ):
                    self._set("targeted-" + ldp[2], _integer(ldp[3], 1, 65535))
                    return True
        return False

    def data(self) -> dict | None:
        if self._nxos_context and "router-id" not in self.config:
            raise ConfigError("Empty NX-OS LDP configuration context")
        if self._pending_transport:
            raise ConfigError("Incomplete MPLS interface address family")
        if set(self.config) == {"profile"}:
            return None
        validate(self.config)
        return self.config


def _integer(text: str, low: int, high: int) -> int:
    if not re.fullmatch(r"0|[1-9][0-9]{0,4}", text):
        raise ConfigError("Invalid MPLS integer")
    value = int(text)
    if not low <= value <= high:
        raise ConfigError("MPLS integer out of range")
    return value


LABEL_KEYS = ("dynamic-start", "dynamic-end", "static-start", "static-end")
SERVICE_FAMILIES = ("vpnv4", "vpnv6")


def _validate_csc(data):
    flags = {family + "-per-vrf" for family in SERVICE_FAMILIES}
    if set(data) - {"profile", "label-range", "interface"} - flags or any(
        data[key] is not True for key in flags.intersection(data)
    ):
        raise ConfigError("Unexpected managed MPLS option")
    if "label-range" in data:
        block = data["label-range"]
        if (
            not isinstance(block, dict)
            or set(block) != set(LABEL_KEYS)
            or any(type(v) is not int or not 16 <= v <= 1048575 for v in block.values())
        ):
            raise ConfigError("Invalid MPLS label pool")
        low, high, fixed_low, fixed_high = (block[k] for k in LABEL_KEYS)
        if low > high or fixed_low > fixed_high or not (high < fixed_low or fixed_high < low):
            raise ConfigError("Overlapping or reversed MPLS label pools")
    if "interface" in data:
        if not isinstance(data["interface"], list) or not data["interface"]:
            raise ConfigError("Expected managed MPLS interfaces")
        names = set()
        for port in data["interface"]:
            if (
                not isinstance(port, dict)
                or set(port) != {"name", "bgp-forwarding"}
                or port["bgp-forwarding"] is not True
                or not isinstance(port["name"], str)
                or not re.fullmatch(
                    r"(?:GigabitEthernet|TenGigabitEthernet)[0-9]+(?:/[0-9]+){0,3}", port["name"]
                )
                or port["name"] in names
            ):
                raise ConfigError("Invalid managed BGP forwarding port")
            names.add(port["name"])


def validate_device(device):
    settings = device["mpls"]
    if settings["profile"] == "eos" and eos_carrier.PANEL in settings:
        eos_carrier.validate_device(device)
    if settings["profile"] != "iosxe_sdwan":
        return
    ports = {i["name"]: i["config"] for i in device.get("interfaces", {}).get("interface", [])}
    for attachment in settings.get("interface", []):
        if set(ports.get(attachment["name"], {})) & {
            "vrf",
            "mode",
            "access-vlan",
            "trunk-allowed",
            "native-vlan",
        }:
            raise ConfigError("Managed BGP label forwarding requires a routed global VRF port")


def validate(data: dict) -> None:
    if not isinstance(data, dict) or data.get("profile") not in PROFILES:
        raise ConfigError("Invalid MPLS profile data")
    profile = data["profile"]
    if len(data) < 2:
        raise ConfigError("Empty MPLS configuration")
    if profile == "iosxe_sdwan":
        _validate_csc(data)
        return
    if profile == "eos":
        eos_carrier.validate(data)
    if profile in {"ios", "iosxe", "nxos"} and "router-id" in data:
        if not re.fullmatch(r"(?i)loopback[0-9]+", data["router-id"]):
            raise ConfigError("Expected a loopback LDP router ID")
        if profile == "nxos" and data.get("router-id-force") is not True:
            raise ConfigError("Only the explicit NX-OS forced form is supported")
    if profile == "iosxr" and data.get("ldp-enabled") is not True:
        raise ConfigError("Missing XR LDP context")
    if (
        profile == "eos"
        and {"targeted-neighbor", "ldp-admin-enabled"} & data.keys()
        and data.get("ldp-enabled") is not True
    ):
        raise ConfigError("Missing EOS LDP context")
    if "label-protocol" in data and data["label-protocol"] != "ldp":
        raise ConfigError("Unsupported label protocol")
    if profile in {"iosxr", "vyos"}:
        for field in ("router-id", "transport-address"):
            if field in data:
                ip(data[field], family=4)
    supported = {
        "ios": {
            "profile",
            "interface",
            "cef-enabled",
            "forwarding",
            "label-protocol",
            "router-id",
            "router-id-force",
        },
        "iosxe": {
            "profile",
            "interface",
            "cef-enabled",
            "forwarding",
            "label-protocol",
            "router-id",
            "router-id-force",
        },
        "eos": {
            "profile",
            "forwarding",
            "ldp-enabled",
            "ldp-admin-enabled",
            "targeted-neighbor",
            eos_carrier.PW,
            eos_carrier.PANEL,
        },
        "iosxr": {
            "profile",
            "ldp-enabled",
            "router-id",
            "interface",
            "targeted-hello-accept",
            "ldp-vrf",
        },
        "nxos": {
            "profile",
            "nxos-feature-set-installed",
            "nxos-feature-set-enabled",
            "nxos-static-enabled",
            "ldp-enabled",
            "router-id",
            "router-id-force",
        },
        "vyos": {
            "profile",
            "interface",
            "router-id",
            "transport-address",
            "maximum-ttl",
            "no-propagate-ttl",
            "targeted-neighbor",
            "targeted-ipv4-enabled",
            "targeted-hello-interval",
            "targeted-hello-holdtime",
        },
    }
    if set(data) - supported[profile]:
        raise ConfigError("MPLS setting is unsupported on this profile")
    for name in (
        "forwarding",
        "cef-enabled",
        "router-id-force",
        "ldp-enabled",
        "targeted-hello-accept",
        "no-propagate-ttl",
        "nxos-feature-set-installed",
        "nxos-feature-set-enabled",
        "nxos-static-enabled",
    ):
        if name in data and data[name] is not True:
            raise ConfigError("Invalid MPLS boolean")
    if "maximum-ttl" in data and (
        type(data["maximum-ttl"]) is not int or not 1 <= data["maximum-ttl"] <= 255
    ):
        raise ConfigError("Invalid MPLS TTL")
    if data.get("router-id-force") and not data.get("router-id"):
        raise ConfigError("Router-ID force requires an explicit router ID")
    interfaces = data.get("interface", [])
    if not isinstance(interfaces, list):
        raise ConfigError("Invalid MPLS interface list")
    names = set()
    for row in interfaces:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("name"), str)
            or row["name"] in names
        ):
            raise ConfigError("Invalid or duplicate MPLS interface")
        names.add(row["name"])
        if profile == "vyos":
            pattern = r"(?:eth[0-9]+|bond[0-9]+|br[0-9]+|lo)(?:[.][0-9]+)?"
        else:
            pattern = r"(?i)(?:Ethernet|FastEthernet|GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|TenGigE|FortyGigE|HundredGigE|FourHundredGigE|Port-Channel|Bundle-Ether|Vlan|Loopback)[0-9]+(?:/[0-9]+){0,3}(?:[.][0-9]+)?"
        if len(row) < 2 or not re.fullmatch(pattern, row["name"]):
            raise ConfigError("Unsupported MPLS interface")
        if profile == "iosxr" and row.get("ldp-enabled") is not True:
            raise ConfigError("Missing LDP interface context")
        iface_fields = {"name", "mpls-forwarding", "ldp-enabled", "transport-address"}
        if set(row) - iface_fields:
            raise ConfigError("Unsupported MPLS interface setting")
        permitted = {
            "ios": {"name", "mpls-forwarding"},
            "iosxe": {"name", "mpls-forwarding"},
            "eos": {"name"},
            "iosxr": {"name", "ldp-enabled", "transport-address"},
            "nxos": {"name"},
            "vyos": {"name", "mpls-forwarding", "ldp-enabled"},
        }[profile]
        if set(row) - permitted:
            raise ConfigError("MPLS interface setting is unsupported on this profile")
        for flag in ("mpls-forwarding", "ldp-enabled"):
            if flag in row and row[flag] is not True:
                raise ConfigError("Invalid MPLS interface flag")
        if "transport-address" in row:
            ip(row["transport-address"], family=4)
    neighbors = data.get("targeted-neighbor", [])
    if not isinstance(neighbors, list):
        raise ConfigError("Invalid targeted neighbor list")
    addresses = set()
    for row in neighbors:
        if not isinstance(row, dict):
            raise ConfigError("Invalid targeted neighbor")
        address = ip(row.get("address"), family=4)
        if address in addresses:
            raise ConfigError("Duplicate targeted neighbor")
        addresses.add(address)
        if set(row) != {"address"}:
            raise ConfigError("Unsupported targeted neighbor setting")
    if profile == "vyos":
        if "targeted-ipv4-enabled" in data and data["targeted-ipv4-enabled"] is not True:
            raise ConfigError("Invalid targeted discovery flag")
        for key in ("targeted-hello-interval", "targeted-hello-holdtime"):
            if key in data and (type(data[key]) is not int or not 1 <= data[key] <= 65535):
                raise ConfigError("Invalid targeted hello timer")
    if "ldp-vrf" in data:
        if profile != "iosxr" or not isinstance(data["ldp-vrf"], list):
            raise ConfigError("LDP VRF settings require IOS XR")
        vrf_names = set()
        for row in data["ldp-vrf"]:
            if (
                not isinstance(row, dict)
                or set(row) != {"name", "router-id"}
                or not isinstance(row.get("name"), str)
                or not re.fullmatch(r"[A-Za-z0-9_.-]{1,32}", row["name"])
                or row["name"] in vrf_names
            ):
                raise ConfigError("Invalid LDP VRF setting")
            vrf_names.add(row["name"])
            if "router-id" in row:
                ip(row["router-id"], family=4)


def interface_lines(profile: str, name: str, data: dict) -> list[str]:
    validate(data)
    if data["profile"] != profile:
        raise ConfigError("MPLS data requires its source profile")
    row = next((item for item in data.get("interface", []) if item["name"] == name), None)
    if profile == "iosxe_sdwan" and row:
        return ["mpls bgp forwarding"]
    if row is None or not row.get("mpls-forwarding"):
        return []
    if profile in {"ios", "iosxe"}:
        return ["mpls ip"]
    raise ConfigError("No interface-level MPLS renderer for this profile")


def render(profile: str, data: dict) -> str:
    validate(data)
    if data["profile"] != profile:
        raise ConfigError("MPLS data requires its source profile")
    lines: list[str] = []
    if profile == "iosxe_sdwan":
        for family in SERVICE_FAMILIES:
            if data.get(family + "-per-vrf"):
                lines.append(f"mpls label mode all-vrfs protocol bgp-{family} per-vrf")
        if pool := data.get("label-range"):
            lines.append(
                f"mpls label range {pool['dynamic-start']} {pool['dynamic-end']} static {pool['static-start']} {pool['static-end']}"
            )
        return "".join(command + "\n" for command in lines)
    if profile in {"ios", "iosxe"} and data.get("cef-enabled"):
        lines.append("ip cef")
    if profile in {"ios", "iosxe", "eos"} and data.get("forwarding"):
        lines.append("mpls ip")
    if profile in {"ios", "iosxe"}:
        if data.get("label-protocol"):
            lines.append("mpls label protocol ldp")
        if router_id := data.get("router-id"):
            lines.append(
                f"mpls ldp router-id {router_id}"
                + (" force" if data.get("router-id-force") else "")
            )
    if profile == "eos":
        if data.get("ldp-enabled"):
            lines.append("mpls ldp")
        if "ldp-admin-enabled" in data:
            lines.append(" no shutdown" if data["ldp-admin-enabled"] else " shutdown")
        if data.get("targeted-neighbor"):
            for neighbor in data.get("targeted-neighbor", []):
                lines.append(f" neighbor {neighbor['address']} targeted")
        lines.extend(eos_carrier.lines(data))
    if profile == "nxos":
        for key, command in (
            ("nxos-feature-set-installed", "install feature-set mpls"),
            ("nxos-feature-set-enabled", "feature-set mpls"),
            ("nxos-static-enabled", "feature mpls static"),
            ("ldp-enabled", "feature mpls ldp"),
        ):
            if data.get(key):
                lines.append(command)
        if data.get("router-id"):
            lines.extend(("mpls ldp configuration", f"  router-id {data['router-id']} force"))
    if profile == "iosxr":
        if (
            data.get("ldp-enabled")
            or data.get("router-id")
            or data.get("interface")
            or data.get("targeted-hello-accept")
            or data.get("ldp-vrf")
        ):
            lines.append("mpls ldp")
            if router_id := data.get("router-id"):
                lines.append(f" router-id {router_id}")
            if data.get("targeted-hello-accept"):
                lines.append(" discovery targeted-hello accept")
            for row in data.get("interface", []):
                if row.get("ldp-enabled"):
                    lines.append(f" interface {row['name']}")
                    if row.get("transport-address"):
                        lines.extend(
                            (
                                "  address-family ipv4",
                                f"   discovery transport-address {row['transport-address']}",
                                "  !",
                            )
                        )
            for row in data.get("ldp-vrf", []):
                lines.append(f" vrf {row['name']}")
                if row.get("router-id"):
                    lines.append(f"  router-id {row['router-id']}")
                lines.append(" !")
            lines.append("!")
    if profile == "vyos":
        for row in data.get("interface", []):
            if row.get("mpls-forwarding"):
                lines.append(f"set protocols mpls interface '{row['name']}'")
            if row.get("ldp-enabled"):
                lines.append(f"set protocols mpls ldp interface '{row['name']}'")
        if "maximum-ttl" in data:
            lines.append(f"set protocols mpls parameters maximum-ttl '{data['maximum-ttl']}'")
        if data.get("no-propagate-ttl"):
            lines.append("set protocols mpls parameters no-propagate-ttl")
        if data.get("router-id"):
            lines.append(f"set protocols mpls ldp router-id '{data['router-id']}'")
        if data.get("transport-address"):
            lines.append(
                f"set protocols mpls ldp discovery transport-ipv4-address '{data['transport-address']}'"
            )
        if data.get("targeted-ipv4-enabled"):
            lines.append("set protocols mpls ldp targeted-neighbor ipv4 enable")
        if "targeted-hello-interval" in data:
            lines.append(
                f"set protocols mpls ldp targeted-neighbor ipv4 hello-interval '{data['targeted-hello-interval']}'"
            )
        if "targeted-hello-holdtime" in data:
            lines.append(
                f"set protocols mpls ldp targeted-neighbor ipv4 hello-holdtime '{data['targeted-hello-holdtime']}'"
            )
        for row in data.get("targeted-neighbor", []):
            lines.append(
                f"set protocols mpls ldp targeted-neighbor ipv4 address '{row['address']}'"
            )
    return "".join(line + "\n" for line in lines)
