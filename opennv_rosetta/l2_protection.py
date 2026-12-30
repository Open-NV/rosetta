"""Conservative DHCP snooping, DAI, and IPv4 source-guard subset."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .model import ConfigError

PROFILES = {"ios", "iosxe", "nxos", "eos"}
_IFACE = re.compile(r"interface (\S+)")


def _fail(message="Unsupported Layer 2 protection configuration"):
    raise ConfigError(message)


def parse_vlans(value: str) -> tuple[int, ...]:
    """Expand comma-separated VLAN IDs/ranges, rejecting overlap and bad bounds."""
    if not isinstance(value, str) or not value or value.strip() != value:
        _fail("Invalid VLAN range")
    result = []
    for part in value.split(","):
        match = re.fullmatch(r"([0-9]{1,4})(?:-([0-9]{1,4}))?", part)
        if not match:
            _fail("Invalid VLAN range")
        first = int(match[1])
        last = int(match[2] or first)
        if not 1 <= first <= last <= 4094:
            _fail("Invalid VLAN range")
        if len(result) + last - first + 1 > 4094:
            _fail("Too many VLANs")
        result.extend(range(first, last + 1))
    if len(set(result)) != len(result):
        _fail("Overlapping VLAN ranges")
    return tuple(sorted(result))


def format_vlans(values) -> str:
    values = tuple(values)
    if not values:
        return ""
    runs = []
    first = previous = values[0]
    for value in values[1:]:
        if value == previous + 1:
            previous = value
            continue
        runs.append(str(first) if first == previous else f"{first}-{previous}")
        first = previous = value
    runs.append(str(first) if first == previous else f"{first}-{previous}")
    return ",".join(runs)


@dataclass(frozen=True)
class InterfaceProtection:
    name: str
    dhcp_trust: bool = False
    dhcp_rate: int | None = None
    dai_trust: bool = False
    dai_rate: int | None = None
    dai_burst: int | None = None
    ip_source_guard: bool = False


@dataclass(frozen=True)
class Protection:
    profile: str
    dhcp_snooping: bool = False
    dhcp_option82: bool = False
    dhcp_vlans: tuple[int, ...] = ()
    dai_vlans: tuple[int, ...] = ()
    interfaces: tuple[InterfaceProtection, ...] = ()


def _integer(value, low, high, field_name):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        _fail(f"Invalid {field_name}")
    return value


def validate(config: Protection, *, interface_rows=(), nxos_features=()):
    if (
        not isinstance(config, Protection)
        or not isinstance(config.profile, str)
        or config.profile not in PROFILES
    ):
        _fail("Unsupported Layer 2 protection profile")
    if not isinstance(config.dhcp_snooping, bool) or not isinstance(config.dhcp_option82, bool):
        _fail("Invalid DHCP snooping flags")
    if not (
        config.dhcp_snooping
        or config.dhcp_option82
        or config.dhcp_vlans
        or config.dai_vlans
        or config.interfaces
    ):
        _fail("Empty Layer 2 protection candidate")
    if config.dhcp_snooping is False and config.dhcp_option82:
        _fail("Option 82 requires enabled DHCP snooping")
    if config.profile == "nxos" and (config.dhcp_snooping or config.dhcp_vlans or config.dai_vlans):
        if "dhcp" not in nxos_features:
            _fail("NX-OS DHCP security requires the explicit dhcp feature")
    if config.dhcp_option82 and config.profile not in {"eos", "nxos"}:
        _fail("Option 82 is not modeled on this profile")
    for name, vlans in (("DHCP", config.dhcp_vlans), ("DAI", config.dai_vlans)):
        if not isinstance(vlans, tuple) or any(
            isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 4094 for v in vlans
        ):
            _fail(f"Invalid {name} VLAN list")
        if tuple(sorted(set(vlans))) != vlans:
            _fail(f"Noncanonical {name} VLAN list")
    if config.dhcp_vlans and not config.dhcp_snooping:
        _fail("DHCP snooping VLANs require global snooping")
    if config.profile == "eos" and config.dhcp_vlans and not config.dhcp_option82:
        _fail("EOS VLAN snooping requires Option 82 in this modeled path")
    if not set(config.dai_vlans).issubset(config.dhcp_vlans):
        _fail("DAI VLANs require DHCP snooping bindings in this subset")
    if not isinstance(config.interfaces, tuple):
        _fail("Invalid protection interface collection")
    if not isinstance(nxos_features, (list, tuple, set)):
        _fail("Invalid NX-OS feature list")
    interface_map = {}
    for row in interface_rows:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("name"), str)
            or not isinstance(row.get("config"), dict)
        ):
            _fail("Invalid interface model")
        interface_map[row["name"]] = row["config"]
    seen = set()
    for row in config.interfaces:
        if not isinstance(row, InterfaceProtection):
            _fail("Invalid protection interface row")
        if not isinstance(row.name, str) or not row.name or row.name in seen:
            _fail("Duplicate or invalid protection interface")
        seen.add(row.name)
        for flag in (row.dhcp_trust, row.dai_trust, row.ip_source_guard):
            if not isinstance(flag, bool):
                _fail("Invalid interface protection flag")
        iface = interface_map.get(row.name, {})
        valid_interface_name = re.fullmatch(
            r"(?i)(?:[a-z]*Ethernet|Gi|Fa|Eth|Et|Te|Hu)[0-9]+(?:/[0-9]+){0,3}", row.name
        )
        if config.profile == "nxos":
            port_channel = re.fullmatch(r"port-channel([1-9][0-9]{0,3})", row.name)
            if port_channel and int(port_channel[1]) <= 4096:
                if row != InterfaceProtection(row.name, dhcp_trust=True):
                    _fail("Only DHCP snooping trust is modeled on NX-OS port-channels")
                valid_interface_name = port_channel
        if (
            not valid_interface_name
            or iface.get("routed") is not False
            or {"address", "vrf", "channel-group"}.intersection(iface)
        ):
            _fail("Port protection requires an explicit eligible Layer 2 switchport")
        if not config.dhcp_vlans:
            _fail("Port protection requires enabled snooping VLANs")
        if not any(
            (
                row.dhcp_trust,
                row.dai_trust,
                row.ip_source_guard,
                row.dhcp_rate is not None,
                row.dai_rate is not None,
            )
        ):
            _fail("Empty port protection settings")
        if row.dhcp_trust and config.profile == "eos":
            _fail("EOS snooping trust is outside this subset")
        if row.dhcp_rate is not None:
            _integer(row.dhcp_rate, 1, 2048, "DHCP snooping rate")
            if config.profile not in {"ios", "iosxe"}:
                _fail("DHCP snooping rates require IOS or autonomous XE")
        if (row.dai_trust or row.dai_rate is not None) and not config.dai_vlans:
            _fail("DAI port settings require inspection VLANs")
        if row.dai_rate is not None:
            _integer(row.dai_rate, 1, 2048, "DAI rate")
            if config.profile == "nxos":
                _fail("NX-OS inspection rates are outside this subset")
        if row.dai_burst is not None:
            _integer(row.dai_burst, 1, 15, "DAI burst interval")
            if row.dai_rate is None:
                _fail("DAI burst interval requires a rate")
        if row.ip_source_guard and (
            row.dhcp_trust
            or row.dai_trust
            or iface.get("mode") != "access"
            or iface.get("access-vlan") not in config.dhcp_vlans
        ):
            _fail("IP source guard requires an untrusted access port in the snooped scope")
    return config


@dataclass
class Projection:
    profile: str
    dhcp_snooping: bool = False
    dhcp_option82: bool = False
    dhcp_vlans: set[int] = field(default_factory=set)
    dai_vlans: set[int] = field(default_factory=set)
    interfaces: dict[str, dict] = field(default_factory=dict)
    globals_seen: set[str] = field(default_factory=set)

    def _set_global(self, name):
        if name in self.globals_seen:
            _fail("Duplicate global protection setting")
        self.globals_seen.add(name)

    def cli(self, statement):
        if self.profile not in PROFILES:
            return False
        line = statement.command
        if not statement.parents:
            if line == "ip dhcp snooping":
                self._set_global("dhcp-snooping")
                self.dhcp_snooping = True
                return True
            if line == "ip dhcp snooping information option":
                if self.profile not in {"eos", "nxos"}:
                    return False
                self._set_global("dhcp-option82")
                self.dhcp_option82 = True
                return True
            match = re.fullmatch(r"ip dhcp snooping vlan (.+)", line)
            if match:
                values = parse_vlans(match[1])
                if self.dhcp_vlans.intersection(values):
                    _fail("Duplicate DHCP snooping VLAN")
                self.dhcp_vlans.update(values)
                return True
            match = re.fullmatch(r"ip arp inspection vlan (.+)", line)
            if match:
                values = parse_vlans(match[1])
                if self.dai_vlans.intersection(values):
                    _fail("Duplicate DAI VLAN")
                self.dai_vlans.update(values)
                return True
            return False
        if len(statement.parents) != 1:
            return False
        parent = statement.parents[0]
        if self.profile == "nxos" and (
            match := re.fullmatch(r"(?i:interface port-channel) ?([1-9][0-9]{0,3})", parent)
        ):
            name = "port-channel" + match[1]
        elif match := _IFACE.fullmatch(parent):
            name = match[1]
        else:
            return False
        setters = {
            "ip dhcp snooping trust": ("dhcp_trust", True),
            "ip arp inspection trust": ("dai_trust", True),
            "ip verify source": ("ip_source_guard", True),
            "ip verify source dhcp-snooping-vlan": ("ip_source_guard", True),
        }
        if line in setters:
            if line.endswith("dhcp-snooping-vlan") and self.profile != "nxos":
                return False
            if line == "ip verify source" and self.profile == "nxos":
                return False
            key, value = setters[line]
            row = self.interfaces.setdefault(name, {})
            if key in row:
                _fail("Duplicate interface protection setting")
            row[key] = value
            return True
        if self.profile != "eos" and (
            match := re.fullmatch(r"ip dhcp snooping limit rate ([0-9]{1,4})", line)
        ):
            row = self.interfaces.setdefault(name, {})
            if "dhcp_rate" in row:
                _fail("Duplicate DHCP snooping rate")
            row["dhcp_rate"] = int(match[1])
            return True
        if match := re.fullmatch(
            r"ip arp inspection limit rate ([0-9]{1,4})(?: burst interval ([0-9]{1,2}))?", line
        ):
            row = self.interfaces.setdefault(name, {})
            if "dai_rate" in row or "dai_burst" in row:
                _fail("Duplicate DAI rate")
            row["dai_rate"] = int(match[1])
            if match[2] is not None:
                row["dai_burst"] = int(match[2])
            return True
        return False

    def data(self):
        if not (self.globals_seen or self.dhcp_vlans or self.dai_vlans or self.interfaces):
            return {}
        return {
            "profile": self.profile,
            "config": {
                **({"dhcp-snooping": True} if self.dhcp_snooping else {}),
                **({"dhcp-option82": True} if self.dhcp_option82 else {}),
            },
            **({"dhcp-vlan": sorted(self.dhcp_vlans)} if self.dhcp_vlans else {}),
            **({"dai-vlan": sorted(self.dai_vlans)} if self.dai_vlans else {}),
            **(
                {
                    "interface": [
                        {
                            "name": name,
                            "config": {
                                key.replace("_", "-"): value for key, value in values.items()
                            },
                        }
                        for name, values in self.interfaces.items()
                    ]
                }
                if self.interfaces
                else {}
            ),
        }


def from_candidate(data):
    if data is None:
        return None
    if not isinstance(data, dict) or set(data) - {
        "profile",
        "config",
        "dhcp-vlan",
        "dai-vlan",
        "interface",
    }:
        _fail("Invalid Layer 2 protection candidate")
    cfg = data.get("config", {})
    if not isinstance(cfg, dict) or set(cfg) - {"dhcp-snooping", "dhcp-option82"}:
        _fail("Invalid Layer 2 protection config")
    if any(value is not True for value in cfg.values()):
        _fail("Only explicitly enabled DHCP protection settings are modeled")
    rows = data.get("interface", [])
    if not isinstance(rows, (list, tuple)):
        _fail("Invalid protection interfaces")
    interfaces = []
    for row in rows:
        if (
            not isinstance(row, dict)
            or set(row) != {"name", "config"}
            or not isinstance(row["config"], dict)
            or set(row["config"])
            - {"dhcp-trust", "dhcp-rate", "dai-trust", "dai-rate", "dai-burst", "ip-source-guard"}
        ):
            _fail("Invalid protection interface candidate")
        config = {key.replace("-", "_"): value for key, value in row["config"].items()}
        if not isinstance(row["name"], str):
            _fail("Invalid protection interface name")
        if any(
            key in {"dhcp_trust", "dai_trust", "ip_source_guard"} and value is not True
            for key, value in config.items()
        ):
            _fail("Only enabled interface protection settings are modeled")
        interfaces.append(InterfaceProtection(row["name"], **config))
    profile = data.get("profile")
    if not isinstance(profile, str):
        _fail("Invalid Layer 2 protection profile")
    dhcp_vlans = data.get("dhcp-vlan", [])
    dai_vlans = data.get("dai-vlan", [])
    if not isinstance(dhcp_vlans, (list, tuple)) or not isinstance(dai_vlans, (list, tuple)):
        _fail("Invalid protection VLAN list")
    return Protection(
        profile,
        cfg.get("dhcp-snooping", False),
        cfg.get("dhcp-option82", False),
        tuple(dhcp_vlans),
        tuple(dai_vlans),
        tuple(interfaces),
    )


def render(config, *, nxos_features=(), interface_rows=()):
    protection = from_candidate(config)
    if protection is None:
        return [], {}
    validate(protection, nxos_features=nxos_features, interface_rows=interface_rows)
    profile = protection.profile
    lines = []
    if protection.dhcp_snooping:
        lines.append("ip dhcp snooping")
    if protection.dhcp_option82:
        lines.append("ip dhcp snooping information option")
    if protection.dhcp_vlans:
        lines.append("ip dhcp snooping vlan " + format_vlans(protection.dhcp_vlans))
    if protection.dai_vlans:
        lines.append("ip arp inspection vlan " + format_vlans(protection.dai_vlans))
    ports = {}
    for row in protection.interfaces:
        commands = ports[row.name] = []
        if row.dhcp_trust:
            commands.append(" ip dhcp snooping trust")
        if row.dhcp_rate is not None:
            commands.append(f" ip dhcp snooping limit rate {row.dhcp_rate}")
        if row.dai_trust:
            commands.append(" ip arp inspection trust")
        if row.dai_rate is not None:
            line = f" ip arp inspection limit rate {row.dai_rate}"
            if row.dai_burst is not None:
                line += f" burst interval {row.dai_burst}"
            commands.append(line)
        if row.ip_source_guard:
            commands.append(
                " ip verify source dhcp-snooping-vlan" if profile == "nxos" else " ip verify source"
            )
    return lines, ports


def scope_issues(device):
    """Check the VLAN path in the supplied model without inferring live bindings."""
    from .switching import expand

    policy = device.get("l2-protection", {})
    protected = policy.get("interface", [])
    if not protected:
        return set()
    ports = {row["name"]: row["config"] for row in device["interfaces"]["interface"]}
    issues = set()
    upstream = set()
    clients = set()
    # EOS Option 82 has no modeled DHCP trust command. DAI trust is distinct
    # and must not be taken as proof of a DHCP server path.
    if policy["profile"] == "eos":
        for port in ports.values():
            if port.get("mode") == "trunk" and "trunk-allowed" in port:
                upstream.update(expand(port["trunk-allowed"]))
    for row in protected:
        port = ports[row["name"]]
        guard = row["config"]
        if policy["profile"] == "nxos" and row["name"].startswith("port-channel"):
            issues.add("l2-protection-bundle-members-and-server-path-review-required")
        if guard.get("dhcp-trust") or guard.get("dai-trust"):
            scope = set()
            if port.get("mode") == "trunk" and "trunk-allowed" in port:
                scope.update(expand(port["trunk-allowed"]))
            elif port.get("mode") == "access" and "access-vlan" in port:
                scope.add(port["access-vlan"])
            for trust, vlans in (("dhcp-trust", "dhcp-vlan"), ("dai-trust", "dai-vlan")):
                if guard.get(trust) and scope.isdisjoint(policy.get(vlans, [])):
                    issues.add("l2-protection-trusted-port-and-server-path-review-required")
            if guard.get("dhcp-trust"):
                upstream.update(scope)
        if guard.get("ip-source-guard"):
            clients.add(port["access-vlan"])
    if not clients <= upstream:
        issues.add("l2-protection-endpoint-binding-review-required")
    return issues
