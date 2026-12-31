"""Offline, explicitly selected Catalyst SD-WAN Controller policy projection."""

from __future__ import annotations

import json
import re
from copy import deepcopy
from dataclasses import dataclass, field
from functools import lru_cache
from itertools import groupby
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
LISTS = {
    "app-list": "member",
    "vpn-list": "vpn",
    "site-list": "site-id",
    "prefix-list": "ip-prefix",
    "data-prefix-list": "ip-prefix",
}
SLA = ("latency", "jitter", "loss")
PORTS = {"source-port", "destination-port"}
DATA_LISTS = {"source-data-prefix-list", "destination-data-prefix-list"}
APP_LISTS = {"app-list", "dns-app-list"}
IP_MATCH = (
    APP_LISTS
    | {"dns", "source-ip", "destination-ip", "protocol", "plp", "dscp"}
    | PORTS
    | DATA_LISTS
)
TAGS = {"source-tag-instance", "destination-tag-instance", "tag-instance"}
TAG_LISTS = {
    "app-list": "member",
    "data-prefix-list": "ip-prefix",
    "data-ipv6-prefix-list": "ipv6-prefix",
}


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
    sections = {}
    for section in root.children:
        _require(len(section.words) == 1 and section.children and "apply-policy" not in sections)
        _require(section.words[0] in {"tag-instances", "policy", "apply-policy"})
        _put(sections, section.words[0], section)
    _require("policy" in sections or set(sections) == {"tag-instances"})
    return sections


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


def _interval(value):
    parts = value.split("-")
    _require(len(parts) in {1, 2})
    interval = {"first": _number(parts[0])}
    if len(parts) == 2:
        interval["last"] = _number(parts[1])
    return interval


def _conditions(children):
    conditions = {}
    for item in children:
        key, *values = item.words
        _require(not item.children and values)
        if key in PORTS:
            value = [_interval(v) for v in values]
        else:
            _require(len(values) == 1)
            value = values[0]
            if key in {"protocol", "dscp"}:
                value = _number(value)
            elif key == "packet-length":
                value = _interval(value)
        _put(conditions, key, value)
    return conditions


def _action(kind, action):
    label, *tail = action.words
    _require(label == "action")
    effect = {}
    if kind == APP:
        _require(not (tail and action.children))
        children = [_Line(tail)] if tail else action.children
    else:
        _require(len(tail) == 1)
        effect["disposition"] = tail[0]
        children = action.children
    for item in children:
        _require(not item.children)
        args = item.words
        if kind == APP and args[0] == "sla-class" and len(args) >= 2:
            _put(effect, "sla-class", args[1])
            options = args[2:]
            if options[:1] == ["strict"]:
                _put(effect, "strict", True)
                options = options[1:]
            if options:
                _require(len(options) > 1 and options[0] == "preferred-color")
                _put(effect, "preferred-color", options[1:])
        elif kind == APP and args[0] == "backup-sla-preferred-color" and len(args) >= 2:
            _put(effect, args[0], args[1:])
        elif kind == DATA and args == ["sig-action", "fallback-to-routing"]:
            _put(effect, "sig-fallback-to-routing", True)
        elif kind == DATA and args == ["nat", "use-vpn", "0"]:
            _put(effect, "nat-use-vpn", 0)
        elif kind == DATA and len(args) == 3 and args[:2] == ["set", "dscp"]:
            _put(effect, "set-dscp", _number(args[2]))
        elif args in (["sig"], ["log"]):
            _put(effect, args[0], True)
        elif len(args) == 2 and args[0] == "count":
            _put(effect, "count", args[1])
        elif len(args) == 3 and args[:2] == ["set", "preference"]:
            _put(effect, "preference", _number(args[2]))
        else:
            raise ConfigError("Unsupported Controller policy action")
    return effect


def _sequence(kind, entry):
    _require(len(entry.words) == 2 and entry.words[0] == "sequence" and len(entry.children) == 2)
    match, action = entry.children
    _require(match.words == (["match", "route"] if kind == CONTROL else ["match"]))
    return {
        "id": _number(entry.words[1]),
        "match": _conditions(match.children),
        "action": _action(kind, action),
    }


