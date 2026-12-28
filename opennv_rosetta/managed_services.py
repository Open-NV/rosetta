"""Typed IOS XE Catalyst SD-WAN AppQoE, service-chain and SSL-proxy subset."""

from __future__ import annotations

import re

from .model import ConfigError, ip

PROFILES = {"iosxe_sdwan"}
SERVICE_TYPES = {"firewall", "intrusion-detection", "intrusion-detection-prevention"} | {
    f"netsvc{i}" for i in range(1, 11)
}
IF_TYPES = {
    "Ethernet",
    "FastEthernet",
    "FiveGigabitEthernet",
    "FortyGigabitEthernet",
    "GigabitEthernet",
    "HundredGigabitEthernet",
    "TenGigabitEthernet",
    "TwentyFiveGigE",
    "TwoGigabitEthernet",
}
IF_NAME = re.compile(r"(?:0|[1-9][0-9]*)(?:/(?:0|[1-9][0-9]*)){0,3}")
VRF = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}")
TRACKER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
TLS_SETTINGS = {
    "minimum-tls-version": {"tlsv1", "tlsv1.1", "tlsv1.2"},
    "failure-mode": {"close", "open"},
    "certificate-revocation-check": {"none", "ocsp"},
    "expired-certificate": {"decrypt", "drop"},
    "unknown-status": {"decrypt", "drop"},
    "untrusted-certificate": {"decrypt", "drop"},
    "unsupported-cipher-suites": {"drop", "no-decrypt"},
    "unsupported-protocol-versions": {"drop", "no-decrypt"},
}


def _fail(message="Invalid or unsupported managed service setting"):
    raise ConfigError(message)


def _once(row, key, value):
    if key in row:
        _fail("Repeated managed service setting")
    row[key] = value


def _int(value, low, high):
    if type(value) is not int or not low <= value <= high:
        _fail("Managed service integer outside documented range")


def _chain_name(value):
    if not isinstance(value, str) or not re.fullmatch(r"SC(?:[1-9]|1[0-6])", value):
        _fail("IOS XE SD-WAN service chain must be named SC1 through SC16")
    return value


def _interface(typ, name):
    if (
        not isinstance(typ, str)
        or typ not in IF_TYPES
        or not isinstance(name, str)
        or not IF_NAME.fullmatch(name)
    ):
        _fail("Service handoff requires a qualified Ethernet interface")


