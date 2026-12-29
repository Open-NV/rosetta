"""Offline, explicitly selected Catalyst SD-WAN Controller policy projection."""

from __future__ import annotations

import json
import re
from copy import deepcopy
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from .model import ConfigError, ip
from .native import inspect

ROOT = "opennv-sdwan-controller:controller"
APP, CONTROL, DATA = "app-route-policy", "control-policy", "data-policy"
DIRECTIONS = {
    APP: {"implicit"},
    CONTROL: {"in", "out"},
    DATA: {"from-service", "from-tunnel", "all"},
}
LISTS = {"vpn-list": "vpn", "site-list": "site-id", "prefix-list": "ip-prefix"}
SLA = ("latency", "jitter", "loss")
IP_MATCH = {"source-ip", "destination-ip", "protocol"}
TAGS = {"source-tag-instance", "destination-tag-instance"}


def _require(condition):
    if not condition:
        raise ConfigError("Unsupported or ambiguous Controller policy")


def _number(value):
    _require(re.fullmatch(r"0|[1-9][0-9]{0,9}", value))
    return int(value)


def _put(row, key, value):
    _require(key not in row)
    row[key] = value


@dataclass
class _Line:
    words: list[str]
    children: list[_Line] = field(default_factory=list)


def _tree(text):
    # Use only the indentation tokenizer. Never invoke the edge parser.
    snapshot = inspect("iosxe_sdwan", text)
    for line in text.splitlines():
        if line.strip() and not line.strip().startswith("!"):
            _require(line.strip() not in {"exit", "end"})
            _require(all(c == "\t" or " " <= c <= "~" for c in line))
    root = _Line([])
    stack = [root]
    for stmt in snapshot.statements:
        _require(stmt.fields is None)
        depth = len(stmt.parents)
        _require(depth < len(stack) and depth <= 6)
        del stack[depth + 1 :]
        entry = _Line(stmt.command.split())
        stack[-1].children.append(entry)
        stack.append(entry)
    _require([s.words for s in root.children] in ([["policy"]], [["policy"], ["apply-policy"]]))
    _require(all(child.children for child in root.children))
    return root.children


def _leaf_pairs(children):
    for entry in children:
        _require(len(entry.words) == 2 and not entry.children)
        yield tuple(entry.words)


def _sla(entry):
    _, name, *tail = entry.words
    row = {"name": name}
    if tail:
        _require(not entry.children and len(tail) % 2 == 0)
        pairs = zip(tail[::2], tail[1::2], strict=True)
    else:
        pairs = _leaf_pairs(entry.children)
    for key, value in pairs:
        _require(key in SLA)
        _put(row, key, _number(value))
    return row


def _sequence(kind, entry):
    _require(len(entry.words) == 2 and entry.words[0] == "sequence" and len(entry.children) == 2)
    match, action = entry.children
    _require(match.words == (["match", "route"] if kind == CONTROL else ["match"]))
    conditions = {}
    for key, value in _leaf_pairs(match.children):
        _put(conditions, key, _number(value) if key == "protocol" else value)
    words = action.words
    _require(words[0] == "action")
    if kind == APP:
        _require(len(words) in {3, 4} and words[1] == "sla-class" and not action.children)
        effect = {"sla-class": words[2]}
        if len(words) == 4:
            _require(words[3] == "strict")
            effect["strict"] = True
    else:
        _require(len(words) == 2)
        effect = {"disposition": words[1]}
        for item in action.children:
            _require(not item.children)
            args = item.words
            if args == ["sig"]:
                _put(effect, "sig", True)
            elif len(args) == 2 and args[0] == "count":
                _put(effect, "count", args[1])
            elif len(args) == 3 and args[:2] == ["set", "preference"]:
                _put(effect, "preference", _number(args[2]))
            else:
                raise ConfigError("Unsupported Controller policy action")
    return {"id": _number(entry.words[1]), "match": conditions, "action": effect}


def _policy(entry):
    kind, name = entry.words
    body = entry.children
    row = {"kind": kind, "name": name, "sequence": []}
    if kind != CONTROL:
        _require(len(body) == 1 and len(body[0].words) == 2 and body[0].words[0] == "vpn-list")
        row["vpn-list"] = body[0].words[1]
        body = body[0].children
    for item in body:
        _require("default-action" not in row)
        if item.words[0] == "default-action":
            _require(len(item.words) == 2 and not item.children)
            row["default-action"] = item.words[1]
        else:
            row["sequence"].append(_sequence(kind, item))
    return row


