"""NX-OS BGP unicast peers, keyed by VRF before neighbor and address family."""

from __future__ import annotations

import re

from . import bgp_controls
from .bgp import (
    network_prefix,
    render_peer_families,
    session_lines,
    session_options,
    validate_session,
)
from .model import ConfigError, ip
from .nxos_interfaces import source_interface

_NEIGHBOR = re.compile(r"neighbor (\S+)(?: remote-as ([1-9][0-9]{0,9}))?")


def _family(line):
    match = re.fullmatch(r"address-family (ipv[46]) unicast", line)
    return match[1] + "-unicast" if match else None


def _add(mapping, key, value):
    if key in mapping:
        raise ConfigError("Duplicate Nexus BGP VRF declaration or option")
    mapping[key] = value


def consume(row, parents, line):
    """Only consume lines beneath a declared router BGP VRF."""
    if not parents:
        if line.startswith("router-id "):
            _add(row, "router-id", ip(line.removeprefix("router-id "), family=4))
            return True
        if name := _family(line):
            _add(row.setdefault("afi-safi", {}), name, {"name": name})
            return True
        if match := _NEIGHBOR.fullmatch(line):
            address = ip(match[1])
            cfg = {"remote-as": int(match[2])} if match[2] else {}
            _add(row.setdefault("neighbor", {}), address, {"address": address, "config": cfg})
            return True
        return False

    if len(parents) == 1 and (name := _family(parents[0])):
        if prefix := network_prefix("nxos", line, 4 if name == "ipv4-unicast" else 6):
            networks = row["afi-safi"][name].setdefault("network", [])
            if prefix in networks:
                raise ConfigError("Duplicate BGP network in the same VRF family")
            networks.append(prefix)
            return True
        return False

    if not (parent := _NEIGHBOR.fullmatch(parents[0])):
        return False
    peer = row["neighbor"][ip(parent[1])]
    if len(parents) == 1:
        if name := _family(line):
            _add(
                peer.setdefault("neighbor-afi-safi", {}),
                name,
                {"name": name, "profile": "nxos", "config": {"activate": True}},
            )
            return True
        if match := re.fullmatch(r"remote-as ([1-9][0-9]{0,9})", line):
            _add(peer["config"], "remote-as", int(match[1]))
            return True
        if line.startswith("update-source "):
            _add(
                peer["config"],
                "update-source",
                source_interface(line.removeprefix("update-source ")),
            )
            return True
        if options := session_options(line):
            for key, value in options.items():
                _add(peer["config"], key, value)
            return True
    if len(parents) == 2 and (name := _family(parents[1])):
        cfg = peer["neighbor-afi-safi"][name]["config"]
        if match := re.fullmatch(r"route-map (\S+) (in|out)", line):
            _add(cfg, "route-map-" + match[2], match[1])
            return True
        if match := re.fullmatch(r"send-community(?: (standard|extended|both))?", line):
            _add(cfg, "send-community", match[1] or "bare")
            return True
        if options := bgp_controls.parse_cli("nxos", line):
            bgp_controls.attach(cfg, "nxos", options)
            return True
    return False


def validate(row, local_as):
    if row["vrf"].casefold() == "default" or not (row.get("afi-safi") or row.get("neighbor")):
        raise ConfigError("Expected a named Nexus VRF with a unicast family or peer")
    if {"route-distinguisher", "vpn-targets"} & row.keys():
        raise ConfigError("Nexus VPN targets belong to the network instance")
    if "router-id" in row:
        ip(row["router-id"], family=4)
    for af in row.get("afi-safi", []):
        if set(af) - {"name", "network"}:
            raise ConfigError("Unsupported Nexus BGP VRF address-family setting")
        for prefix in af.get("network", []):
            version = 4 if af["name"] == "ipv4-unicast" else 6
            if ip(prefix, "network", version) != prefix:
                raise ConfigError("Expected a canonical BGP VRF prefix")
    peers = row.get("neighbor", [])
    bgp_controls.validate({"config": {"local-as": local_as}, "neighbor": peers})
    for peer in peers:
        if ip(peer["address"]) != peer["address"] or not peer.get("neighbor-afi-safi"):
            raise ConfigError("Expected a canonical Nexus neighbor and explicit family")
        validate_session(peer, local_as)
        config = peer["config"]
        if "ebgp-multihop-default" in config:
            raise ConfigError("Nexus multihop requires an explicit TTL")
        if (
            "update-source" in config
            and source_interface(config["update-source"]) != config["update-source"]
        ):
            raise ConfigError("Expected a canonical Nexus update source")
        for af in peer["neighbor-afi-safi"]:
            cfg = af["config"]
            if (
                af["profile"] != "nxos"
                or cfg.get("activate") is not True
                or ({"route-policy-in", "route-policy-out"} & cfg.keys())
            ):
                raise ConfigError("Expected Nexus unicast neighbor options")


def lines(row):
    if "router-id" in row:
        yield "  router-id " + row["router-id"]
    for af in row.get("afi-safi", []):
        yield "  address-family " + af["name"].replace("-", " ")
        for network in af.get("network", []):
            yield "   network " + network
    for peer in row.get("neighbor", []):
        cfg = peer["config"]
        yield "  neighbor " + peer["address"]
        yield f"   remote-as {cfg['remote-as']}"
        if "update-source" in cfg:
            yield "   update-source " + cfg["update-source"]
        yield from session_lines(cfg, "   ")
        for line in render_peer_families("nxos", peer):
            yield " " + line


def review(device, issues):
    ports = {
        p["name"].casefold(): p["config"].get("vrf")
        for p in device.get("interfaces", {}).get("interface", [])
    }
    for vrf in device.get("routing", {}).get("bgp", {}).get("vpn-instance", []):
        families = {af["name"] for af in vrf.get("afi-safi", [])}
        for peer in vrf.get("neighbor", []):
            if ":" in peer["address"] and not vrf.get("router-id"):
                issues.add("nxos-bgp-ipv6-vrf-router-id-review-required")
            if source := peer["config"].get("update-source"):
                if source.casefold() in ports and ports[source.casefold()] != vrf["vrf"]:
                    issues.add("nxos-bgp-neighbor-source-vrf-mismatch")
            if any(af["name"] not in families for af in peer["neighbor-afi-safi"]):
                issues.add("nxos-bgp-vrf-family-unconfirmed")
