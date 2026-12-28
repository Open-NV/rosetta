"""Bounded IOS XR LPTS and Arista EOS CoPP class rate projection."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"iosxr", "eos"}
NODE = re.compile(r"(?:0|[1-9][0-9]*)/(?:[0-9]+|RP[0-9]+)/CPU[0-9]+")
CLASS = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,62}")
XR_FLOWS = {
    "bgp-default",
    "fragment",
    "icmp-default",
    "isis-default",
    "ldp-udp",
    "ospf-mc-default",
    "ospf-uc-default",
    "raw-default",
    "rsvp-default",
    "tcp-default",
    "udp-default",
    "hsrp",
    "vrrp",
}
XR_ALIASES = {
    "bgp default": "bgp-default",
    "isis default": "isis-default",
    "ospf unicast default": "ospf-uc-default",
    "ospf multicast default": "ospf-mc-default",
    "udp default": "udp-default",
}
XR_RENDER = {value: key for key, value in XR_ALIASES.items()}


def _fail(message="Invalid or unsupported control-plane rate"):
    raise ConfigError(message)


def _rate(value, low=0, high=50000):
    if type(value) is not int or not low <= value <= high:
        _fail("Control-plane packet rate outside documented range")


def _flow(value):
    if not isinstance(value, str):
        _fail("Invalid IOS XR LPTS flow")
    normalized = XR_ALIASES.get(value, value)
    if normalized not in XR_FLOWS:
        _fail("Unsupported IOS XR LPTS flow type")
    return normalized


def _node(value):
    if not isinstance(value, str) or not NODE.fullmatch(value):
        _fail("Invalid IOS XR LPTS node location")
    return value


def _class(value):
    if not isinstance(value, str) or not CLASS.fullmatch(value):
        _fail("Invalid EOS CoPP class name")
    return value


class Projection:
    def __init__(self, profile):
        if profile not in PROFILES:
            _fail("Control-plane rates require IOS XR or EOS")
        self.profile = profile
        self.xr = {}
        self.eos = {}
        self.xr_scope = None
        self.pending = set()
        self.eos_policy = False
        self.eos_class = None

    def consume(self, stmt):
        parents, line = stmt.parents, stmt.command
        if self.profile == "iosxr":
            return self._consume_xr(parents, line)
        return self._consume_eos(parents, line)

    def _consume_xr(self, parents, line):
        if not parents:
            if line.startswith("lpts pifib hardware police"):
                match = re.fullmatch(
                    r"lpts pifib hardware police(?: location (\S+))?"
                    r"(?: flow (.+) rate (0|[1-9][0-9]{0,4}))?",
                    line,
                )
                if not match:
                    _fail("Malformed IOS XR LPTS policer command")
                location, flow_text, rate = match.groups()
                self.xr_scope = _node(location) if location else "global"
                if flow_text is None:
                    if self.xr_scope in self.pending:
                        _fail("Repeated empty LPTS scope")
                    self.pending.add(self.xr_scope)
                if flow_text is not None:
                    self._xr_rate(flow_text, int(rate))
                return True
            return False
        if parents == ("lpts pifib hardware police",) or (
            len(parents) == 1 and parents[0].startswith("lpts pifib hardware police location ")
        ):
            header = parents[0]
            if header == "lpts pifib hardware police":
                scope = "global"
            elif found := re.fullmatch(r"lpts pifib hardware police location (\S+)", header):
                scope = _node(found[1])
            else:
                _fail("Malformed IOS XR LPTS policer scope")
            if m := re.fullmatch(r"flow (.+) rate (0|[1-9][0-9]{0,4})", line):
                self.pending.discard(scope)
                self._xr_rate(m[1], int(m[2]), scope)
                self.xr_scope = scope
                return True
            if line.startswith("flow "):
                _fail("Malformed IOS XR LPTS flow rate")
        return False

    def _xr_rate(self, flow_text, rate, scope=None):
        scope = scope or self.xr_scope or "global"
        flow = _flow(flow_text)
        _rate(rate)
        key = (scope, flow)
        if key in self.xr:
            _fail("Duplicate IOS XR LPTS flow in scope")
        self.xr[key] = rate

    def _consume_eos(self, parents, line):
        if not parents:
            if line.startswith("policy-map type copp"):
                if line != "policy-map type copp copp-system-policy":
                    _fail("EOS CoPP only supports copp-system-policy")
                if self.eos_policy:
                    _fail("Duplicate EOS CoPP policy")
                self.eos_policy = True
                self.eos_class = None
                return True
            return False
        if not self.eos_policy:
            return False
        policy = "policy-map type copp copp-system-policy"
        if parents == (policy,):
            if m := re.fullmatch(r"class (\S+)", line):
                name = _class(m[1])
                if name in self.eos:
                    _fail("Duplicate EOS CoPP class")
                self.eos[name] = {}
                self.eos_class = name
                return True
            if line.startswith("class "):
                _fail("Malformed EOS CoPP class")
            return False
        if self.eos_class is not None and parents == (policy, f"class {self.eos_class}"):
            m = re.fullmatch(r"(bandwidth|shape) pps ([1-9][0-9]{0,5})", line)
            if m:
                key, value = m[1], int(m[2])
                _rate(value, 1, 100000)
                if key in self.eos[self.eos_class]:
                    _fail("Repeated EOS CoPP rate")
                self.eos[self.eos_class][key] = value
                return True
            if line.startswith(("bandwidth ", "shape ")):
                _fail("Unsupported EOS CoPP rate form")
        return False

    def data(self):
        if self.pending or (self.eos_policy and not self.eos):
            _fail("Missing control-plane rates")
        if self.profile == "iosxr" and not self.xr or self.profile == "eos" and not self.eos:
            return None
        if self.profile == "iosxr":
            data = {
                "profile": "iosxr",
                "iosxr-lpts-flow": [
                    {"scope": scope, "flow": flow, "rate-pps": rate}
                    for (scope, flow), rate in sorted(self.xr.items())
                ],
            }
        else:
            data = {
                "profile": "eos",
                "eos-copp-class": [{"name": name, **self.eos[name]} for name in sorted(self.eos)],
            }
        validate(data)
        return data


def validate(data):
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("profile"), str)
        or data.get("profile") not in PROFILES
    ):
        _fail("Invalid control-plane rate profile")
    profile = data["profile"]
    if profile == "iosxr":
        if set(data) != {"profile", "iosxr-lpts-flow"}:
            _fail("Invalid IOS XR LPTS payload")
        rows = data["iosxr-lpts-flow"]
        if not isinstance(rows, list) or not rows:
            _fail("IOS XR LPTS requires flow rates")
        seen = set()
        for row in rows:
            if not isinstance(row, dict) or set(row) != {"scope", "flow", "rate-pps"}:
                _fail("Invalid IOS XR LPTS flow row")
            scope = row["scope"]
            if scope != "global":
                _node(scope)
            flow = _flow(row["flow"])
            if flow != row["flow"]:
                _fail("Expected a canonical LPTS flow")
            _rate(row["rate-pps"])
            key = (scope, flow)
            if key in seen:
                _fail("Duplicate IOS XR LPTS scope and flow")
            seen.add(key)
    else:
        if set(data) != {"profile", "eos-copp-class"}:
            _fail("Invalid EOS CoPP payload")
        rows = data["eos-copp-class"]
        if not isinstance(rows, list) or not rows:
            _fail("EOS CoPP requires named class rates")
        seen = set()
        for row in rows:
            if not isinstance(row, dict) or set(row) - {"name", "bandwidth", "shape"}:
                _fail("Invalid EOS CoPP class row")
            name = _class(row.get("name"))
            if name in seen:
                _fail("Duplicate EOS CoPP class")
            seen.add(name)
            if len(row) == 1:
                _fail("EOS CoPP class requires a bandwidth or shape rate")
            for key in ("bandwidth", "shape"):
                if key in row:
                    _rate(row[key], 1, 100000)
            if "bandwidth" in row and "shape" in row and row["bandwidth"] > row["shape"]:
                _fail("EOS CoPP minimum rate exceeds maximum rate")


def render(profile, data):
    validate(data)
    if profile != data["profile"]:
        _fail("Control-plane rate settings cannot change profiles")
    lines = []
    if profile == "iosxr":
        scopes = {}
        for row in data["iosxr-lpts-flow"]:
            scopes.setdefault(row["scope"], []).append(row)
        for scope in sorted(scopes):
            header = "lpts pifib hardware police"
            if scope != "global":
                header += " location " + scope
            lines.append(header)
            for row in sorted(scopes[scope], key=lambda item: item["flow"]):
                flow = XR_RENDER.get(row["flow"], row["flow"])
                lines.append(f" flow {flow} rate {row['rate-pps']}")
    else:
        lines.append("policy-map type copp copp-system-policy")
        for row in sorted(data["eos-copp-class"], key=lambda item: item["name"]):
            lines.append(" class " + row["name"])
            for key in ("bandwidth", "shape"):
                if key in row:
                    lines.append(f"  {key} pps {row[key]}")
    return "\n".join(lines) + "\n"


def review(data):
    validate(data)
    if data["profile"] == "iosxr":
        return {"iosxr-lpts-flow-rate-platform-scale-review-required"}
    return {"eos-copp-class-and-asic-rate-review-required"}