def parse(text: str) -> dict:
    """Read explicitly selected Controller configuration, never local cEdge configuration."""
    sections = _tree(text)
    data = {}
    lists_seen = False
    for entry in sections[0].children:
        words = entry.words
        if words == ["lists"]:
            _require(not lists_seen and entry.children)
            lists_seen = True
            for item in entry.children:
                args = item.words
                _require(len(args) == 4 and not item.children and LISTS.get(args[0]) == args[2])
                kind, name, field_name, value = args
                data.setdefault(kind, []).append(
                    {
                        "name": name,
                        field_name: value if field_name == "ip-prefix" else _number(value),
                    }
                )
        elif words[0] == "sla-class" and len(words) >= 2:
            data.setdefault("sla-class", []).append(_sla(entry))
        else:
            _require(len(words) == 2 and words[0] in DIRECTIONS)
            data.setdefault("policy", []).append(_policy(entry))
    if len(sections) == 2:
        for entry in sections[1].children:
            args = entry.words
            _require(args[0] == "site-list")
            if len(args) == 2:
                _require(len(entry.children) == 1 and not entry.children[0].children)
                args = args + entry.children[0].words
            else:
                _require(not entry.children)
            _require(len(args) in {4, 5} and args[2] in DIRECTIONS)
            _require((len(args) == 4) == (args[2] == APP))
            data.setdefault("apply-policy", []).append(
                {
                    "site-list": args[1],
                    "kind": args[2],
                    "name": args[3],
                    "direction": "implicit" if len(args) == 4 else args[4],
                }
            )
    return validate({ROOT: data})


@lru_cache(maxsize=1)
def _schema():
    folder = Path(__file__).with_name("yang")
    return DataModel.from_file(str(folder / "controller-library.json"), [str(folder)])


def _validate_rule(kind, seq):
    match = seq.get("match", {})
    effect = seq.get("action", {})
    _require(match and effect)
    for key in match.keys() & {"source-ip", "destination-ip"}:
        _require(ip(match[key], "network", 4) == match[key])
    if kind == APP:
        _require(match.keys() <= IP_MATCH)
        _require("sla-class" in effect and effect.keys() <= {"sla-class", "strict"})
        _require(effect.get("strict", True) is True)
    elif kind == CONTROL:
        _require(set(match) == {"prefix-list"})
        _require(effect.keys() <= {"disposition", "preference"})
        _require(effect.get("disposition") == "accept" or effect == {"disposition": "reject"})
    else:
        _require(match.keys() <= IP_MATCH | TAGS)
        _require(effect.keys() <= {"disposition", "sig", "count"})
        _require(effect.get("disposition") == "accept" or effect == {"disposition": "drop"})
        _require(effect.get("sig", True) is True)


def validate(candidate: dict) -> dict:
    """Apply the independent YANG schema and profile constraints before rendering."""
    _require(
        isinstance(candidate, dict)
        and set(candidate) == {ROOT}
        and isinstance(candidate[ROOT], dict)
    )
    try:
        node = _schema().from_raw(deepcopy(candidate))
        node.validate(ctype=ContentType.config)
        raw = node.raw_value()
        _require(json.dumps(raw, sort_keys=True) == json.dumps(candidate, sort_keys=True))
    except (
        YangsonException,
        TypeError,
        AttributeError,
        KeyError,
        ValueError,
        IndexError,
        RecursionError,
    ):
        raise ConfigError("Invalid SD-WAN Controller YANG data") from None
    data = raw[ROOT]
    _require(data.get("policy") and all(data.values()))
    for group in data.get("prefix-list", []):
        _require(ip(group["ip-prefix"], "network", 4) == group["ip-prefix"])
    for sla in data.get("sla-class", []):
        _require(len(sla) > 1 and sla["name"].lower() != "default")
    for policy in data["policy"]:
        kind = policy["kind"]
        _require(("vpn-list" in policy) == (kind != CONTROL))
        if "default-action" in policy:
            _require(kind == CONTROL and policy["default-action"] in {"accept", "reject"})
        last = 0
        for seq in policy.get("sequence", []):
            _require(seq["id"] > last)
            _validate_rule(kind, seq)
            last = seq["id"]
        _require(last)
    sites = {item["name"]: item["site-id"] for item in data.get("site-list", [])}
    seen = set()
    for link in data.get("apply-policy", []):
        kind = link["kind"]
        direction = link["direction"]
        _require(direction in DIRECTIONS[kind])
        directions = {"from-service", "from-tunnel"} if direction == "all" else {direction}
        for scope in directions:
            # Two differently named singleton lists can select the same
            # site. Check their actual scope before accepting attachments.
            site = sites.get(link["site-list"], link["site-list"])
            identifier = (site, kind, scope)
            _require(identifier not in seen)
            seen.add(identifier)
    return raw