def _policy(entry):
    kind, name = entry.words
    body = entry.children
    row = {"kind": kind, "name": name, "sequence": []}
    if kind != CONTROL:
        _require(len(body) == 1 and len(body[0].words) == 2 and body[0].words[0] == "vpn-list")
        row["vpn-list"] = body[0].words[1]
        body = body[0].children
    for index, item in enumerate(body):
        if item.words[0] != "default-action":
            row["sequence"].append(_sequence(kind, item))
            continue
        _require(not item.children)
        if kind == APP:
            _require(
                index in {0, len(body) - 1}
                and len(item.words) == 3
                and item.words[1] == "sla-class"
            )
            _put(row, "default-sla-class", item.words[2])
        else:
            _require(index == len(body) - 1 and len(item.words) == 2)
            row["default-action"] = item.words[1]
    return row


def _definitions(data, entries, kinds=LISTS):
    declared = set()
    for item in entries:
        args = item.words
        _require(len(args) in {2, 4} and args[0] in kinds)
        kind, name = args[:2]
        _require((kind, name) not in declared)
        declared.add((kind, name))
        if len(args) == 4:
            _require(not item.children)
            members = [_Line(args[2:])]
        else:
            _require(item.children)
            members = item.children
        for key, value in _leaf_pairs(members):
            if kind == "app-list":
                _require(key in {"app", "app-family"})
                data.setdefault(kind, []).append({"name": name, "kind": key, "member": value})
                continue
            _require(key == kinds[kind])
            if kind == "site-list":
                bounds = _interval(value)
                row = {"name": name, key: bounds["first"]}
                if "last" in bounds:
                    row["last-site-id"] = bounds["last"]
            else:
                row = {
                    "name": name,
                    key: value if key in {"ip-prefix", "ipv6-prefix"} else _number(value),
                }
            data.setdefault(kind, []).append(row)


def _tag_block(section):
    """A tag member names a list in this section, never a same-named policy list."""
    rows = []
    tags = {"tag-instance": rows}
    for entry in section.children:
        if entry.words == ["lists"]:
            _require(entry.children)
            _put(tags, "lists", {})
            _definitions(tags["lists"], entry.children, TAG_LISTS)
            continue
        _require(len(entry.words) == 2 and entry.words[0] == "tag-instance")
        tag = {"name": entry.words[1]}
        for item in entry.children:
            key, *values = item.words
            _require(values and not item.children)
            if key in {"id", "tag-id"}:
                _require(len(values) == 1)
                _put(tag, "id", _number(values[0]))
                if key == "tag-id":
                    tag["id-keyword"] = key
            else:
                _require(key in TAG_LISTS)
                _put(tag, key, values)
        rows.append(tag)
    return tags


def _check_lists(data, kinds):
    for kind, attr in kinds.items():
        names = set()
        for name, group in _groups(data.get(kind, [])):
            _require(name not in names)
            names.add(name)
            if kind == "app-list":
                _require(len({item["kind"] for item in group}) == 1)
            elif attr in {"ip-prefix", "ipv6-prefix"}:
                family = 4 if attr == "ip-prefix" else 6
                for item in group:
                    _require(ip(item[attr], "network", family) == item[attr])


def _validate_tags(tags):
    _require(tags.get("tag-instance"))
    if "lists" in tags:
        _require(tags["lists"] and all(tags["lists"].values()))
        _check_lists(tags["lists"], TAG_LISTS)
    ids = set()
    for tag in tags["tag-instance"]:
        if "id" in tag:
            _require(tag["id"] not in ids)
            ids.add(tag["id"])
        for key in TAG_LISTS:
            if key in tag:
                _require(tag[key] and len(set(tag[key])) == len(tag[key]))


def _list_lines(data, kinds):
    if not any(key in data for key in kinds):
        return
    yield " lists"
    for key, attr in kinds.items():
        for name, members in _groups(data.get(key, [])):
            yield f"  {key} {name}"
            for item in members:
                command = item["kind"] if key == "app-list" else attr
                value = str(item[attr])
                if key == "site-list" and "last-site-id" in item:
                    value += "-" + str(item["last-site-id"])
                yield f"   {command} {value}"
            yield "  !"
    yield " !"


