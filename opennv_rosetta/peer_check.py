"""Compare a pair of Ethernet MLAG or vPC fragments without exposing identifiers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from ipaddress import ip_interface

from .device_check import check_device
from .model import ROOT, ConfigError
from .parsers import parse
from .switching import expand


@dataclass(frozen=True)
class PeerCheck:
    platform: str
    passed_pair_checks: bool
    issues: tuple[str, ...]


def _side(platform, text, issues):
    report = check_device(platform, text).candidate
    if not report.round_trip:
        raise ConfigError("Cannot project a peer")
    if report.unresolved:
        issues.add("unresolved-local-reference")
    issues.update(i for i in report.issues if i != "multichassis-peer-review-required")
    device = parse(platform, text)[ROOT]
    mc = device.get("multi-chassis")
    if not mc:
        raise ConfigError("No peer configuration")
    ports = {
        row["name"]: row["config"] for row in device.get("interfaces", {}).get("interface", [])
    }
    aggregates = {}
    seen = set()
    for name, cfg in ports.items():
        if name.lower() in seen:
            issues.add("ambiguous-interface-name")
        seen.add(name.lower())
        if group := cfg.get("channel-group"):
            if not re.fullmatch(r"Ethernet[1-9][0-9]*(?:/[0-9]+){0,2}", name):
                issues.add("ambiguous-bundle-member")
            if cfg.keys() & {"address", "vrf", "dot1q", "aggregate-id"}:
                issues.add("routed-bundle-member")
            aggregates.setdefault(group["id"], []).append((group["mode"], cfg.get("enabled")))
    if platform == "nxos" and "lacp" not in device.get("system", {}).get("config", {}).get(
        "nxos-feature", []
    ):
        issues.add("missing-lacp-feature")

    def bundle(name, minimum):
        cfg = ports.get(name, {})
        if cfg.get("mode") != "trunk" or "trunk-allowed" not in cfg:
            issues.add("missing-explicit-trunk-policy")
        if cfg.get("enabled") is False:
            issues.add("disabled-bundle")
        if name:
            members = aggregates.get(int(name[len("Port-Channel") :]), [])
            if len(members) < minimum or any(
                mode != "active" or enabled is False for mode, enabled in members
            ):
                issues.add("insufficient-active-lacp-members")
        return (expand(cfg.get("trunk-allowed", "none")), cfg.get("native-vlan"), cfg.get("mtu"))

    trunk = bundle(mc.get("peer-link"), 2)
    down = {row["id"]: bundle(row["interface"], 1) for row in mc.get("mc-member", [])}
    if not down:
        issues.add("missing-downstream-binding")
    if any(not policy[0] or not policy[0] <= trunk[0] for policy in down.values()):
        issues.add("service-vlan-absent-on-peer-link")
    if platform == "eos":
        svi = mc.get("local-interface", "")
        addr = [ip_interface(i) for i in ports.get(svi, {}).get("address", []) if ":" not in i]
        if len(addr) != 1 or not svi or ports.get(svi, {}).get("enabled") is False:
            raise ConfigError("Expected one control address")
        vid = int(svi[4:])
        if vid not in trunk[0] or vid not in {
            v["vlan-id"] for v in device.get("vlans", {}).get("vlan", [])
        }:
            issues.add("missing-control-vlan")
        if any(vid in policy[0] for policy in down.values()):
            issues.add("control-vlan-on-downstream-link")
        if "vrf" in ports[svi]:
            issues.add("mlag-control-vrf-outside-profile")
        local = addr[0]
        if (
            local.ip in (local.network.network_address, local.network.broadcast_address)
            and local.network.prefixlen < 31
        ):
            issues.add("invalid-control-host")
        endpoints = (str(local.ip), mc.get("peer-address"), (svi, local.network))
    else:
        ka = mc.get("keepalive", {})
        endpoints = (ka.get("source"), ka.get("destination"), ka.get("vrf"))
    return mc.get("domain"), trunk, down, endpoints


def check_pair(platform: str, left: str, right: str) -> PeerCheck:
    """Check the documented symmetric trunk and active-member profile only."""
    if platform not in ("eos", "nxos"):
        raise ConfigError("Peer checks require EOS or NX-OS")
    issues = set()
    try:
        a = _side(platform, left, issues)
        b = _side(platform, right, issues)
    except (ConfigError, TypeError, ValueError, KeyError, IndexError, RecursionError):
        issues.add("invalid-or-incomplete-peer")
    else:
        if not a[0] or a[0] != b[0]:
            issues.add("domain-mismatch")
        if a[1] != b[1]:
            issues.add("peer-trunk-mismatch")
        if a[2] != b[2]:
            issues.add("downstream-policy-mismatch")
        local, remote, scope = a[3]
        if not all((local, remote, scope)) or local == remote or (remote, local, scope) != b[3]:
            issues.add("control-endpoint-mismatch")
    return PeerCheck(platform, not issues, tuple(sorted(issues)))
