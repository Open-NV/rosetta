"""IOS XR customer routing contexts within BGP, separate from provider families."""

from __future__ import annotations

import re

from .bgp import (
    XR_VPN_FAMILIES,
    render_peer_families,
    session_lines,
    session_options,
    validate_session,
)
from .model import ConfigError, ip


def _unique(mapping, key, value):
    if key in mapping:
        raise ConfigError("Duplicate IOS XR BGP VRF setting")
    mapping[key] = value


def _source(name):
    if match := re.fullmatch(r"(?i:loopback) ?(0|[1-9][0-9]{0,8})", name):
        return "Loopback" + match[1]
    if re.fullmatch(
        r"(?:HundredGigE|TenGigE|GigabitEthernet)[0-9]{1,3}(?:/[0-9]{1,3}){3}(?:\.[1-9][0-9]{0,3})?",
        name,
    ):
        return name
    raise ConfigError("Unsupported IOS XR customer neighbor source")


def _family(command):
    match = re.fullmatch(r"address-family (ipv[46]) unicast", command)
    return match[1] + "-unicast" if match else None


def consume(row, parents, line):
    """Read commands below router bgp / vrf. Never accept route targets here."""
    if not parents:
        if name := _family(line):
            _unique(row.setdefault("afi-safi", {}), name, {"name": name})
            return True
        if match := re.fullmatch(r"neighbor (\S+)", line):
            address = ip(match[1])
            _unique(row.setdefault("neighbor", {}), address, {"address": address, "config": {}})
            return True
        return False
    if len(parents) == 1 and (name := _family(parents[0])):
        family = row["afi-safi"][name]
        if line == "label mode per-vrf":
            _unique(family, "label-mode", "per-vrf")
            return True
        if match := re.fullmatch(r"redistribute (static|connected)", line):
            sources = family.setdefault("redistribute", [])
            if match[1] in sources:
                raise ConfigError("Duplicate IOS XR BGP VRF redistribution source")
            sources.append(match[1])
            return True
        return False
    if not (match := re.fullmatch(r"neighbor (\S+)", parents[0])):
        return False
    peer = row["neighbor"][ip(match[1])]
    if len(parents) == 1:
        if match := re.fullmatch(r"remote-as ([1-9][0-9]{0,9})", line):
            _unique(peer["config"], "remote-as", int(match[1]))
            return True
        if line.startswith("update-source "):
            _unique(peer["config"], "update-source", _source(line.removeprefix("update-source ")))
            return True
        if line == "ebgp-multihop":
            _unique(peer["config"], "ebgp-multihop-default", True)
            return True
        if options := session_options(line):
            for key, value in options.items():
                _unique(peer["config"], key, value)
            return True
        if name := _family(line):
            _unique(
                peer.setdefault("neighbor-afi-safi", {}),
                name,
                {"profile": "iosxr", "name": name, "config": {"activate": True}},
            )
            return True
    if len(parents) == 2 and (name := _family(parents[1])):
        if match := re.fullmatch(r"route-policy (\S+) (in|out)", line):
            _unique(peer["neighbor-afi-safi"][name]["config"], "route-policy-" + match[2], match[1])
            return True
    return False


def materialize(row):
    """Convert keyed parser state to the ordered rows in the YANG candidate."""
    result = dict(row)
    if "afi-safi" in row:
        result["afi-safi"] = list(row["afi-safi"].values())
    if "neighbor" in row:
        result["neighbor"] = [
            {**peer, "neighbor-afi-safi": list(peer.get("neighbor-afi-safi", {}).values())}
            for peer in row["neighbor"].values()
        ]
    return result


