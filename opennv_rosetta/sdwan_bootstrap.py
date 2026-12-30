"""Managed IOS XE Ethernet bootstrap bindings and offline review."""

import re

from .model import ConfigError
from .sdwan import set_once

TUNNEL = re.compile(r"(?:Tunnel|tunnel)(?:0|[1-9][0-9]{0,8})")
ETHERNET = re.compile(
    r"(?:GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|FortyGigabitEthernet|HundredGigE)"
    r"[0-9]+(?:/[0-9]+){0,3}(?:\.[1-9][0-9]{0,8})?"
)
PROFILE = "iosxe_sdwan"


def tunnel_names(statements):
    """Reserve the whole SD-WAN interface before generic GRE consumes its source."""
    return {
        s.parents[0][10:]
        for s in statements
        if len(s.parents) == 1
        and s.parents[0].startswith("interface ")
        and s.command in {"tunnel mode sdwan", "ipv6 enable"}
        and TUNNEL.fullmatch(s.parents[0][10:])
    }


def consume(cfg, line):
    tunnel = cfg.setdefault("sdwan-tunnel", {"profile": PROFILE})
    if line == "tunnel mode sdwan":
        set_once(tunnel, "mode", "sdwan")
    elif line == "ipv6 enable":
        set_once(tunnel, "ipv6-enabled", True)
    elif match := re.fullmatch(r"(ip unnumbered|tunnel source) (\S+)", line):
        key = "source-interface" if match[1] == "tunnel source" else "ipv4-unnumbered"
        set_once(tunnel, key, match[2])
    else:
        return False
    return True


def validate(cfg):
    tunnel = cfg["sdwan-tunnel"]
    if not TUNNEL.fullmatch(cfg["name"]) or cfg.keys() - {
        "name",
        "description",
        "enabled",
        "sdwan-tunnel",
    }:
        raise ConfigError("Expected an unnumbered managed transport tunnel")
    for key in ("source-interface", "ipv4-unnumbered"):
        if key in tunnel and not ETHERNET.fullmatch(tunnel[key]):
            raise ConfigError("Expected a managed Ethernet transport")
    if "mode" not in tunnel:
        if set(tunnel) != {"profile", "ipv6-enabled"}:
            raise ConfigError("Expected an explicit SD-WAN tunnel mode")
    elif "source-interface" not in tunnel:
        raise ConfigError("Missing SD-WAN tunnel source")


def lines(profile, cfg):
    if profile != PROFILE:
        raise ConfigError("A managed overlay tunnel requires the IOS XE SD-WAN renderer")
    tunnel = cfg["sdwan-tunnel"]
    if "ipv4-unnumbered" in tunnel:
        yield " ip unnumbered " + tunnel["ipv4-unnumbered"]
    if "mode" in tunnel:
        yield " tunnel source " + tunnel["source-interface"]
        yield " tunnel mode sdwan"
    if "ipv6-enabled" in tunnel:
        yield " ipv6 enable"


def review(wan, ports):
    """Flag missing or inconsistent configuration without assuming reachability."""
    issues = set()
    system = wan.get("config", {})
    if "upgrade-confirm" in system or "upgrade-confirm-disabled" in system:
        issues.add("sdwan-previous-image-and-upgrade-confirmation-review-required")
    if "upgrade-confirm-disabled" in system:
        issues.add("sdwan-upgrade-confirmation-explicitly-disabled")
    if system.get("admin-tech-on-failure"):
        issues.add("sdwan-reboot-diagnostics-storage-and-privacy-review-required")
    if {"validator-port", "domain-id", "sp-organization-name"} & system.keys() or ":" in system.get(
        "validator", ""
    ):
        issues.add("sdwan-validator-reachability-and-certificate-identity-review-required")
    if {"ipv6-strict-control", "ipv6-strict-control-reset"} & system.keys():
        issues.add("sdwan-control-family-and-validator-reachability-review-required")

    interfaces = {row["name"]: row for row in ports}
    transports = {t["name"]: t["tunnel"] for t in wan.get("transport", ()) if "tunnel" in t}
    bound = set()
    for port in ports:
        if not (tunnel := port.get("sdwan-tunnel")):
            continue
        issues.add("sdwan-bootstrap-transport-and-commit-order-review-required")
        if port.get("enabled") is False:
            issues.add("sdwan-overlay-tunnel-disabled")
        if "source-interface" not in tunnel:
            issues.add("sdwan-overlay-tunnel-source-not-in-fragment")
            continue
        source = tunnel["source-interface"]
        if source in bound:
            issues.add("sdwan-multiple-tunnels-share-source")
        bound.add(source)
        if source not in interfaces:
            issues.add("sdwan-bootstrap-physical-interface-not-in-fragment")
        else:
            physical = interfaces[source]
            if physical.get("enabled") is False:
                issues.add("sdwan-bootstrap-physical-interface-disabled")
            if "vrf" in physical:
                issues.add("sdwan-bootstrap-interface-outside-transport-vpn")
        if tunnel.get("ipv4-unnumbered", source) != source:
            issues.add("sdwan-tunnel-donor-and-source-differ")
        if source not in transports:
            issues.add("sdwan-tunnel-source-without-matching-transport")
        elif not {"encapsulation", "encapsulation-options"} & transports[source].keys():
            issues.add("sdwan-transport-encapsulation-not-in-fragment")
        if system.get("ipv6-strict-control") and not tunnel.get("ipv6-enabled"):
            issues.add("sdwan-ipv6-control-without-tunnel-ipv6-enable")
    return issues