def _tag_lines(tags):
    yield "tag-instances"
    for tag in tags["tag-instance"]:
        yield " tag-instance " + tag["name"]
        if "id" in tag:
            yield f"  {tag.get('id-keyword', 'id')} {tag['id']}"
        for key in TAG_LISTS:
            if key in tag:
                yield f"  {key} {' '.join(tag[key])}"
        yield " !"
    yield from _list_lines(tags.get("lists", {}), TAG_LISTS)
    yield "!"


def _attachments(entries):
    for entry in entries:
        args = entry.words
        _require(len(args) >= 2 and args[0] == "site-list")
        if len(args) == 2:
            _require(entry.children)
            commands = entry.children
        else:
            _require(not entry.children)
            commands = [_Line(args[2:])]
        for child in commands:
            words = child.words
            _require(not child.children and len(words) in {2, 3} and words[0] in DIRECTIONS)
            _require((len(words) == 2) == (words[0] == APP))
            yield {
                "site-list": args[1],
                "kind": words[0],
                "name": words[1],
                "direction": "implicit" if len(words) == 2 else words[2],
            }


def parse(text: str) -> dict:
    """Read explicitly selected Controller configuration, never local cEdge configuration."""
    sections = _tree(text)
    data = {}
    if "tag-instances" in sections:
        data["tag-instances"] = _tag_block(sections["tag-instances"])
    if "policy" not in sections:
        return validate({ROOT: data})
    lists_seen = False
    for entry in sections["policy"].children:
        words = entry.words
        if words == ["lists"]:
            _require(not lists_seen and entry.children)
            lists_seen = True
            _definitions(data, entry.children)
        elif words[0] == "sla-class" and len(words) >= 2:
            data.setdefault("sla-class", []).append(_sla(entry))
        else:
            _require(len(words) == 2 and words[0] in DIRECTIONS)
            data.setdefault("policy", []).append(_policy(entry))
    _require("policy" in data)
    if "apply-policy" in sections:
        data["apply-policy"] = list(_attachments(sections["apply-policy"].children))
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
    for key in match.keys() & PORTS:
        ports = match[key]
        _require(ports and (len(ports) == 1 or all("last" not in port for port in ports)))
    _require(len(match.keys() & APP_LISTS) <= 1)
    if "tcp" in match:
        _require(match.get("protocol", 6) == 6)
    if kind == APP:
        _require(match.keys() <= IP_MATCH | TAGS)
        _require(
            "sla-class" in effect
            and effect.keys()
            <= {
                "sla-class",
                "strict",
                "log",
                "count",
                "preferred-color",
                "backup-sla-preferred-color",
            }
        )
        _require(not ("strict" in effect and "backup-sla-preferred-color" in effect))
        for key in effect.keys() & {"preferred-color", "backup-sla-preferred-color"}:
            _require(effect[key] and len(effect[key]) == len(set(effect[key])))
        _require(effect.get("strict", True) is True and effect.get("log", True) is True)
    elif kind == CONTROL:
        _require(set(match) == {"prefix-list"})
        _require(effect.keys() <= {"disposition", "preference"})
        _require(effect.get("disposition") == "accept" or effect == {"disposition": "reject"})
    else:
        _require(match.keys() <= IP_MATCH | TAGS | {"packet-length", "tcp"})
        base = {"disposition", "count", "log"}
        _require(effect.get("disposition") in {"accept", "drop"})
        if effect["disposition"] == "drop":
            _require(effect.keys() <= base)
        else:
            _require(
                effect.keys()
                <= base | {"sig", "sig-fallback-to-routing", "set-dscp", "nat-use-vpn"}
            )
        _require(
            all(
                effect[k] is True for k in effect.keys() & {"sig", "sig-fallback-to-routing", "log"}
            )
        )
        _require("sig-fallback-to-routing" not in effect or effect.get("sig") is True)
        _require(not ("sig" in effect and "nat-use-vpn" in effect))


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
    _require(all(data.values()) and (data.get("policy") or set(data) == {"tag-instances"}))
    if "tag-instances" in data:
        _validate_tags(data["tag-instances"])
    _check_lists(data, LISTS)
    for sla in data.get("sla-class", []):
        _require(len(sla) > 1 and sla["name"].lower() != "default")
    for policy in data.get("policy", []):
        kind = policy["kind"]
        _require(("vpn-list" in policy) == (kind != CONTROL))
        if "default-action" in policy:
            allowed = {CONTROL: {"accept", "reject"}, DATA: {"accept", "drop"}}
            _require(policy["default-action"] in allowed.get(kind, set()))
        if "default-sla-class" in policy:
            _require(kind == APP)
        last = 0
        for seq in policy.get("sequence", []):
            _require(seq["id"] > last)
            _validate_rule(kind, seq)
            last = seq["id"]
        _require(last)
    _validate_sites(data)
    return raw