def render(candidate: dict) -> str:
    """Return canonical Controller CLI only. Never push a policy to Manager or a router."""
    data = validate(candidate)[ROOT]
    lines = ["policy"]
    if any(key in data for key in LISTS):
        lines.append(" lists")
        for key, attr in LISTS.items():
            for item in data.get(key, []):
                lines.append(f"  {key} {item['name']} {attr} {item[attr]}")
        lines.append(" !")
    for item in data.get("sla-class", []):
        lines.append(" sla-class " + item["name"])
        for metric in SLA:
            if metric in item:
                lines.append(f"  {metric} {item[metric]}")
        lines.append(" !")
    for row in data["policy"]:
        kind = row["kind"]
        lines.append(f" {kind} {row['name']}")
        tab = "  "
        if "vpn-list" in row:
            lines.append(tab + "vpn-list " + row["vpn-list"])
            tab += " "
        for seq in row["sequence"]:
            lines.append(tab + "sequence " + str(seq["id"]))
            lines.append(tab + (" match route" if kind == CONTROL else " match"))
            for field_name, value in sorted(seq["match"].items()):
                lines.append(f"{tab}  {field_name} {value}")
            lines.append(tab + " !")
            effect = seq["action"]
            if kind == APP:
                lines.append(
                    tab
                    + " action sla-class "
                    + effect["sla-class"]
                    + (" strict" if effect.get("strict") else "")
                )
            else:
                lines.append(tab + " action " + effect["disposition"])
                if "preference" in effect:
                    lines.append(tab + "  set preference " + str(effect["preference"]))
                if "count" in effect:
                    lines.append(tab + "  count " + effect["count"])
                if "sig" in effect:
                    lines.append(tab + "  sig")
            lines.append(tab + "!")
        if "default-action" in row:
            lines.append(tab + "default-action " + row["default-action"])
        lines.append(" !")
    lines.append("!")
    if "apply-policy" in data:
        lines.append("apply-policy")
        for link in data["apply-policy"]:
            suffix = "" if link["direction"] == "implicit" else " " + link["direction"]
            lines.append(f" site-list {link['site-list']} {link['kind']} {link['name']}{suffix}")
        lines.append("!")
    return "\n".join(lines) + "\n"


def audit(text: str) -> dict:
    """Report only counts, review codes and dependency classes, with no configuration values."""
    model = parse(text)
    _require(parse(render(model)) == model)
    data = model[ROOT]
    definitions = {key: {v["name"] for v in data.get(key, [])} for key in (*LISTS, "sla-class")}
    policies = {(r["kind"], r["name"]) for r in data["policy"]}
    applied = set()
    missing = set()
    reviews = {"controller-release-site-scope-and-activation"}
    for link in data.get("apply-policy", []):
        if link["site-list"] not in definitions["site-list"]:
            missing.add("site-list")
        pair = (link["kind"], link["name"])
        if pair not in policies:
            missing.add("applied-policy")
        applied.add(pair)
    if policies - applied:
        reviews.add("unattached-policy")
    for p in data["policy"]:
        if "vpn-list" in p and p["vpn-list"] not in definitions["vpn-list"]:
            missing.add("vpn-list")
        if p["kind"] == CONTROL:
            reviews.add("omp-advertisement-and-filtering")
        for seq in p["sequence"]:
            match, action = seq["match"], seq["action"]
            if "prefix-list" in match and match["prefix-list"] not in definitions["prefix-list"]:
                missing.add("prefix-list")
            if match.keys() & TAGS:
                missing.add("external-tag-instance")
            if "sla-class" in action:
                if action["sla-class"] not in definitions["sla-class"]:
                    missing.add("sla-class")
                reviews.add("tunnel-sla-and-bfd-measurements")
            if action.get("strict"):
                reviews.add("strict-sla-loss-of-reachability")
            if action.get("sig"):
                reviews.add("sig-tunnel-reachability-and-failover")
    return {
        "target": "sdwan-controller",
        "round_trip": True,
        "policies": len(policies),
        "sequences": sum(len(p["sequence"]) for p in data["policy"]),
        "attachments": len(data.get("apply-policy", [])),
        "unresolved": sorted(missing),
        "reviews": sorted(reviews),
    }