class Projection:
    def __init__(self, profile):
        if profile not in PROFILES:
            _fail("Managed services require IOS XE Catalyst SD-WAN")
        self.profile = profile
        self.appqoe = None
        self.ssl = None
        self.chains = {}
        self._chain = None
        self._service = None
        self._pair = None

    def consume(self, stmt):
        parents, line = stmt.parents, stmt.command
        if parents in {(), ("sdwan",)}:
            if (parents and line == "sslproxy") or (
                not parents and line.startswith(("appqoe ", "no appqoe ", "service-chain "))
            ):
                _fail("Incorrect managed service context")
            if line in {"appqoe tcpopt enable", "no appqoe tcpopt enable"}:
                if self.appqoe is not None:
                    _fail("Repeated AppQoE TCP optimization setting")
                self.appqoe = line == "appqoe tcpopt enable"
                return True
            if line == "sslproxy":
                if self.ssl is not None:
                    _fail("Repeated SSL proxy context")
                self.ssl = {}
                return True
            if m := re.fullmatch(r"service-chain (\S+)", line):
                name = _chain_name(m[1])
                if name in self.chains:
                    _fail("Duplicate managed service chain")
                self._chain = {"name": name, "chain-service": []}
                self.chains[name] = self._chain
                self._service = self._pair = None
                return True
            return False
        if parents == ("sslproxy",) and self.ssl is not None:
            if line in ("enable", "no enable"):
                _once(self.ssl, "enabled", line == "enable")
                return True
            if m := re.fullmatch(r"settings (\S+) (\S+)", line):
                key, value = m.groups()
                if key == "minimum-tls-version":
                    _fail("Use the qualified minimum-tls-ver spelling")
                if key == "minimum-tls-ver":
                    key = "minimum-tls-version"
                if key not in TLS_SETTINGS or value not in TLS_SETTINGS[key]:
                    _fail("Unsupported SSL proxy setting")
                _once(self.ssl, key, value)
                return True
            if line.startswith(("ca-", "certificate-", "rsa-", "eckey-")):
                _fail("Certificate and key configuration is outside this projection")
            return False
        if self._chain is None:
            return False
        chain_parent = ("sdwan", f"service-chain {self._chain['name']}")
        if parents == chain_parent:
            if m := re.fullmatch(r"service-chain-description (\S+)", line):
                _once(self._chain, "description", m[1])
                return True
            if line == "service-chain-enable":
                _once(self._chain, "enabled", True)
                return True
            if line == "no service-chain-enable":
                _once(self._chain, "enabled", False)
                return True
            if line == "track-enable":
                _once(self._chain, "tracking", True)
                return True
            if line == "no track-enable":
                _once(self._chain, "tracking", False)
                return True
            if m := re.fullmatch(r"service-chain-vrf (\S+)", line):
                _once(self._chain, "vrf", m[1])
                return True
            if m := re.fullmatch(r"service (\S+)", line):
                typ = m[1]
                if typ not in SERVICE_TYPES:
                    _fail("Unsupported service type")
                if any(row["type"] == typ for row in self._chain["chain-service"]):
                    _fail("Duplicate service type in chain")
                self._service = {"type": typ}
                self._chain["chain-service"].append(self._service)
                self._pair = None
                return True
            if line.startswith("service ") or line.startswith("service-chain-"):
                _fail("Malformed service-chain command")
            return False
        if self._service is None:
            return False
        service_parent = chain_parent + (f"service {self._service['type']}",)
        if parents == service_parent:
            if m := re.fullmatch(r"sequence ([1-9][0-9]{0,4})", line):
                _once(self._service, "sequence", int(m[1]))
                return True
            if line == "service-transport-ha-pair 1":
                # Cisco describes a count. Do not invent a keyed list of pair IDs.
                _once(self._service, "pair-count", 1)
                self._service["chain-endpoint"] = []
                self._pair = self._service
                return True
            if line.startswith("service-"):
                _fail("Malformed service transport command")
            return False
        if self._pair is None:
            return False
        pair_parent = service_parent + ("service-transport-ha-pair 1",)
        if parents == pair_parent:
            if m := re.fullmatch(
                r"(active|backup) (tx|rx) (ipv4|ipv6) (\S+) (\S+) (\S+)(?: endpoint-tracker (\S+))?",
                line,
            ):
                role, direction, family, address, typ, name, tracker = m.groups()
                _interface(typ, name)
                parsed = ip(address, family=4 if family == "ipv4" else 6)
                if tracker is not None and not TRACKER.fullmatch(tracker):
                    _fail("Invalid service endpoint tracker name")
                endpoint = {
                    "role": role,
                    "direction": direction,
                    "family": family,
                    "address": parsed,
                    "interface-type": typ,
                    "interface-name": name,
                }
                if tracker is not None:
                    endpoint["endpoint-tracker"] = tracker
                if any(
                    e["role"] == role and e["direction"] == direction
                    for e in self._pair["chain-endpoint"]
                ):
                    _fail("Duplicate service HA endpoint role and direction")
                self._pair["chain-endpoint"].append(endpoint)
                return True
            if line.startswith(("active ", "backup ", "tunnel-interface ")):
                _fail("Malformed or unsupported Ethernet service handoff")
        return False

    def data(self):
        if self.appqoe is None and self.ssl is None and not self.chains:
            return None
        data = {"profile": self.profile}
        if self.appqoe is not None:
            data["appqoe"] = {"tcp-optimization": self.appqoe}
        if self.ssl is not None:
            data["ssl-proxy"] = self.ssl
        if self.chains:
            for chain in self.chains.values():
                chain["chain-service"].sort(key=lambda row: row.get("sequence", 0))
            data["service-chain"] = list(self.chains.values())
        validate(data)
        return data