def _disjoint(ranges):
    """Inclusive endpoints. The cost depends on list entries, never the size of a site range."""
    previous = 0
    for first, last in sorted(ranges):
        _require(first > previous)
        previous = last


def _validate_sites(data):
    sites = {}
    for item in data.get("site-list", []):
        first = item["site-id"]
        sites.setdefault(item["name"], []).append((first, item.get("last-site-id", first)))
    for intervals in sites.values():
        _disjoint(intervals)

    # One attachment per policy type and direction, even through a differently
    # named list. Check repeated unresolved names before looking up membership.
    scopes = {}
    for link in data.get("apply-policy", []):
        kind, direction, name = link["kind"], link["direction"], link["site-list"]
        _require(direction in DIRECTIONS[kind])
        directions = {"from-service", "from-tunnel"} if direction == "all" else {direction}
        for direction in directions:
            names = scopes.setdefault((kind, direction), set())
            _require(name not in names)
            names.add(name)
    for names in scopes.values():
        _disjoint(span for name in names for span in sites.get(name, ()))


def _groups(rows):
    return groupby(rows, key=lambda row: row["name"])


def _format_interval(item):
    suffix = "-" + str(item["last"]) if "last" in item else ""
    return str(item["first"]) + suffix


def _match_text(key, value):
    if key in PORTS:
        return " ".join(_format_interval(port) for port in value)
    if key == "packet-length":
        return _format_interval(value)
    return str(value)


def render(candidate: dict) -> str:
    """Return canonical Controller CLI only. Never push a policy to Manager or a router."""
    data = validate(candidate)[ROOT]
    lines = list(_tag_lines(data["tag-instances"])) if "tag-instances" in data else []
    if "policy" not in data:
        return "\n".join(lines) + "\n"
    lines.append("policy")
    lines.extend(_list_lines(data, LISTS))
    for item in data.get("sla-class", []):
        lines.append(" sla-class " + item["name"])
        for metric in SLA:
            if metric in item:
                lines.append(f"  {metric} {item[metric]}")
        lines.append(" !")
    for row in data.get("policy", []):
        kind = row["kind"]
        lines.append(f" {kind} {row['name']}")
        tab = "  "
        if "vpn-list" in row:
            lines.append(tab + "vpn-list " + row["vpn-list"])
            tab += " "
        if "default-sla-class" in row:
            lines.append(tab + "default-action sla-class " + row["default-sla-class"])
        for seq in row["sequence"]:
            lines.append(tab + "sequence " + str(seq["id"]))
            lines.append(tab + (" match route" if kind == CONTROL else " match"))
            for field_name, value in sorted(seq["match"].items()):
                lines.append(f"{tab}  {field_name} {_match_text(field_name, value)}")
            lines.append(tab + " !")
            effect = seq["action"]
            if kind == APP:
                sla = (
                    "sla-class " + effect["sla-class"] + (" strict" if effect.get("strict") else "")
                )
                if "preferred-color" in effect:
                    sla += " preferred-color " + " ".join(effect["preferred-color"])
                if effect.keys() & {"count", "log", "backup-sla-preferred-color"}:
                    lines.append(tab + " action")
                    if "count" in effect:
                        lines.append(tab + "  count " + effect["count"])
                    if "log" in effect:
                        lines.append(tab + "  log")
                    lines.append(tab + "  " + sla)
                    if "backup-sla-preferred-color" in effect:
                        lines.append(
                            tab
                            + "  backup-sla-preferred-color "
                            + " ".join(effect["backup-sla-preferred-color"])
                        )
                else:
                    lines.append(tab + " action " + sla)
            else:
                lines.append(tab + " action " + effect["disposition"])
                if "preference" in effect:
                    lines.append(tab + "  set preference " + str(effect["preference"]))
                if "count" in effect:
                    lines.append(tab + "  count " + effect["count"])
                if "log" in effect:
                    lines.append(tab + "  log")
                if "set-dscp" in effect:
                    lines.append(tab + "  set dscp " + str(effect["set-dscp"]))
                if "nat-use-vpn" in effect:
                    lines.append(tab + "  nat use-vpn 0")
                if "sig" in effect:
                    lines.append(tab + "  sig")
                if "sig-fallback-to-routing" in effect:
                    lines.append(tab + "  sig-action fallback-to-routing")
            lines.append(tab + "!")
        if "default-action" in row:
            lines.append(tab + "default-action " + row["default-action"])
        lines.append(" !")
    lines.append("!")
    if "apply-policy" in data:
        lines.append("apply-policy")
        for site, links in groupby(data["apply-policy"], key=lambda link: link["site-list"]):
            lines.append(" site-list " + site)
            for link in links:
                suffix = "" if link["direction"] == "implicit" else " " + link["direction"]
                lines.append(f"  {link['kind']} {link['name']}{suffix}")
            lines.append(" !")
        lines.append("!")
    return "\n".join(lines) + "\n"


