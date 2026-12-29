"""Bounded IOS XR DHCP snooping profiles attached to L2VPN bridge domains."""

from __future__ import annotations

import re

from .model import ConfigError
from .native import Statement
from .xr_interfaces import normalize_name

PROFILES = {"iosxr"}
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_PORT = re.compile(
    r"(?:GigabitEthernet|TenGigE|HundredGigE)(?:0|[1-9][0-9]*)(?:/(?:0|[1-9][0-9]*)){3}"
)


def _fail(message="Invalid IOS XR DHCP snooping configuration"):
    raise ConfigError(message)


def _name(value):
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        _fail("Invalid IOS XR DHCP snooping profile or L2VPN name")
    return value


def _port(value):
    if not isinstance(value, str) or not _PORT.fullmatch(value):
        _fail("Only physical Ethernet L2VPN bridge ports are supported")
    return value


def validate(data):
    if not isinstance(data, dict) or set(data) != {"profile", "snoop-profile", "bridge-group"}:
        _fail()
    if data["profile"] != "iosxr":
        _fail("Expected IOS XR DHCP snooping data")
    profiles = data["snoop-profile"]
    if not isinstance(profiles, list) or not profiles:
        _fail("DHCP snooping requires explicit profile definitions")
    profile_trust = {}
    for row in profiles:
        if not isinstance(row, dict) or set(row) - {"name", "trusted"} or "name" not in row:
            _fail("Unsupported DHCP snooping profile attributes")
        name = _name(row["name"])
        if name in profile_trust:
            _fail("Duplicate IOS XR DHCP snooping profile")
        if "trusted" in row and row["trusted"] is not True:
            _fail("Only explicitly trusted profiles may carry trusted=true")
        profile_trust[name] = row.get("trusted", False)
    groups = data["bridge-group"]
    if not isinstance(groups, list) or not groups:
        _fail("DHCP snooping requires an L2VPN bridge domain")
    seen_groups, referenced, seen_ports = set(), set(), set()
    for group in groups:
        if not isinstance(group, dict) or set(group) != {"name", "bridge-domain"}:
            _fail()
        gname = _name(group["name"])
        if gname in seen_groups:
            _fail("Duplicate IOS XR bridge group")
        seen_groups.add(gname)
        domains = group["bridge-domain"]
        if not isinstance(domains, list) or not domains:
            _fail("Empty IOS XR bridge group")
        seen_domains = set()
        for domain in domains:
            if not isinstance(domain, dict) or set(domain) != {
                "name",
                "snoop-profile",
                "attachment-circuit",
            }:
                _fail("Bridge domains need an explicit untrusted snooping profile")
            dname = _name(domain["name"])
            if dname in seen_domains:
                _fail("Duplicate IOS XR bridge domain")
            seen_domains.add(dname)
            default = _name(domain["snoop-profile"])
            if default not in profile_trust:
                _fail("Bridge-domain snooping profile is undefined")
            if profile_trust[default]:
                _fail("A trusted profile cannot be the bridge-domain default")
            referenced.add(default)
            ports = domain["attachment-circuit"]
            if not isinstance(ports, list) or not ports:
                _fail("DHCP snooping bridge domain has no Ethernet ports")
            trusted_ports = 0
            for port in ports:
                if not isinstance(port, dict) or set(port) != {"interface", "snoop-profile"}:
                    _fail("Bridge ports require an explicit snooping profile")
                interface = _port(port["interface"])
                if interface in seen_ports:
                    _fail("Duplicate IOS XR bridge port")
                seen_ports.add(interface)
                profile = _name(port["snoop-profile"])
                if profile not in profile_trust:
                    _fail("Bridge-port snooping profile is undefined")
                if profile_trust[profile]:
                    trusted_ports += 1
                referenced.add(profile)
            if trusted_ports == 0:
                _fail("Each snooped bridge domain needs a trusted server-facing port")
    if set(profile_trust) != referenced:
        _fail("Every defined snooping profile must be referenced")


def validate_device(data, device):
    # Profiles share the DHCPv4 namespace even though their bodies differ.
    names = {p["name"] for p in data["snoop-profile"]}
    servers = device.get("cisco-dhcp", {}).get("server-profile", [])
    relays = device.get("dhcp-relay", {}).get("relay", [])
    if any(p["name"] in names for p in servers) or any(
        p.get("relay-profile") in names for p in relays
    ):
        _fail("Ambiguous XR DHCPv4 profile ownership")
    interfaces = {
        row["name"]: row["config"] for row in device.get("interfaces", {}).get("interface", [])
    }
    for group in data["bridge-group"]:
        for domain in group["bridge-domain"]:
            for port in domain["attachment-circuit"]:
                cfg = interfaces.get(port["interface"])
                if cfg is not None and not cfg.get("xr-l2transport"):
                    _fail("Routed interface conflicts with DHCP snooping bridge port")


