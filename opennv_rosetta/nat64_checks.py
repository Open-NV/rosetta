"""Cross-check stateful translation fragments without inferring live device state."""

import re
from ipaddress import IPv4Address, IPv6Network, ip_interface

from .ethernet import CATALYST
from .model import ConfigError

PORT = re.compile(rf"(?:{CATALYST}|Port-channel[1-9][0-9]*)(?:\.[1-9][0-9]*)?")


def _ranges(nat):
    for row in nat.get("pool", []):
        yield IPv4Address(row["start"]), IPv4Address(row["end"])
    for row in nat.get("static-mapping", []):
        value = IPv4Address(row["ipv4"])
        yield value, value


def validate_device(device):
    """Enforce single-profile ownership and explicit Cisco coexistence restrictions."""
    ios = device.get("ios-nat64", {})
    xr = device.get("xr-nat64", {})
    legacy = device.get("nat44", {})
    profiles = {state["profile"] for state in (ios, xr, device.get("iosxe-sdwan-nat")) if state}
    for row in device.get("interfaces", {}).get("interface", []):
        cfg = row["config"]
        if "iosxe-sdwan-nat-interface" in cfg:
            profiles.add("iosxe_sdwan")
        if "ios-nat64-interface" not in cfg:
            continue
        profile = cfg["ios-nat64-interface"]["profile"]
        profiles.add(profile)
        if not PORT.fullmatch(row["name"]) or "dtp-mode" in cfg:
            raise ConfigError("Stateful NAT64 requires a routed Ethernet interface")
        if profile == "ios" and "vrf" in cfg:
            raise ConfigError("VRF-aware NAT64 requires a qualified IOS XE profile")
    if len(profiles) > 1 or (profiles and legacy and legacy["profile"] not in profiles):
        raise ConfigError("Cannot combine translation settings from different profiles")
    if xr:
        names = {row["name"] for row in xr["cgn-service"]}
        if any(row["name"] in names for row in legacy.get("cgn-service", [])):
            raise ConfigError("Mixed NAT44 and NAT64 under one CGN service is unsupported")
    if not ios or not legacy:
        return
    # Check intervals without enumerating addresses, including adjacent / boundary cases.
    intervals = [(start, end, 0) for start, end in _ranges(ios)]
    for row in legacy.get("address-pool", []):
        intervals.append((IPv4Address(row["first"]), IPv4Address(row.get("last", row["first"])), 1))
    ends = [-1, -1]
    for start, end, kind in sorted(intervals):
        if int(start) <= ends[1 - kind]:
            raise ConfigError("NAT44 and NAT64 cannot share translation pool addresses")
        ends[kind] = max(ends[kind], int(end))


def review(device):
    """Keep topology, defaults and forwarding assumptions visible in device checks."""
    issues = set()
    if xr := device.get("xr-nat64"):
        issues.add("xr-nat64-vsm-serviceapp-routing-and-forwarding-review-required")
        for service in xr["cgn-service"]:
            for instance in service["nat64-stateful"]:
                if not all(
                    instance.get(k)
                    for k in ("ipv4-address-pool", "serviceapp-ipv4", "serviceapp-ipv6")
                ):
                    issues.add("xr-nat64-incomplete-service")
    nat = device.get("ios-nat64", {})
    ports = [
        row["config"]
        for row in device.get("interfaces", {}).get("interface", [])
        if "ios-nat64-interface" in row["config"]
    ]
    if not nat and not ports:
        return issues
    issues.add("ios-nat64-routing-translation-and-forwarding-review-required")
    if not device.get("system", {}).get("config", {}).get("ipv6-unicast-routing"):
        issues.add("ios-nat64-ipv6-routing-unverified")
    if not nat.get("static-mapping") and not nat.get("dynamic-mapping"):
        issues.add("ios-nat64-mapping-unverified")
    if "stateful-prefix" not in nat:
        issues.add("ios-nat64-default-prefix-review-required")
    if prefix := nat.get("stateful-prefix"):
        synthesis = IPv6Network(prefix["network"])
        referenced = {row["acl"] for row in nat.get("dynamic-mapping", [])}
        for acl in device.get("access-lists", {}).get("cli-acl", []):
            if (
                acl["platform"] != nat["profile"]
                or acl["family"] != "ipv6"
                or acl["name"] not in referenced
            ):
                continue
            # An earlier deny or deployment-specific routes can narrow the
            # effective set. Flag intersections without inferring an actual drop.
            for entry in acl.get("access-entry", []):
                if entry.get("action") != "permit":
                    continue
                source = entry.get("source", {})
                value = source.get("prefix") or source.get("host")
                if source.get("any") or (value and IPv6Network(value).overlaps(synthesis)):
                    issues.add("ios-nat64-acl-source-and-synthesis-prefix-overlap-review-required")
    scope = nat.get("stateful-prefix", {}).get("vrf")
    if any(cfg.get("vrf") != scope for cfg in ports):
        issues.add("ios-nat64-interface-vrf-review-required")
    if scope is not None:
        issues.add("iosxe-nat64-vrf-release-and-platform-review-required")
    families = {
        ip_interface(address).version
        for cfg in ports
        if cfg.get("vrf") == scope and cfg.get("enabled", True)
        for address in cfg.get("address", [])
    }
    if families != {4, 6}:
        issues.add("ios-nat64-interface-addressing-unverified")
    last = -1
    for start, end in sorted(_ranges(nat)):
        if int(start) <= last:
            issues.add("ios-nat64-overlapping-addresses-review-required")
        last = max(last, int(end))
    return issues