def _audit_definitions(data, missing, reviews):
    block = data.get("tag-instances", {})
    tags = {item["name"]: item for item in block.get("tag-instance", [])}
    if not tags:
        return tags
    reviews.add("controller-tag-id-ownership-and-edge-distribution")
    lists = {
        key: {item["name"] for item in block.get("lists", {}).get(key, [])} for key in TAG_LISTS
    }
    for tag in tags.values():
        if "id" not in tag:
            missing.add("tag-instance-id")
        elif "id-keyword" in tag:
            reviews.add("verify-release-tag-id-keyword")
        for key in TAG_LISTS:
            if set(tag.get(key, [])) - lists[key]:
                missing.add("tag-" + key)
        if "app-list" in tag:
            reviews.add("application-signatures-and-list-membership")
    return tags


def _audit_matches(match, tags, missing, family=None):
    """Resolve the tag name first, then its traffic direction and address family."""
    directional = []
    for key in match.keys() & TAGS:
        tag = tags.get(match[key])
        if tag is None:
            missing.add("external-tag-instance")
        elif ("app-list" in tag) != (key == "tag-instance"):
            missing.add("tag-instance-member-kind")
        elif key != "tag-instance":
            families = {
                version
                for version, member in ((4, "data-prefix-list"), (6, "data-ipv6-prefix-list"))
                if member in tag
            }
            directional.append(families)
    if directional:
        common = set.intersection(*directional)
        if not common or (family is not None and family not in common):
            missing.add("tag-instance-address-family")


def _edge_tag_references(edge, tags, missing, reviews):
    """Keep local definitions external until a Controller document supplies them."""
    local = edge.get("sd-wan", {}).get("managed-policy", {})
    checked = 0
    for kind, family in (("access-list", 4), ("ipv6-access-list", 6)):
        for acl in local.get(kind, []):
            for seq in acl["policy-sequence"]:
                if seq["match"].keys() & TAGS:
                    _audit_matches(seq["match"], tags, missing, family)
                    checked += 1
    if checked:
        reviews.add("verify-edge-tag-installation-and-acl-direction")
    return checked