def validate(data):
    if not isinstance(data, dict) or data.get("profile") != "iosxe_sdwan":
        _fail("Managed services require the IOS XE Catalyst SD-WAN profile")
    if set(data) == {"profile"} or set(data) - {"profile", "appqoe", "ssl-proxy", "service-chain"}:
        _fail("Unsupported managed service field")
    if "appqoe" in data:
        app = data["appqoe"]
        if (
            not isinstance(app, dict)
            or set(app) != {"tcp-optimization"}
            or type(app["tcp-optimization"]) is not bool
        ):
            _fail("Invalid AppQoE TCP optimization state")
    ssl = data.get("ssl-proxy")
    if "ssl-proxy" in data:
        if (
            not isinstance(ssl, dict)
            or not ssl
            or set(ssl) - {"enabled", *TLS_SETTINGS}
            or ("enabled" in ssl and type(ssl["enabled"]) is not bool)
        ):
            _fail("Invalid SSL proxy settings")
        for key, allowed in TLS_SETTINGS.items():
            if key in ssl and (not isinstance(ssl[key], str) or ssl[key] not in allowed):
                _fail("Invalid SSL proxy setting value")
    chains = data.get("service-chain", [])
    if not isinstance(chains, list):
        _fail("Service chains must be an ordered list")
    seen, used = set(), set()
    for chain in chains:
        if not isinstance(chain, dict) or set(chain) - {
            "name",
            "vrf",
            "description",
            "enabled",
            "tracking",
            "chain-service",
        }:
            _fail("Invalid service chain")
        if "description" in chain and (
            not isinstance(chain["description"], str) or not TRACKER.fullmatch(chain["description"])
        ):
            _fail("Unsupported service chain description")
        name = _chain_name(chain.get("name"))
        if name in seen:
            _fail("Duplicate service chain name")
        seen.add(name)
        if (
            "vrf" not in chain
            or not isinstance(chain["vrf"], str)
            or not VRF.fullmatch(chain["vrf"])
        ):
            _fail("Service chain requires a configured VPN name")
        for key in ("enabled", "tracking"):
            if key in chain and type(chain[key]) is not bool:
                _fail("Invalid service chain switch")
        services = chain.get("chain-service")
        if not isinstance(services, list) or not services or len(services) > 4:
            _fail("Service chain requires one to four ordered services")
        types, seqs = set(), set()
        for service in services:
            if not isinstance(service, dict) or set(service) - {
                "type",
                "sequence",
                "pair-count",
                "chain-endpoint",
            }:
                _fail("Invalid service-chain service")
            if (
                not isinstance(service.get("type"), str)
                or service["type"] not in SERVICE_TYPES
                or service["type"] in types
            ):
                _fail("Invalid or duplicate service type")
            types.add(service["type"])
            _int(service.get("sequence"), 1, 65535)
            if service["sequence"] in seqs:
                _fail("Duplicate service sequence")
            seqs.add(service["sequence"])
            _int(service.get("pair-count"), 1, 1)
            endpoints = service.get("chain-endpoint")
            if not isinstance(endpoints, list) or not endpoints:
                _fail("Service HA pair needs an endpoint")
            roles = set()
            families = set()
            has_active = False
            for ep in endpoints:
                required = {
                    "role",
                    "direction",
                    "family",
                    "address",
                    "interface-type",
                    "interface-name",
                }
                if (
                    not isinstance(ep, dict)
                    or set(ep) - required - {"endpoint-tracker"}
                    or not required <= set(ep)
                ):
                    _fail("Invalid service endpoint")
                if not all(isinstance(ep[f], str) for f in required):
                    _fail("Invalid endpoint field type")
                if (
                    ep["role"] not in {"active", "backup"}
                    or ep["direction"] not in {"tx", "rx"}
                    or ep["family"] not in {"ipv4", "ipv6"}
                ):
                    _fail("Invalid service endpoint role or address family")
                has_active |= ep["role"] == "active"
                families.add(ep["family"])
                _interface(ep["interface-type"], ep["interface-name"])
                if ip(ep["address"], family=4 if ep["family"] == "ipv4" else 6) != ep["address"]:
                    _fail("Non-canonical service address")
                role = (ep["role"], ep["direction"])
                if role in roles:
                    _fail("Duplicate service endpoint role and direction")
                roles.add(role)
                if "endpoint-tracker" in ep and (
                    not isinstance(ep["endpoint-tracker"], str)
                    or not TRACKER.fullmatch(ep["endpoint-tracker"])
                ):
                    _fail("Invalid service endpoint tracker")
                key = (
                    ep["interface-type"],
                    ep["interface-name"],
                    ep["family"],
                    ep["address"],
                    ep["role"],
                    ep["direction"],
                )
                if key in used:
                    _fail("Service endpoint address/interface is reused")
                used.add(key)
            if not has_active:
                _fail("Service HA pair requires an active Ethernet endpoint")
            if len(families) != 1 or any(
                ("active", direction) not in roles for _, direction in roles
            ):
                _fail("Each HA pair needs a single family and matching active directions")
    if chains and data.get("appqoe", {}).get("tcp-optimization") is True:
        _fail("IOS XE SD-WAN does not support AppQoE and service chaining on one device")
    if not chains and "service-chain" in data:
        _fail("Empty service-chain list")


