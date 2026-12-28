"""Typed subset of Nexus 9000 segment-routing configuration."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError

PROFILES = {"nxos"}
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}")
NUM = r"[0-9]+"


def _bad():
    raise ConfigError("Invalid or unsupported Nexus segment-routing configuration")


def _check(ok):
    if not ok:
        _bad()


def _int(v, lo, hi):
    _check(type(v) is int and lo <= v <= hi)


def _addr(v, version=4):
    try:
        a = ipaddress.ip_address(v)
    except (ValueError, TypeError):
        _bad()
    _check(
        (version is None or a.version == version)
        and not (a.is_unspecified or a.is_multicast or a.is_loopback or a.is_link_local)
        and str(a) == v
    )
    return str(a)


def _name(v):
    _check(isinstance(v, str) and NAME.fullmatch(v))


def validate(d):
    _check(
        isinstance(d, dict)
        and d.get("profile") == "nxos"
        and set(d)
        <= {
            "profile",
            "srgb",
            "locator",
            "pcc",
            "pce",
            "policy",
            "sr-mpls-enabled",
            "te-source",
            "dynamic-policy",
        }
        and len(d) > 1
    )
    if "sr-mpls-enabled" in d:
        _check(d["sr-mpls-enabled"] is True)
    if "te-source" in d:
        _addr(d["te-source"])
    if "srgb" in d:
        _check(isinstance(d["srgb"], dict) and set(d["srgb"]) == {"start", "end"})
        _int(d["srgb"]["start"], 16000, 471804)
        _int(d["srgb"]["end"], 16000, 471804)
        _check(d["srgb"]["start"] <= d["srgb"]["end"])
    locs = set()
    for x in d.get("locator", []):
        _check(isinstance(x, dict) and set(x) == {"name", "prefix"})
        _name(x["name"])
        _check(x["name"] not in locs)
        locs.add(x["name"])
        try:
            net = ipaddress.IPv6Network(x["prefix"], strict=True)
        except (ValueError, TypeError):
            _bad()
        _check(32 <= net.prefixlen <= 96 and str(net) == x["prefix"])
    if "pcc" in d:
        _check(isinstance(d["pcc"], dict) and set(d["pcc"]) == {"source"})
        _addr(d["pcc"]["source"])
    pcs = set()
    for x in d.get("pce", []):
        _check(
            isinstance(x, dict)
            and set(x) <= {"address", "precedence", "scope"}
            and {"address", "precedence"} <= set(x)
        )
        a = _addr(x["address"])
        _int(x["precedence"], 1, 255)
        _check(x.get("scope", "te") in ("te", "pcc"))
        _check(
            x["precedence"] not in pcs and a not in {r["address"] for r in d["pce"] if r is not x}
        )
        pcs.add(x["precedence"])
    dkeys = set()
    dcolors = set()
    for x in d.get("dynamic-policy", []):
        _check(isinstance(x, dict) and set(x) == {"color", "preference", "path-computation"})
        _int(x["color"], 0, 4294967295)
        _int(x["preference"], 1, 65535)
        _check(x["path-computation"] == "pcep")
        _check((x["color"], x["preference"]) not in dkeys and x["color"] not in dcolors)
        dkeys.add((x["color"], x["preference"]))
        dcolors.add(x["color"])
    keys = set()
    policy_names = set()
    for x in d.get("policy", []):
        _check(
            isinstance(x, dict)
            and set(x) == {"name", "color", "endpoint", "preference", "segment-list", "segments"}
        )
        _name(x["name"])
        _check(x["name"] not in policy_names)
        policy_names.add(x["name"])
        _int(x["color"], 0, 4294967295)
        _addr(x["endpoint"], version=None)
        _int(x["preference"], 1, 65535)
        _name(x["segment-list"])
        _check((x["color"], x["endpoint"]) not in keys)
        keys.add((x["color"], x["endpoint"]))
        _check(
            isinstance(x["segments"], list)
            and 1 <= len(x["segments"]) <= 16
            and all(type(s) is int and 16 <= s <= 1048575 for s in x["segments"])
            and len(set(x["segments"])) == len(x["segments"])
        )
    _check(not d.get("pce") or "pcc" in d)


def validate_device(device):
    data = device.get("nxos-segment", {})
    _check(
        not (
            data.get("locator")
            and (
                data.get("sr-mpls-enabled")
                or data.get("srgb")
                or data.get("pcc")
                or data.get("pce")
                or data.get("policy")
                or data.get("dynamic-policy")
                or data.get("te-source")
            )
        )
    )


def _children(node, allowed):
    _check(bool(node["children"]))
    for child in node["children"]:
        _check(allowed(child["command"]))


def _leaf(node):
    _check(not node["children"])


def _validate_sr_tree(root):
    def mpls(node):
        _children(node, lambda c: re.fullmatch(r"global-block \d+ \d+", c) is not None)

    def locator(node):
        _children(node, lambda c: re.fullmatch(r"prefix \S+", c) is not None)
        _leaf(node["children"][0])

    def srv6(node):
        _children(node, lambda c: c == "locators")
        locators = node["children"][0]
        _children(locators, lambda c: re.fullmatch(r"locator \S+", c) is not None)
        for item in locators["children"]:
            locator(item)

    def explicit(node):
        _children(node, lambda c: re.fullmatch(r"index \d+ mpls label \d+", c) is not None)
        for item in node["children"]:
            _leaf(item)

    def preference(node, allow_dynamic):
        _children(
            node,
            lambda c: c == "dynamic" or re.fullmatch(r"explicit segment-list \S+", c) is not None,
        )
        for item in node["children"]:
            if item["command"] == "dynamic":
                _check(allow_dynamic)
                _check(
                    not item["children"] or all(c["command"] == "pcep" for c in item["children"])
                )
                for child in item["children"]:
                    _leaf(child)
            else:
                explicit(item)

    def candidate(node, allow_dynamic):
        _children(node, lambda c: re.fullmatch(r"preference \d+", c) is not None)
        for item in node["children"]:
            preference(item, allow_dynamic)

    def policy(node):
        commands = [child["command"] for child in node["children"]]
        _check(any(re.fullmatch(r"color \d+ endpoint \S+", c) for c in commands))
        _check(any(c == "candidate-paths" for c in commands))
        for item in node["children"]:
            if re.fullmatch(r"color \d+ endpoint \S+", item["command"]):
                _leaf(item)
            elif item["command"] == "candidate-paths":
                candidate(item, False)
            else:
                _bad()

    def pcc(node):
        _children(
            node,
            lambda c: (
                re.fullmatch(r"source-address ipv4 \S+", c) is not None
                or re.fullmatch(r"pce-address ipv4 \S+ precedence \d+", c) is not None
            ),
        )
        _check(any(c["command"].startswith("source-address ipv4 ") for c in node["children"]))
        for child in node["children"]:
            _leaf(child)

    def odn(node):
        _children(node, lambda c: c == "candidate-paths")
        candidate_node = node["children"][0]
        _children(candidate_node, lambda c: re.fullmatch(r"preference \d+", c) is not None)
        for pref in candidate_node["children"]:
            _children(pref, lambda c: c == "dynamic")
            dynamic = pref["children"][0]
            _children(dynamic, lambda c: c == "pcep")
            for child in dynamic["children"]:
                _leaf(child)

    _children(
        root,
        lambda c: c in {"mpls", "srv6", "traffic-engineering"},
    )
    for item in root["children"]:
        if item["command"] == "mpls":
            mpls(item)
        elif item["command"] == "srv6":
            srv6(item)
        else:
            te = item
            _children(
                te,
                lambda c: (
                    c == "pcc"
                    or re.fullmatch(r"pce-address ipv4 \S+ precedence \d+", c) is not None
                    or re.fullmatch(r"encapsulation mpls source ipv4 \S+", c) is not None
                    or re.fullmatch(r"policy \S+", c) is not None
                    or re.fullmatch(r"on-demand color \d+", c) is not None
                ),
            )
            for child in te["children"]:
                command = child["command"]
                if command == "pcc":
                    pcc(child)
                elif re.fullmatch(r"policy \S+", command):
                    policy(child)
                elif re.fullmatch(r"on-demand color \d+", command):
                    odn(child)
                else:
                    _leaf(child)


def _prepare(statements):
    roots = []
    stack = []
    for statement in statements:
        while stack and tuple(node["command"] for node in stack) != statement.parents:
            stack.pop()
        node = {"command": statement.command, "children": []}
        if stack:
            stack[-1]["children"].append(node)
        else:
            roots.append(node)
        stack.append(node)
    for root in roots:
        if root["command"] == "segment-routing":
            _validate_sr_tree(root)


class Projection:
    def prepare(self, statements):
        _prepare(statements)

    def __init__(self, profile):
        _check(profile == "nxos")
        self.config = {"profile": profile}
        self.ctx = ()
        self.policy = None

    def consume(self, s):
        p, c = s.parents, s.command
        if not p and c == "feature mpls segment-routing":
            _check("sr-mpls-enabled" not in self.config)
            self.config["sr-mpls-enabled"] = True
            return True
        if not p and c == "segment-routing":
            self.ctx = ("sr",)
            return True
        if p == ("segment-routing",) and c == "mpls":
            self.ctx = ("mpls",)
            return True
        if p == ("segment-routing",) and c == "srv6":
            self.ctx = ("srv6",)
            return True
        if p == ("segment-routing", "mpls") and (m := re.fullmatch(r"global-block (\d+) (\d+)", c)):
            _check("srgb" not in self.config)
            self.config["srgb"] = {"start": int(m[1]), "end": int(m[2])}
            return True
        if p == ("segment-routing",) and c == "traffic-engineering":
            self.ctx = ("te",)
            return True
        if p == ("segment-routing", "srv6") and c == "locators":
            self.ctx = ("locators",)
            return True
        if p == ("segment-routing", "srv6", "locators") and (
            m := re.fullmatch(r"locator (\S+)", c)
        ):
            self.config.setdefault("locator", []).append({"name": m[1]})
            self.ctx = ("locator", m[1])
            return True
        if (
            self.ctx
            and self.ctx[0] == "locator"
            and p == ("segment-routing", "srv6", "locators", f"locator {self.ctx[1]}")
        ):
            m = re.fullmatch(r"prefix (\S+)", c)
            _check(m)
            row = next(x for x in self.config["locator"] if x["name"] == self.ctx[1])
            _check("prefix" not in row)
            row["prefix"] = m[1]
            return True
        if p == ("segment-routing", "traffic-engineering") and (
            m := re.fullmatch(r"encapsulation mpls source ipv4 (\S+)", c)
        ):
            _check("te-source" not in self.config)
            self.config["te-source"] = m[1]
            return True
        if p == ("segment-routing", "traffic-engineering") and c == "pcc":
            self.ctx = ("pcc",)
            return True
        if p == ("segment-routing", "traffic-engineering", "pcc") and (
            m := re.fullmatch(r"source-address ipv4 (\S+)", c)
        ):
            _check("pcc" not in self.config)
            self.config["pcc"] = {"source": m[1]}
            return True
        if p == ("segment-routing", "traffic-engineering") and (
            m := re.fullmatch(r"pce-address ipv4 (\S+) precedence (\d+)", c)
        ):
            self.config.setdefault("pce", []).append(
                {"address": m[1], "precedence": int(m[2]), "scope": "te"}
            )
            return True
        if p == ("segment-routing", "traffic-engineering", "pcc") and (
            m := re.fullmatch(r"pce-address ipv4 (\S+) precedence (\d+)", c)
        ):
            self.config.setdefault("pce", []).append(
                {"address": m[1], "precedence": int(m[2]), "scope": "pcc"}
            )
            return True
        if p == ("segment-routing", "traffic-engineering") and (
            m := re.fullmatch(r"on-demand color (\d+)", c)
        ):
            self._odn = {"color": int(m[1])}
            self.ctx = ("odn", m[1])
            self.config.setdefault("dynamic-policy", []).append(self._odn)
            return True
        if p == ("segment-routing", "traffic-engineering") and (
            m := re.fullmatch(r"policy (\S+)", c)
        ):
            self.policy = {"name": m[1]}
            self.config.setdefault("policy", []).append(self.policy)
            self.ctx = ("policy", m[1])
            return True
        if getattr(self, "_odn", None) is not None:
            odn_parent = (
                "segment-routing",
                "traffic-engineering",
                f"on-demand color {self._odn['color']}",
            )
            if p == odn_parent and c == "candidate-paths":
                return True
            if p == odn_parent + ("candidate-paths",) and (
                m := re.fullmatch(r"preference (\d+)", c)
            ):
                _check("preference" not in self._odn)
                self._odn["preference"] = int(m[1])
                self.ctx = ("odn-pref", str(self._odn["color"]))
                return True
            if (
                self.ctx[0] == "odn-pref"
                and p
                == odn_parent + ("candidate-paths", f"preference {self._odn.get('preference')}")
                and c == "dynamic"
            ):
                self.ctx = ("odn-dyn", self.ctx[1])
                return True
            if (
                self.ctx[0] == "odn-dyn"
                and p
                == odn_parent
                + ("candidate-paths", f"preference {self._odn.get('preference')}", "dynamic")
                and c == "pcep"
            ):
                _check("path-computation" not in self._odn)
                self._odn["path-computation"] = "pcep"
                return True
        if self.policy:
            if p == (
                "segment-routing",
                "traffic-engineering",
                f"policy {self.policy['name']}",
            ) and (m := re.fullmatch(r"color (\d+) endpoint (\S+)", c)):
                _check("color" not in self.policy)
                self.policy.update(color=int(m[1]), endpoint=m[2])
                return True
            if (
                p == ("segment-routing", "traffic-engineering", f"policy {self.policy['name']}")
                and c == "candidate-paths"
            ):
                return True
            policy_parent = (
                "segment-routing",
                "traffic-engineering",
                f"policy {self.policy['name']}",
            )
            if p == policy_parent + ("candidate-paths",) and (
                m := re.fullmatch(r"preference (\d+)", c)
            ):
                _check("preference" not in self.policy)
                self.policy["preference"] = int(m[1])
                self.ctx = ("pref", self.policy["name"])
                return True
            if (
                self.ctx[0] == "pref"
                and p
                == policy_parent
                + ("candidate-paths", f"preference {self.policy.get('preference')}")
                and (m := re.fullmatch(r"explicit segment-list (\S+)", c))
            ):
                _name(m[1])
                _check("segment-list" not in self.policy)
                self.policy["segment-list"] = m[1]
                self.ctx = ("explicit", self.policy["name"])
                return True
            if (
                self.ctx[0] == "explicit"
                and p
                == (
                    "segment-routing",
                    "traffic-engineering",
                    f"policy {self.policy['name']}",
                    "candidate-paths",
                    f"preference {self.policy.get('preference')}",
                    f"explicit segment-list {self.policy.get('segment-list')}",
                )
                and (m := re.fullmatch(r"index (\d+) mpls label (\d+)", c))
            ):
                _check(int(m[1]) == len(self.policy.setdefault("segments", [])) + 1)
                self.policy["segments"].append(int(m[2]))
                return True
        return False

    def data(self):
        if len(self.config) == 1:
            return None
        validate(self.config)
        return self.config


def render(profile, d):
    _check(profile == "nxos")
    validate(d)
    out = []
    if d.get("sr-mpls-enabled"):
        out.append("feature mpls segment-routing")
    if "srgb" in d:
        out += [
            "segment-routing",
            " mpls",
            f"  global-block {d['srgb']['start']} {d['srgb']['end']}",
            " !",
        ]
    if "locator" in d:
        out += ["segment-routing", " srv6", "  locators"]
        for x in d["locator"]:
            out += [f"   locator {x['name']}", f"    prefix {x['prefix']}", "   !"]
        out += ["  !", " !"]
    if "pcc" in d or "pce" in d or "policy" in d or "dynamic-policy" in d or "te-source" in d:
        out += ["segment-routing", " traffic-engineering"]
        if "te-source" in d:
            out.append(f"  encapsulation mpls source ipv4 {d['te-source']}")
        pcc_peers = [x for x in d.get("pce", []) if x.get("scope") == "pcc"]
        if "pcc" in d or pcc_peers:
            out.append("  pcc")
            if "pcc" in d:
                out.append(f"   source-address ipv4 {d['pcc']['source']}")
            out.extend(
                f"   pce-address ipv4 {x['address']} precedence {x['precedence']}"
                for x in pcc_peers
            )
            out.append("  !")
        for x in d.get("pce", []):
            if x.get("scope", "te") == "te":
                out.append(f"  pce-address ipv4 {x['address']} precedence {x['precedence']}")
        for x in d.get("dynamic-policy", []):
            out += [
                f"  on-demand color {x['color']}",
                "   candidate-paths",
                f"    preference {x['preference']}",
                "     dynamic",
                "      pcep",
                "     !",
                "    !",
                "   !",
            ]
        for x in d.get("policy", []):
            out += [
                f"  policy {x['name']}",
                f"   color {x['color']} endpoint {x['endpoint']}",
                "   candidate-paths",
                f"    preference {x['preference']}",
                f"     explicit segment-list {x['segment-list']}",
            ]
            out += [f"      index {i} mpls label {s}" for i, s in enumerate(x["segments"], 1)]
            out += ["     !", "    !", "   !"]
        out.append(" !")
    return "".join(x + "\n" for x in out)