def _edge_scope(data, text, tags, missing, reviews):
    """Compare declared data policy scope only, without simulating packet forwarding."""
    from .model import ROOT as DEVICE
    from .parsers import parse as parse_edge
    from .references import check_references
    from .render import translate

    candidate = parse_edge("iosxe_sdwan", text)
    _require(parse_edge("iosxe_sdwan", translate("iosxe_sdwan", candidate)) == candidate)
    edge = candidate[DEVICE]
    site = edge.get("sd-wan", {}).get("config", {}).get("site-id")
    local_only = set(data) == {"tag-instances"}
    if not site and not local_only:
        missing.add("edge-site-id")
    selected = {
        row["name"]
        for row in data.get("site-list", [])
        if site and row["site-id"] <= site <= row.get("last-site-id", row["site-id"])
    }
    vpns = {row["name"] for row in edge.get("network-instances", {}).get("network-instance", [])}
    groups = {}
    for item in data.get("vpn-list", []):
        groups.setdefault(item["name"], set()).add(str(item["vpn"]))
    policies = {p["name"]: p for p in data.get("policy", []) if p["kind"] == DATA}
    attached = matched = 0
    matched_vpns = set()
    sig_vpns = set()
    for link in data.get("apply-policy", []):
        if link["kind"] != DATA or link["site-list"] not in selected:
            continue
        attached += 1
        policy = policies.get(link["name"])
        if not policy or policy["vpn-list"] not in groups:
            continue  # The Controller audit already reports the missing object.
        members = groups[policy["vpn-list"]]
        common = members & vpns
        if not common:
            missing.add("edge-data-policy-vpn")
            continue
        if common != members:
            reviews.add("other-policy-vpns-absent-on-edge")
        matched += 1
        matched_vpns.update(common)
        if any(seq["action"].get("sig") for seq in policy["sequence"]):
            sig_vpns.update(common)
    if site and not attached and not local_only:
        missing.add("edge-data-policy-attachment")
    checked = _edge_tag_references(edge, tags, missing, reviews)
    if local_only and not checked:
        missing.add("edge-local-tag-reference")
    # Only the four reference types checked above can be resolved externally.
    tag_codes = {
        f"sdwan-local-{af}-{side}-tag-instance"
        for af in ("ipv4", "ipv6")
        for side in ("source", "destination")
    }
    if any(item.code not in tag_codes for item in check_references(candidate)):
        missing.add("edge-configuration-reference")
    gateway = edge.get("managed-sig", {})
    route_vpns = {row["vrf"] for row in gateway.get("sig-route", [])}
    if sig_vpns & route_vpns:
        reviews.add("sig-service-route-and-policy-share-vpn")
    if sig_vpns and not gateway.get("sig-service"):
        reviews.add("sig-tunnel-pairing-not-in-edge-input")
    reviews.add("verify-effective-edge-policy-and-traffic")
    return {
        **({"tagged_acl_sequences": checked} if checked else {}),
        "site_attachments": attached,
        "vpn_matched_attachments": matched,
        "matching_vpns": len(matched_vpns),
        "sig_policy_vpns": len(sig_vpns),
        "sig_policy_and_route_vpns": len(sig_vpns & route_vpns),
    }


def _tag_members(block):
    """Include the actual list members. A list can change without its name changing."""
    lists = {}
    for key, field_name in TAG_LISTS.items():
        for row in block.get("lists", {}).get(key, []):
            lists.setdefault((key, row["name"]), set()).add((row.get("kind"), row[field_name]))
    return {
        tag["name"]: {
            (key, name): lists.get((key, name)) for key in TAG_LISTS for name in tag.get(key, [])
        }
        for tag in block["tag-instance"]
    }


def _compare_tags(data, previous, missing, reviews):
    baseline = parse(previous)
    _require(parse(render(baseline)) == baseline)
    old = baseline[ROOT]
    _require("tag-instances" in old and "tag-instances" in data)
    previous_missing = set()
    before = _audit_definitions(old, previous_missing, set())
    if previous_missing:
        missing.add("previous-tag-definitions-incomplete")
    owners = {item["id"]: name for name, item in before.items() if "id" in item}
    now = {item["name"]: item for item in data["tag-instances"]["tag-instance"]}
    for name, row in now.items():
        old_id = before.get(name, {}).get("id")
        if old_id is not None and "id" in row and old_id != row["id"]:
            missing.add("tag-id-changed-for-existing-name")
        if row.get("id") in owners and owners[row["id"]] != name:
            missing.add("tag-id-reassigned-to-another-name")
    prior_members = _tag_members(old["tag-instances"])
    members = _tag_members(data["tag-instances"])
    changes = {
        "added": len(now.keys() - before.keys()),
        "removed": len(before.keys() - now.keys()),
        "membership_changed": sum(
            prior_members[name] != members[name] for name in now.keys() & before.keys()
        ),
    }
    if any(changes.values()):
        reviews.add("verify-affected-tagged-flows-and-counters")
    return changes