class Projection:
    """Parse the small trust-profile and L2VPN attachment subset documented by Cisco."""

    def __init__(self, profile):
        if profile not in PROFILES:
            _fail("Unsupported IOS XR DHCP snooping profile")
        self.config = {"profile": profile, "snoop-profile": [], "bridge-group": []}
        self.profile_rows = {}
        self.groups = {}
        self.domains = {}
        self.ports = {}
        self.explicit = set()
        self.branches = None

    def prepare(self, statements):
        """Claim only the L2VPN parents leading to actual DHCP snoop bindings.

        Group and bridge-domain headers are also shared with EVPN, IGMP,
        Ethernet services and storm control. Track indices rather than names
        so a reopened section keeps its independent owner.
        """
        self.branches = set()
        ancestors = []
        for stmt in statements:
            depth = len(stmt.parents)
            del ancestors[depth:]
            if (
                depth in {3, 4}
                and stmt.parents[0] == "l2vpn"
                and stmt.parents[1].startswith("bridge group ")
                and stmt.parents[2].startswith("bridge-domain ")
                and stmt.command.startswith("dhcp ipv4 snoop profile ")
            ):
                self.branches.update(ancestors)
                self.branches.add(stmt.index)
            ancestors.append(stmt.index)

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement):
            return False
        parents, line = statement.parents, statement.command
        if (
            self.branches is not None
            and (parents or (line,))[0] == "l2vpn"
            and statement.index not in self.branches
        ):
            return False
        if not parents and line == "dhcp ipv4":
            return True
        if parents == ("dhcp ipv4",):
            match = re.fullmatch(r"profile (\S+) snoop", line)
            if match:
                name = _name(match[1])
                if name in self.profile_rows:
                    _fail("Duplicate IOS XR DHCP snooping profile")
                row = {"name": name}
                self.profile_rows[name] = row
                self.config["snoop-profile"].append(row)
                return True
            return False
        if len(parents) == 2 and parents[0] == "dhcp ipv4" and parents[1].startswith("profile "):
            match = re.fullmatch(r"profile (\S+) snoop", parents[1])
            if not match:
                return False
            if match[1] not in self.profile_rows:
                _fail("Malformed IOS XR DHCP snooping profile context")
            if line == "trusted":
                row = self.profile_rows[match[1]]
                if "trusted" in row:
                    _fail("Duplicate trusted profile setting")
                row["trusted"] = True
                return True
            return False
        if not parents and line == "l2vpn":
            return True
        if parents == ("l2vpn",) and (match := re.fullmatch(r"bridge group (\S+)", line)):
            name = _name(match[1])
            if name in self.groups:
                _fail("Duplicate IOS XR bridge group")
            row = {"name": name, "bridge-domain": []}
            self.groups[name] = row
            self.config["bridge-group"].append(row)
            return True
        if len(parents) == 2 and parents[0] == "l2vpn" and parents[1].startswith("bridge group "):
            group_name = parents[1].removeprefix("bridge group ")
            group = self.groups.get(group_name)
            if group is None:
                _fail("Malformed IOS XR bridge-group context")
            if match := re.fullmatch(r"bridge-domain (\S+)", line):
                domain_name = _name(match[1])
                key = (group_name, domain_name)
                if key in self.domains:
                    _fail("Duplicate IOS XR bridge domain")
                row = {"name": domain_name, "attachment-circuit": []}
                self.domains[key] = row
                group["bridge-domain"].append(row)
                return True
            return False
        if (
            len(parents) == 3
            and parents[0] == "l2vpn"
            and parents[1].startswith("bridge group ")
            and parents[2].startswith("bridge-domain ")
        ):
            group_name = parents[1].removeprefix("bridge group ")
            domain_name = parents[2].removeprefix("bridge-domain ")
            key = (group_name, domain_name)
            domain = self.domains.get(key)
            if domain is None:
                _fail("Malformed IOS XR bridge-domain context")
            if match := re.fullmatch(r"dhcp ipv4 snoop profile (\S+)", line):
                if "snoop-profile" in domain:
                    _fail("Duplicate bridge-domain snooping profile")
                domain["snoop-profile"] = _name(match[1])
                return True
            if match := re.fullmatch(r"interface (.+)", line):
                interface = _port(normalize_name(match[1]))
                port = {"interface": interface}
                self.ports[(*key, interface)] = port
                domain["attachment-circuit"].append(port)
                return True
            return False
        if (
            len(parents) == 4
            and parents[0] == "l2vpn"
            and parents[1].startswith("bridge group ")
            and parents[2].startswith("bridge-domain ")
            and parents[3].startswith("interface ")
        ):
            interface = _port(normalize_name(parents[3].removeprefix("interface ")))
            key = (
                parents[1].removeprefix("bridge group "),
                parents[2].removeprefix("bridge-domain "),
                interface,
            )
            port = self.ports.get(key)
            if port is None:
                _fail("Malformed IOS XR bridge-port context")
            if match := re.fullmatch(r"dhcp ipv4 snoop profile (\S+)", line):
                if key in self.explicit:
                    _fail("Duplicate bridge-port snooping profile")
                port["snoop-profile"] = _name(match[1])
                self.explicit.add(key)
                return True
            return False
        return False

    def data(self):
        if not self.config["snoop-profile"] and not self.config["bridge-group"]:
            return None
        validate(self.config)
        return self.config


def render(profile, data):
    if profile != "iosxr":
        _fail("Unsupported IOS XR DHCP snooping profile")
    validate(data)
    lines = ["dhcp ipv4"]
    for row in data["snoop-profile"]:
        lines.append(f" profile {row['name']} snoop")
        if row.get("trusted"):
            lines.append("  trusted")
    lines.append("l2vpn")
    for group in data["bridge-group"]:
        lines.append(f" bridge group {group['name']}")
        for domain in group["bridge-domain"]:
            lines.append(f"  bridge-domain {domain['name']}")
            lines.append(f"   dhcp ipv4 snoop profile {domain['snoop-profile']}")
            for port in domain["attachment-circuit"]:
                lines.append(f"   interface {port['interface']}")
                lines.append(f"    dhcp ipv4 snoop profile {port['snoop-profile']}")
    return "\n".join(lines) + "\n"
