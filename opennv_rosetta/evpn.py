"""Profile-bound BGP EVPN address families, separate from IP unicast."""

import re
from ipaddress import ip_address

from .model import ConfigError, ip

FLAT = {"iosxe", "eos"}
NESTED = {"nxos", "iosxr"}


def _header(platform):
    return "address-family evpn" if platform == "eos" else "address-family l2vpn evpn"


def _once(row, key, value=True):
    if key in row:
        raise ConfigError("Duplicate EVPN family or peer setting")
    row[key] = value


def _option(platform, row, cmd):
    if cmd == "activate" and platform in FLAT:
        _once(row, "activate")
    elif platform in {"iosxe", "nxos"} and (
        match := re.fullmatch(r"send-community (extended|both)", cmd)
    ):
        _once(row, "send-community", match[1])
    elif cmd == "route-reflector-client" and platform in {"iosxr", "nxos", "iosxe"}:
        _once(row, "route-reflector-client")
    elif (match := re.fullmatch(r"(route-map|route-policy) (\S+) (in|out)", cmd)) and (
        match[1] == ("route-policy" if platform == "iosxr" else "route-map")
    ):
        _once(row, match[1] + "-" + match[3], match[2])
    else:
        raise ConfigError("Unsupported EVPN peer option")


def consume(platform, state, statement):
    if platform not in FLAT | NESTED:
        return False
    parents, line = statement.parents, statement.command
    header = _header(platform)
    if len(parents) == 1 and line == header:
        _once(state, "global-family")
    elif platform in FLAT and len(parents) == 2 and parents[1] == header:
        match = re.fullmatch(r"neighbor (\S+) (.+)", line)
        if not match:
            raise ConfigError("Expected a named EVPN address-family peer")
        address = ip(match[1])
        row = state.setdefault("peers", {}).setdefault(address, {"address": address})
        _option(platform, row, match[2])
    elif (
        platform in NESTED
        and len(parents) in (2, 3)
        and (match := re.fullmatch(r"neighbor (\S+)(?: remote-as [0-9]+)?", parents[1]))
        and (line if len(parents) == 2 else parents[2]) == header
    ):
        address = ip(match[1])
        row = state.setdefault("peers", {}).setdefault(address, {"address": address})
        if len(parents) == 2:
            _once(row, "activate")
        else:
            _option(platform, row, line)
    else:
        return False
    return True


def data(platform, state):
    result = {"profile": platform}
    if state.get("global-family"):
        result["global-family"] = True
    if state.get("peers"):
        result["evpn-peer"] = list(state["peers"].values())
    return result


def validate(bgp):
    if "evpn" not in bgp:
        return
    family = bgp["evpn"]
    profile = family["profile"]
    peers = family.get("evpn-peer", [])
    if (
        family.get("global-family") is False
        or (profile in FLAT and not (peers and family.get("global-family")))
        or not (peers or family.get("global-family"))
    ):
        raise ConfigError("Missing EVPN address family or peer activation")
    sessions = {p["address"]: p["config"].get("remote-as") for p in bgp.get("neighbor", [])}
    for peer in peers:
        address = peer["address"]
        host = ip_address(ip(address))
        if str(host) != address or host.is_multicast or host.is_unspecified or host.is_loopback:
            raise ConfigError("Expected a unicast EVPN endpoint")
        if profile in NESTED and not sessions.get(address):
            raise ConfigError("Missing nested EVPN peer session")
        if not peer.get("activate"):
            raise ConfigError("An EVPN peer requires explicit activation")
        if "send-community" in peer and profile not in {"iosxe", "nxos"}:
            raise ConfigError("Unsupported EVPN community scope")
        if "route-reflector-client" in peer and (
            not peer["route-reflector-client"]
            or profile == "eos"
            or sessions.get(address) != bgp["config"]["local-as"]
        ):
            raise ConfigError("EVPN reflection requires a supported internal peer")
        invalid = "route-map" if profile == "iosxr" else "route-policy"
        if any(key.startswith(invalid + "-") for key in peer):
            raise ConfigError("EVPN policy requires the native policy type")


def _options(peer, lead):
    if community := peer.get("send-community"):
        yield lead + "send-community " + community
    if peer.get("route-reflector-client"):
        yield lead + "route-reflector-client"
    for kind in ("route-policy", "route-map"):
        for direction in ("in", "out"):
            if name := peer.get(f"{kind}-{direction}"):
                yield f"{lead}{kind} {name} {direction}"


def peer_lines(profile, peer):
    yield "  " + _header(profile)
    yield from _options(peer, "   ")


def global_lines(profile, family):
    if not family.get("global-family"):
        return
    yield " " + _header(profile)
    if profile in FLAT:
        for peer in family["evpn-peer"]:
            lead = f"  neighbor {peer['address']} "
            yield lead + "activate"
            yield from _options(peer, lead)
        if profile == "iosxe":
            yield " exit-address-family"