def audit(text: str, *, data_edge: str | None = None, previous_tags: str | None = None) -> dict:
    """Report only counts, review codes and dependency classes, with no configuration values."""
    model = parse(text)
    _require(parse(render(model)) == model)
    data = model[ROOT]
    definitions = {key: {v["name"] for v in data.get(key, [])} for key in (*LISTS, "sla-class")}
    policies = {(r["kind"], r["name"]) for r in data.get("policy", [])}
    applied = set()
    missing = set()
    reviews = {"controller-release-site-scope-and-activation"}
    tags = _audit_definitions(data, missing, reviews)
    changes = (
        _compare_tags(data, previous_tags, missing, reviews) if previous_tags is not None else None
    )
    for link in data.get("apply-policy", []):
        if link["site-list"] not in definitions["site-list"]:
            missing.add("site-list")
        pair = (link["kind"], link["name"])
        if pair not in policies:
            missing.add("applied-policy")
        applied.add(pair)
    if policies - applied:
        reviews.add("unattached-policy")
    for p in data.get("policy", []):
        if "vpn-list" in p and p["vpn-list"] not in definitions["vpn-list"]:
            missing.add("vpn-list")
        if "default-sla-class" in p and p["default-sla-class"] not in definitions["sla-class"]:
            missing.add("sla-class")
        if p["kind"] == DATA and "default-action" not in p:
            reviews.add("implicit-drop-unmatched-traffic")
        if p.get("default-action") == "drop":
            reviews.add("default-drop-unmatched-traffic")
        if p["kind"] == CONTROL:
            reviews.add("omp-advertisement-and-filtering")
        for seq in p["sequence"]:
            match, action = seq["match"], seq["action"]
            if "prefix-list" in match and match["prefix-list"] not in definitions["prefix-list"]:
                missing.add("prefix-list")
            if any(
                match[key] not in definitions["data-prefix-list"]
                for key in match.keys() & DATA_LISTS
            ):
                missing.add("data-prefix-list")
            for key in match.keys() & APP_LISTS:
                reviews.add("application-signatures-and-list-membership")
                if match[key] not in definitions["app-list"]:
                    missing.add("app-list")
            if match.keys() & {"dns", "dns-app-list"}:
                reviews.add("dns-path-and-split-dns-resolution")
            if action.keys() & {"preferred-color", "backup-sla-preferred-color"}:
                reviews.add("tunnel-color-availability-and-sla-failover")
            if "set-dscp" in action:
                reviews.add("dscp-remarking-and-queue-treatment")
            if "nat-use-vpn" in action:
                reviews.add("transport-vpn-nat-and-return-path")
            if action.get("sig-fallback-to-routing"):
                reviews.add("sig-fallback-may-bypass-inspection")
            if match.keys() & TAGS:
                family = (
                    4 if match.keys() & ({"source-ip", "destination-ip"} | DATA_LISTS) else None
                )
                _audit_matches(match, tags, missing, family)
            if "sla-class" in action:
                if action["sla-class"] not in definitions["sla-class"]:
                    missing.add("sla-class")
                reviews.add("tunnel-sla-and-bfd-measurements")
            if action.get("strict"):
                reviews.add("strict-sla-loss-of-reachability")
            if action.get("sig"):
                reviews.add("sig-tunnel-reachability-and-failover")
    scope = _edge_scope(data, data_edge, tags, missing, reviews) if data_edge is not None else None
    return {
        "target": "sdwan-controller",
        **({"edge_scope": scope} if scope is not None else {}),
        "round_trip": True,
        **({"tag_instances": len(tags)} if tags else {}),
        **({"tag_changes": changes} if changes is not None else {}),
        "policies": len(policies),
        "sequences": sum(len(p["sequence"]) for p in data.get("policy", [])),
        "attachments": len(data.get("apply-policy", [])),
        "unresolved": sorted(missing),
        "reviews": sorted(reviews),
    }
