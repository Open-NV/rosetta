"""Conservative DHCP snooping, DAI, and IPv4 source-guard subset."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import source_binding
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
    guard_mac: str | None = None


@dataclass(frozen=True)
class Protection:
    profile: str
    dhcp_snooping: bool = False
    dhcp_option82: bool = False
    dhcp_vlans: tuple[int, ...] = ()
    dai_vlans: tuple[int, ...] = ()
    interfaces: tuple[InterfaceProtection, ...] = ()
    source_bindings: tuple[dict, ...] = ()
    dhcp_bridging: bool = False
    excluded: tuple[int, ...] = ()


def _integer(value, low, high, field_name):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        _fail(f"Invalid {field_name}")
    return value


def _port_vlans(port):
    from .switching import expand

    if port.get("mode") == "access" and "access-vlan" in port:
        return {port["access-vlan"]}
    if port.get("mode") == "trunk" and "trunk-allowed" in port:
        return expand(port["trunk-allowed"])
    return set()


def _bound_ports(config, ports):
    """Check attachment and VLAN membership without assuming runtime learning."""
    if not isinstance(config.source_bindings, tuple):
        _fail("Invalid static binding collection")
    if not config.source_bindings:
        return set()
    source_binding.validate(config.profile, list(config.source_bindings))
    if any(not isinstance(row.name, str) for row in config.interfaces):
        _fail("Invalid protection interface name")
    trusted = {row.name for row in config.interfaces if row.dhcp_trust or row.dai_trust}
    scope = {}
    for binding in config.source_bindings:
        name = binding["interface"]
        cfg = ports.get(name, {})
        if (
            cfg.get("routed") is not False
            or name in trusted
            or cfg.keys() & {"address", "vrf", "channel-group"}
        ):
            _fail("Static binding needs an explicit untrusted Layer 2 port")
        if name not in scope:
            scope[name] = _port_vlans(cfg)
        if binding["vlan"] not in scope[name]:
            _fail("Static binding is outside the port VLAN scope")
    return {row["vlan"] for row in config.source_bindings}


def validate(config: Protection, *, interface_rows=(), nxos_features=(), inspection=None):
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
        or config.source_bindings
    ):
        _fail("Empty Layer 2 protection candidate")
    if config.dhcp_snooping is False and config.dhcp_option82:
        _fail("Option 82 requires enabled DHCP snooping")
    if not isinstance(config.dhcp_bridging, bool):
        _fail("Invalid DHCP bridging mode")
    if config.dhcp_bridging and not (
        config.profile == "eos" and config.dhcp_option82 and config.dhcp_vlans
    ):
        _fail("Bridging requires EOS snooping, Option 82 and a VLAN scope")
    if not isinstance(nxos_features, (list, tuple, set)):
        _fail("Invalid NX-OS feature list")
    if config.profile == "nxos":
        if "dhcp" not in nxos_features:
            _fail("NX-OS DHCP security requires the explicit dhcp feature")
    if config.dhcp_option82 and config.profile not in {"ios", "eos", "nxos"}:
        _fail("Option 82 is not modeled on this profile")
    for name, vlans in (
        ("DHCP", config.dhcp_vlans),
        ("DAI", config.dai_vlans),
        ("excluded", config.excluded),
    ):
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
    if config.excluded and config.profile not in {"nxos", "eos"}:
        _fail("IP source guard exclusions require the Nexus or EOS profile")
    if not isinstance(config.interfaces, tuple):
        _fail("Invalid protection interface collection")
    interface_map = {}
    for row in interface_rows:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("name"), str)
            or not isinstance(row.get("config"), dict)
        ):
            _fail("Invalid interface model")
        interface_map[row["name"]] = row["config"]
    if any(not isinstance(r, InterfaceProtection) for r in config.interfaces):
        _fail("Invalid protection interface")
    bound = _bound_ports(config, interface_map)
    supported_dai = set(config.dhcp_vlans)
    if config.profile in {"eos", "nxos"}:
        supported_dai.update(bound)
    if inspection is not None:
        from . import arp_inspection

        arp_inspection.validate(inspection)
        if inspection["profile"] != config.profile:
            _fail("ARP ACLs and inspection must share a profile")
        if any(
            not set(row["vlan"]) <= set(config.dai_vlans) for row in inspection.get("filter", [])
        ):
            _fail("ARP filter requires inspection on every selected VLAN")
        permits = {
            acl["name"]: {(item["ipv4"], item["mac"]) for item in acl["permit"]}
            for acl in inspection["arp-acl"]
        }
        static = {
            vlan: permits[row["name"]]
            for row in inspection["filter"]
            if row.get("static")
            for vlan in row["vlan"]
        }
        for binding in config.source_bindings:
            allowed = static.get(binding["vlan"])
            if allowed is not None and (binding["ipv4"], binding["mac"]) not in allowed:
                _fail("Static ARP filter would deny the configured source binding")
        supported_dai.update(static)
    if not set(config.dai_vlans) <= supported_dai:
        _fail("DAI needs snooping, explicit static bindings or a static ARP ACL")
    guarded_trunks = set()
    static_ports = {(b["interface"], b["vlan"]) for b in config.source_bindings}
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
        if (row.dhcp_trust or row.dhcp_rate is not None) and not config.dhcp_vlans:
            _fail("DHCP port settings require enabled snooping VLANs")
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
        if row.guard_mac is not None:
            if not row.ip_source_guard or iface.get("mode") != "access":
                _fail("Source MAC verification needs a guarded access port")
            if config.profile == "ios":
                if not config.dhcp_option82:
                    _fail("IOS source MAC verification requires Option 82")
                if row.guard_mac != "port-security" or not iface.get("port-security", {}).get(
                    "enabled"
                ):
                    _fail("IOS MAC verification needs explicit port security")
            elif config.profile != "iosxe" or row.guard_mac != "mac-check":
                _fail("Invalid source MAC verification for this profile")
        if row.ip_source_guard:
            if (
                config.profile == "eos"
                and iface.get("mode") == "access"
                and iface.get("access-vlan") in config.excluded
            ):
                _fail("Ambiguous EOS exclusion intersects a guarded access VLAN")
            if row.dhcp_trust or row.dai_trust:
                _fail("Source guard conflicts with a trusted port")
            scope = _port_vlans(iface)
            if iface.get("mode") == "trunk":
                guarded_trunks.update(scope)
                scope = scope.difference(config.excluded)
            if not scope:
                _fail("IP source guard needs at least one explicit protected VLAN")
            for vlan in scope:
                if vlan not in config.dhcp_vlans and not (
                    (config.profile == "eos" or (config.profile == "nxos" and config.dhcp_snooping))
                    and (row.name, vlan) in static_ports
                ):
                    _fail("Source guard needs snooping or an eligible static binding")
    if not set(config.excluded) <= guarded_trunks:
        _fail("An excluded VLAN must be carried on a guarded trunk")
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
    source_bindings: list = field(default_factory=list)
    dhcp_bridging: bool = False
    excluded: set[int] = field(default_factory=set)

    def _set_global(self, name):
        if name in self.globals_seen:
            _fail("Duplicate global protection setting")
        self.globals_seen.add(name)

    def cli(self, statement):
        if self.profile not in PROFILES:
            return False
        line = statement.command
        if not statement.parents:
            if line.startswith("ip source binding "):
                self.source_bindings.extend(source_binding.parse_line(self.profile, line))
                return True
            if line == "ip dhcp snooping bridging" and self.profile == "eos":
                self._set_global("dhcp-bridging")
                self.dhcp_bridging = self.dhcp_snooping = True
                return True
            exclusion = {
                "nxos": "ip dhcp snooping ipsg-excluded vlan ",
                "eos": "no ip verify source vlan ",
            }.get(self.profile)
            if exclusion and line.startswith(exclusion):
                values = parse_vlans(line[len(exclusion) :])
                if self.excluded.intersection(values):
                    _fail("Overlapping source guard exclusions")
                self.excluded.update(values)
                return True
            if line == "ip dhcp snooping":
                if self.dhcp_bridging:
                    _fail("Plain snooping after bridging would change modes")
                self._set_global("dhcp-snooping")
                self.dhcp_snooping = True
                return True
            if line == "ip dhcp snooping information option":
                if self.profile not in {"ios", "eos", "nxos"}:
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
        extra = {"ios": "port-security", "iosxe": "mac-check"}.get(self.profile)
        if extra and line == "ip verify source " + extra:
            row = self.interfaces.setdefault(name, {})
            if "ip_source_guard" in row:
                _fail("Duplicate source guard command")
            row.update(ip_source_guard=True, guard_mac=extra)
            return True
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
        if not (
            self.globals_seen
            or self.dhcp_vlans
            or self.dai_vlans
            or self.interfaces
            or self.source_bindings
            or self.excluded
        ):
            return {}
        return {
            "profile": self.profile,
            "config": {
                **({"dhcp-snooping": True} if self.dhcp_snooping else {}),
                **({"dhcp-option82": True} if self.dhcp_option82 else {}),
                **({"dhcp-bridging": True} if self.dhcp_bridging else {}),
            },
            # EOS returned 231, 239, 232 for three consecutive inserts.
            # A binding table is keyed. Insertion order carries no policy meaning.
            **(
                {
                    "source-binding": sorted(
                        self.source_bindings, key=lambda b: (b["vlan"], b["mac"])
                    )
                }
                if self.source_bindings
                else {}
            ),
            **({"guard-excluded-vlan": sorted(self.excluded)} if self.excluded else {}),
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
        "source-binding",
        "guard-excluded-vlan",
        "interface",
    }:
        _fail("Invalid Layer 2 protection candidate")
    cfg = data.get("config", {})
    if not isinstance(cfg, dict) or set(cfg) - {"dhcp-snooping", "dhcp-option82", "dhcp-bridging"}:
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
            - {
                "dhcp-trust",
                "dhcp-rate",
                "dai-trust",
                "dai-rate",
                "dai-burst",
                "ip-source-guard",
                "guard-mac",
            }
        ):
            _fail("Invalid protection interface candidate")
        if "guard-mac" in row["config"] and not isinstance(row["config"]["guard-mac"], str):
            _fail("Invalid source MAC verification type")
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
    for field_name in ("guard-excluded-vlan", "source-binding"):
        if field_name in data and (not isinstance(data[field_name], list) or not data[field_name]):
            _fail("Expected nonempty protection list")
    return Protection(
        profile,
        cfg.get("dhcp-snooping", False),
        cfg.get("dhcp-option82", False),
        tuple(dhcp_vlans),
        tuple(dai_vlans),
        tuple(interfaces),
        tuple(data.get("source-binding", ())),
        cfg.get("dhcp-bridging", False),
        tuple(data.get("guard-excluded-vlan", ())),
    )


def render(config, *, nxos_features=(), interface_rows=(), inspection=None):
    protection = from_candidate(config)
    if protection is None:
        return [], {}
    validate(
        protection,
        nxos_features=nxos_features,
        interface_rows=interface_rows,
        inspection=inspection,
    )
    profile = protection.profile
    lines = []
    if protection.dhcp_snooping:
        lines.append(
            "ip dhcp snooping bridging" if protection.dhcp_bridging else "ip dhcp snooping"
        )
    if protection.dhcp_option82:
        lines.append("ip dhcp snooping information option")
    if protection.dhcp_vlans:
        lines.append("ip dhcp snooping vlan " + format_vlans(protection.dhcp_vlans))
    if protection.source_bindings:
        lines.extend(source_binding.render(profile, list(protection.source_bindings)))
    if protection.excluded:
        prefix = (
            "no ip verify source vlan "
            if profile == "eos"
            else "ip dhcp snooping ipsg-excluded vlan "
        )
        lines.append(prefix + format_vlans(protection.excluded))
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
            option = "dhcp-snooping-vlan" if profile == "nxos" else row.guard_mac
            commands.append(" ip verify source" + (" " + option if option else ""))
    return lines, ports


def scope_issues(device):
    """Check the VLAN path in the supplied model without inferring live bindings."""
    from .switching import expand

    policy = device.get("l2-protection", {})
    protected = policy.get("interface", [])
    ports = {
        row["name"]: row["config"] for row in device.get("interfaces", {}).get("interface", [])
    }
    issues = set()
    if policy.get("profile") == "ios" and policy.get("config", {}).get("dhcp-option82"):
        issues.add("l2-protection-option82-server-review-required")
    if policy.get("config", {}).get("dhcp-bridging"):
        issues.add("l2-protection-dhcp-bridging-and-relay-review-required")
    if bindings := policy.get("source-binding"):
        issues.add("l2-protection-static-host-and-port-review-required")
        if policy["profile"] == "eos":
            clients = {(b["mac"], b["ipv4"], b["interface"]) for b in bindings}
            if len(clients) != len(bindings):
                issues.add("l2-protection-eos-multiple-vlan-binding-syntax-review-required")
        if policy["profile"] == "nxos":
            issues.add("l2-protection-tcam-and-binding-table-review-required")
    if policy.get("guard-excluded-vlan"):
        issues.add("l2-protection-trunk-bypass-review-required")
    if not protected:
        return issues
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
            if guard.get("guard-mac"):
                issues.add("l2-protection-source-mac-platform-review-required")
            if port.get("mode") == "trunk":
                issues.add("l2-protection-trunk-filtering-review-required")
                clients.update(_port_vlans(port).difference(policy.get("guard-excluded-vlan", [])))
            else:
                clients.add(port["access-vlan"])
    if not clients <= upstream:
        issues.add("l2-protection-endpoint-binding-review-required")
    return issues