def render_definitions(profile, data):
    validate(data)
    if profile != "iosxe_sdwan":
        _fail("Managed services cannot change profile")
    lines = []
    if "appqoe" in data or data.get("service-chain"):
        lines.append("sdwan")
    if app := data.get("appqoe"):
        lines.append(
            " appqoe tcpopt enable" if app["tcp-optimization"] else " no appqoe tcpopt enable"
        )
    for chain in data.get("service-chain", []):
        lines.append(f" service-chain {chain['name']}")
        if "description" in chain:
            lines.append(f"  service-chain-description {chain['description']}")
        lines.append(f"  service-chain-vrf {chain['vrf']}")
        if chain.get("enabled") is False:
            lines.append("  no service-chain-enable")
        elif chain.get("enabled") is True:
            lines.append("  service-chain-enable")
        if chain.get("tracking") is False:
            lines.append("  no track-enable")
        elif chain.get("tracking") is True:
            lines.append("  track-enable")
        for service in sorted(chain["chain-service"], key=lambda row: row["sequence"]):
            lines.append(f"  service {service['type']}")
            lines.append(f"   sequence {service['sequence']}")
            lines.append("   service-transport-ha-pair 1")
            for ep in service["chain-endpoint"]:
                cmd = f"    {ep['role']} {ep['direction']} {ep['family']} {ep['address']} {ep['interface-type']} {ep['interface-name']}"
                if "endpoint-tracker" in ep:
                    cmd += " endpoint-tracker " + ep["endpoint-tracker"]
                lines.append(cmd)
    ssl = data.get("ssl-proxy")
    if ssl:
        lines.append("sslproxy")
        if "enabled" in ssl:
            lines.append(" enable" if ssl["enabled"] else " no enable")
        for key in TLS_SETTINGS:
            if key in ssl:
                native_key = "minimum-tls-ver" if key == "minimum-tls-version" else key
                lines.append(f" settings {native_key} {ssl[key]}")
    return "\n".join(lines) + ("\n" if lines else "")


def review(data):
    """Return operator checks for dependencies outside this native projection."""
    validate(data)
    issues = set()
    if data.get("appqoe", {}).get("tcp-optimization") is True:
        issues.add("managed-appqoe-peer-and-traffic-policy-review-required")
    chains = data.get("service-chain", [])
    if chains:
        issues.add("managed-service-chain-manager-policy-vpn-and-reachability-review-required")
        if any(
            "endpoint-tracker" in endpoint
            for chain in chains
            for service in chain["chain-service"]
            for endpoint in service["chain-endpoint"]
        ):
            issues.add("managed-service-endpoint-tracker-routing-review-required")
    if "ssl-proxy" in data:
        ssl = data["ssl-proxy"]
        if "enabled" not in ssl:
            issues.add("managed-ssl-proxy-activation-unspecified")
        if ssl.get("failure-mode") == "open" or ssl.get("certificate-revocation-check") == "none":
            issues.add("managed-ssl-proxy-exception-policy-review-required")
        issues.add("managed-ssl-proxy-policy-and-certificate-provisioning-review-required")
    return issues