def validate(row, asn):
    if not any(row.get(key) for key in ("route-distinguisher", "afi-safi", "neighbor")):
        raise ConfigError("Empty IOS XR BGP VRF")
    for peer in row.get("neighbor", []):
        if ip(peer["address"]) != peer["address"] or not peer.get("neighbor-afi-safi"):
            raise ConfigError("Expected a canonical IOS XR customer neighbor with a family")
        validate_session(peer, asn)
        cfg = peer["config"]
        if "update-source" in cfg and _source(cfg["update-source"]) != cfg["update-source"]:
            raise ConfigError("Noncanonical IOS XR customer neighbor source")
        if "ebgp-multihop-default" in cfg and (
            cfg["remote-as"] == asn
            or "ebgp-multihop" in cfg
            or cfg["ebgp-multihop-default"] is not True
        ):
            raise ConfigError("Invalid IOS XR customer multihop setting")
        if ("keepalive" in cfg) != ("hold-time" in cfg):
            raise ConfigError("Expected a pair of customer neighbor timers")
        for family in peer["neighbor-afi-safi"]:
            if family["config"]["activate"] is not True:
                raise ConfigError("Expected an explicit IOS XR customer family")


def lines(row):
    for af in row.get("afi-safi", []):
        yield "  address-family " + af["name"].replace("-", " ")
        if af.get("label-mode"):
            yield "   label mode " + af["label-mode"]
        for source in af.get("redistribute", []):
            yield "   redistribute " + source
        yield "  !"
    for peer in row.get("neighbor", []):
        yield "  neighbor " + peer["address"]
        yield f"   remote-as {peer['config']['remote-as']}"
        if source := peer["config"].get("update-source"):
            yield "   update-source " + source
        if peer["config"].get("ebgp-multihop-default"):
            yield "   ebgp-multihop"
        yield from session_lines(peer["config"], "   ")
        for line in render_peer_families("iosxr", peer):
            yield " " + line
        yield "  !"


def review(device, issues):
    """Surface missing declarations without inferring policy, labels or reachability."""
    bgp = device.get("routing", {}).get("bgp", {})
    provider = {r["name"] for r in bgp.get("afi-safi", [])} & XR_VPN_FAMILIES
    active = {
        af["name"] for peer in bgp.get("neighbor", []) for af in peer.get("neighbor-afi-safi", [])
    } & XR_VPN_FAMILIES
    if provider or active:
        issues.add("iosxr-vpn-provider-peering-and-label-review-required")
    if active - provider:
        issues.add("iosxr-vpn-provider-global-family-unconfirmed")
    instances = {
        r["name"]: set(r["config"].get("address-family", []))
        for r in device.get("network-instances", {}).get("network-instance", [])
    }
    ports = {
        r["name"].casefold(): r["config"].get("vrf")
        for r in device.get("interfaces", {}).get("interface", [])
    }
    for row in bgp.get("vpn-instance", []):
        if "route-distinguisher" not in row:
            issues.add("iosxr-vpn-route-distinguisher-unconfirmed")
        families = {af["name"] for af in row.get("afi-safi", [])}
        customer = set()
        for peer in row.get("neighbor", []):
            cfg = peer["config"]
            external = cfg["remote-as"] != bgp["config"]["local-as"]
            if source := cfg.get("update-source"):
                if source.casefold() in ports and ports[source.casefold()] != row["vrf"]:
                    issues.add("iosxr-vpn-customer-source-vrf-review-required")
            if "ebgp-multihop" in cfg or "ebgp-multihop-default" in cfg:
                issues.add("iosxr-vpn-customer-multihop-path-review-required")
            if "keepalive" in cfg:
                issues.add("iosxr-vpn-customer-negotiated-timers-review-required")
            for af in peer["neighbor-afi-safi"]:
                customer.add(af["name"])
                if external and not {"route-policy-in", "route-policy-out"} <= af["config"].keys():
                    issues.add("iosxr-vpn-customer-policy-pair-unconfirmed")
        if customer - families:
            issues.add("iosxr-vpn-customer-bgp-family-unconfirmed")
        if {name.split("-")[0] for name in customer | families} - instances.get(row["vrf"], set()):
            issues.add("iosxr-vpn-network-instance-family-unconfirmed")
