"""Preserve native BGP group definitions and references without flattening inheritance."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import bgp_controls
from .model import ConfigError, ip, text_value

KINDS = {
    "ios": {"peer-group"},
    "iosxe": {"peer-group", "peer-session", "peer-policy"},
    "eos": {"peer-group"},
    "nxos": {"peer"},
    "iosxr": {"session-group", "neighbor-group"},
    "vyos": {"peer-group"},
}
BLOCKS = {
    "iosxe": {"template peer-policy": "peer-policy", "template peer-session": "peer-session"},
    "nxos": {"template peer": "peer"},
    "iosxr": {"session-group": "session-group", "neighbor-group": "neighbor-group"},
}
GROUP_CLI = {"ios": "peer-group", "iosxe": "peer-group", "eos": "peer group"}


def _require(condition):
    if not condition:
        raise ConfigError("Invalid, unresolved or unsupported BGP template")


def _add(config, items):
    _require(not set(config).intersection(items))
    config.update(items)


def _name(token):
    _require(isinstance(token, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,62}", token))
    return token


def _asn(value):
    _require(re.fullmatch("[1-9][0-9]{0,9}", value))
    return int(value)


def _reference(project, addr, kind, name):
    cfg = project.peers.setdefault(ip(addr), {})
    _add(cfg, {"inherit-session": {"kind": kind, "name": _name(name)}})
    return True


def _options(config, kind, command):
    if kind == "peer-policy":
        if m := re.fullmatch(r"route-map (\S+) (in|out)", command):
            _add(config, {"route-map-" + m[2]: _name(m[1])})
        elif m := re.fullmatch(r"inherit peer-policy (\S+) ([1-9][0-9]{0,4})", command):
            _add(config, {"parent-policy": _name(m[1]), "sequence": int(m[2])})
        else:
            _require(False)
    elif m := re.fullmatch("remote-as ([0-9]+)", command):
        _add(config, {"remote-as": _asn(m[1])})
    elif m := re.fullmatch(r"update-source (\S+)", command):
        _add(config, {"update-source": m[1]})
    elif m := re.fullmatch(r"description (.+)", command):
        _add(config, {"description": text_value(m[1])})
    elif m := re.fullmatch(r"timers ([0-9]{1,5}) ([0-9]{1,5})", command):
        _add(config, {"keepalive": int(m[1]), "hold-time": int(m[2])})
    elif kind == "neighbor-group" and (
        m := re.fullmatch("address-family (ipv[46]) unicast", command)
    ):
        _add(config, {"address-family": m[1] + "-unicast"})
    else:
        _require(False)
    return True


def _block(profile, command):
    for header, kind in BLOCKS.get(profile, {}).items():
        if m := re.fullmatch(header + r" (\S+)", command):
            return kind, _name(m[1])
    return None


@dataclass
class Templates:
    rows: dict = field(default_factory=dict)
    opened: tuple | None = None

    def define(self, kind, name):
        key = (kind, _name(name))
        _require(key not in self.rows)
        self.rows[key] = {"kind": kind, "name": name, "config": {}}
        return True

    def data(self, platform):
        return {"profile": platform, "definition": list(self.rows.values())}

    def cli(self, project, stmt):
        os = project.platform
        parents = stmt.parents
        line = stmt.command
        if self.opened and parents != self.opened[0] + (self.opened[1],):
            prefix, _, kind = self.opened
            self.opened = None
            if parents == prefix and line == "exit-" + kind:
                return True
        if not parents or not re.fullmatch("router bgp [0-9]+", parents[0]) or os not in KINDS:
            return False
        if len(parents) == 1:
            if key := _block(os, line):
                if os == "iosxe":
                    self.opened = parents, line, key[0]
                return self.define(*key)
            if os in GROUP_CLI:
                if m := re.fullmatch(r"neighbor (\S+) " + GROUP_CLI[os], line):
                    return self.define("peer-group", m[1])
                if m := re.fullmatch(r"neighbor (\S+) " + GROUP_CLI[os] + r" (\S+)", line):
                    return _reference(project, m[1], "peer-group", m[2])
                if os == "iosxe" and (
                    m := re.fullmatch(r"neighbor (\S+) inherit peer-session (\S+)", line)
                ):
                    return _reference(project, m[1], "peer-session", m[2])
                if m := re.fullmatch(r"neighbor (\S+) (.+)", line):
                    row = self.rows.get(("peer-group", m[1]))
                    if row:
                        if os == "eos" and (selection := bgp_controls.eos_communities(m[2])):
                            _add(row["config"], selection)
                            return True
                        return _options(row["config"], "peer-group", m[2])
        if len(parents) == 2:
            if key := _block(os, parents[1]):
                _require(key in self.rows)
                return _options(self.rows[key]["config"], key[0], line)
            if m := re.fullmatch(r"neighbor (\S+)", parents[1]):
                if os == "nxos" and (binding := re.fullmatch(r"inherit peer (\S+)", line)):
                    return _reference(project, m[1], "peer", binding[1])
                if os == "iosxr" and (
                    binding := re.fullmatch(r"use (neighbor-group|session-group) (\S+)", line)
                ):
                    return _reference(project, m[1], binding[1], binding[2])
        return False

    def vyos(self, project, fields):
        match fields:
            case ("set", "protocols", "bgp", "peer-group", name):
                return self.define("peer-group", name)
            case ("set", "protocols", "bgp", "peer-group", name, "remote-as", asn):
                key = ("peer-group", name)
                if key not in self.rows:
                    self.define(*key)
                _add(self.rows[key]["config"], {"remote-as": _asn(asn)})
                return True
            case ("set", "protocols", "bgp", "neighbor", addr, "peer-group", name):
                return _reference(project, addr, "peer-group", name)
        return False


def validate(bgp):
    templates = bgp.get("peer-templates", {})
    profile = templates.get("profile")
    rows = templates.get("definition", [])
    if "peer-templates" in bgp:
        _require(rows and profile in KINDS)
    defined = {}
    depths = {}
    for row in rows:
        kind, name, cfg = row["kind"], _name(row["name"]), row.get("config", {})
        _require(kind in KINDS[profile] and cfg and (kind, name) not in defined)
        if kind == "peer-policy":
            _require(not set(cfg) - {"parent-policy", "sequence", "route-map-in", "route-map-out"})
            _require(("parent-policy" in cfg) == ("sequence" in cfg))
            for k in ("route-map-in", "route-map-out"):
                if k in cfg:
                    _name(cfg[k])
            depth = 0
            if "parent-policy" in cfg:
                parent = cfg["parent-policy"]
                _require(parent in depths)
                depth = 1 + depths[parent]
                _require(depth <= 8)
            depths[name] = depth
        else:
            _require("remote-as" in cfg)
            allowed = {"remote-as"}
            if profile != "vyos":
                allowed.update({"description", "update-source", "keepalive", "hold-time"})
            if profile == "eos" and kind == "peer-group" and "eos-send-community" in cfg:
                allowed.add("eos-send-community")
                bgp_controls.validate_eos_communities(cfg["eos-send-community"])
            if kind == "neighbor-group":
                allowed.add("address-family")
            _require(not set(cfg) - allowed)
            _require(("keepalive" in cfg) == ("hold-time" in cfg))
            if "description" in cfg:
                text_value(cfg["description"])
        defined[kind, name] = cfg
    sessions = {}
    for row in bgp.get("neighbor", []):
        cfg = row.get("config", {})
        if "inherit-session" not in cfg:
            continue
        binding = cfg["inherit-session"]
        kind = binding["kind"]
        _require(kind != "peer-policy" and (kind, binding["name"]) in defined)
        _require(set(cfg) == {"inherit-session"} and "neighbor-afi-safi" not in row)
        sessions[row["address"]] = kind
    for family in bgp.get("afi-safi", []):
        if "eos-activate-peer-group" in family:
            groups = family["eos-activate-peer-group"]
            _require(profile == "eos" and family["name"] in bgp_controls.FAMILIES and groups)
            _require(len(groups) == len(set(groups)))
            for group in groups:
                _require(bgp_controls.group_name(group) and ("peer-group", group) in defined)
        for peer in family.get("peer", []):
            cfg = peer.get("config", {})
            if "inherit-policy" in cfg:
                _require(profile == "iosxe" and cfg["inherit-policy"] in depths)
                _require(sessions.get(peer["address"]) != "peer-group")
                _require(not ({"route-map-in", "route-map-out"} & set(cfg)))
            if peer["address"] in sessions:
                _require(set(cfg) <= {"activate", "inherit-policy"})


def _body(kind, cfg):
    if kind == "peer-policy":
        if "parent-policy" in cfg:
            yield f"inherit peer-policy {cfg['parent-policy']} {cfg['sequence']}"
        for direction in ("in", "out"):
            if name := cfg.get("route-map-" + direction):
                yield f"route-map {name} {direction}"
        return
    yield f"remote-as {cfg['remote-as']}"
    for field_name in ("description", "update-source"):
        if field_name in cfg:
            yield f"{field_name} {cfg[field_name]}"
    if "keepalive" in cfg:
        yield f"timers {cfg['keepalive']} {cfg['hold-time']}"
    if "eos-send-community" in cfg:
        yield bgp_controls.eos_community_line(cfg["eos-send-community"])
    if "address-family" in cfg:
        yield "address-family " + cfg["address-family"].replace("-", " ")


def render(os, bgp):
    for row in bgp.get("peer-templates", {}).get("definition", []):
        kind, name, cfg = row["kind"], row["name"], row["config"]
        if os == "vyos":
            start = "set protocols bgp peer-group " + name
            yield start
            yield start + " remote-as " + str(cfg["remote-as"])
        elif kind == "peer-group":
            prefix = " neighbor " + name + " "
            yield prefix + GROUP_CLI[os]
            for option in _body(kind, cfg):
                yield prefix + option
        else:
            header = next(h for h, k in BLOCKS[os].items() if k == kind)
            yield f" {header} {name}"
            for option in _body(kind, cfg):
                yield "  " + option
            if os == "iosxe":
                yield " exit-" + kind


def binding_lines(os, address, binding):
    kind, name = binding["kind"], binding["name"]
    if os == "vyos":
        return [f"set protocols bgp neighbor {address} peer-group {name}"]
    neighbor = " neighbor " + address
    if os == "iosxr":
        return [neighbor, f"  use {kind} {name}"]
    if os == "nxos":
        return [neighbor, "  inherit peer " + name]
    marker = GROUP_CLI[os] if kind == "peer-group" else "inherit peer-session"
    return [f"{neighbor} {marker} {name}"]
