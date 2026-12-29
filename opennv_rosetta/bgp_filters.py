"""Ordered BGP filter definitions. Never execute or convert vendor regular expressions."""

import re
from dataclasses import dataclass, field

from . import large_community as large
from .model import ConfigError
from .policy import LIST_PLATFORMS, decimal, seq, store

IOS = {"ios", "iosxe", "iosxe_sdwan"}
HEAD = {"ip community-list standard": "community", "ip as-path access-list": "as-path"}
NATIVE = {kind: head for head, kind in HEAD.items()}
SONIC = {"COMMUNITY_SET": "community", "AS_PATH_SET": "as-path"}
COMMAND = re.compile(
    r"(ip community-list(?: standard)?|ip as-path access-list) (\S+) "
    r"(?:seq ([0-9]+) )?(permit|deny) (.+)"
)
WELL_KNOWN = {"no-export", "no-advertise", "local-AS", "internet"}


def community(value):
    match = re.fullmatch(r"([0-9]{1,5}):([0-9]{1,5})", value)
    if not match:
        raise ConfigError("Expected a standard decimal community pair")
    decimal(match[1], 65535)
    decimal(match[2], 65535)
    return value


def check_name(platform, kind, name):
    if platform in IOS and kind == "as-path":
        if not decimal(name, 500):
            raise ConfigError("Expected a numbered IOS AS path list")
    elif platform in IOS and name.isdecimal():
        if not decimal(name, 99):
            raise ConfigError("Expected a standard community list number")
    elif not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_.-]{0,62}", name):
        raise ConfigError("Expected a named policy set")


def validate(policy):
    for group in policy.get("bgp-filter", []):
        platform, kind = group["profile"], group["kind"]
        if kind == large.KIND:
            large.check_group(group)
        else:
            check_name(platform, kind, group["name"])
        rules = group["filter-rule"]
        if platform in {"sonic", "iosxr"} and len(rules) != 1:
            raise ConfigError("One member set required")
        last = 0
        for index, row in enumerate(rules, 1):
            if row["position"] != index or ("action" in row) != (platform != "iosxr"):
                raise ConfigError("Inconsistent filter order or action")
            is_numbered = platform == "vyos" or (
                platform == "nxos"
                and (kind == large.KIND or (kind == "community" and "sequence" in rules[0]))
            )
            if ("sequence" in row) != is_numbered:
                raise ConfigError("Unexpected filter sequence")
            if is_numbered:
                number = seq(platform, str(row["sequence"]))
                if number <= last:
                    raise ConfigError("Filter numbers must increase")
                last = number
            if ("match-mode" in row) != (platform == "sonic" and kind == "community"):
                raise ConfigError("Unexpected set operation")
            if "origin" in row and (platform != "eos" or kind != "as-path"):
                raise ConfigError("Only EOS AS-path filters accept an origin selector")
            members = row["member"]
            if len(members) > 1 and (
                platform == "vyos" or (kind == "as-path" and platform in LIST_PLATFORMS)
            ):
                raise ConfigError("Expected one regular expression per rule")
            if kind == large.KIND:
                large.check_values(platform, group["list-type"], members)
                continue
            for value in members:
                if kind == "community" and platform != "vyos":
                    if platform in IOS and value.isdecimal() and decimal(value, 4294967200):
                        continue
                    if platform in IOS and value in WELL_KNOWN:
                        continue
                    community(value)
                else:
                    # An opaque subset. No shell metacharacters, pipes, whitespace
                    # or vendor quoting syntax may be injected into the renderer.
                    allowed = (
                        r"[0-9_.*^$+\[\]()-]{1,128}"
                        if kind == "as-path"
                        else r"[0-9:.*^$+\[\]()-]{1,128}"
                    )
                    if not re.fullmatch(allowed, value):
                        raise ConfigError("Unsupported routing filter expression")


@dataclass
class Filters:
    groups: dict = field(default_factory=dict)
    vyos_rows: dict = field(default_factory=dict)
    opened: tuple | None = None
    comma: bool = False

    def add(self, platform, kind, name):
        return self.groups.setdefault(
            (kind, name), {"kind": kind, "name": name, "profile": platform, "filter-rule": []}
        )["filter-rule"]

    def cli(self, platform, s):
        if platform == "iosxr":
            return self.xr(s)
        if not s.parents and large.list_cli(self, platform, s.command):
            return True
        if platform not in LIST_PLATFORMS or s.parents or not (m := COMMAND.fullmatch(s.command)):
            return False
        if m[1] == "ip community-list":
            if platform != "eos" and (platform not in IOS or not m[2].isdecimal()):
                raise ConfigError("Expected standard community list form")
            kind = "community"
        else:
            kind = HEAD[m[1]]
            if platform == "eos" and kind == "community":
                raise ConfigError("Legacy standard community form failed on the tested EOS image")
            if kind == "community" and m[2].isdecimal():
                raise ConfigError("Expected a symbolic community name")
        rules = self.add(platform, kind, m[2])
        row = {"position": len(rules) + 1, "action": m[4], "member": m[5].split()}
        if platform == "eos" and kind == "as-path" and len(row["member"]) == 2:
            row["origin"] = row["member"].pop()
        if m[3]:
            row["sequence"] = seq(platform, m[3])
        rules.append(row)
        return True

    def xr(self, s):
        if self.opened is None:
            if s.parents or not (
                m := re.fullmatch(r"(community|large-community|as-path)-set (\S+)", s.command)
            ):
                return False
            self.opened = m[1], m[2]
            if self.opened in self.groups:
                raise ConfigError("Duplicate XR set")
            self.add("iosxr", *self.opened).append({"position": 1, "member": []})
            if m[1] == large.KIND:
                self.groups[self.opened]["list-type"] = "standard"
            self.comma = False
            return True
        kind, name = self.opened
        members = self.groups[self.opened]["filter-rule"][0]["member"]
        if not s.parents and s.command == "end-set":
            if not members or self.comma:
                raise ConfigError("Incomplete XR policy set")
            self.opened = None
            return True
        if s.parents not in [(), (f"{kind}-set {name}",)] or (members and not self.comma):
            raise ConfigError("Invalid XR policy set boundary")
        self.comma = s.command.endswith(",")
        for piece in s.command.removesuffix(",").split(","):
            token = piece.strip()
            if kind == "as-path":
                m = re.fullmatch(r"ios-regex '([^']+)'", token)
                if not m:
                    raise ConfigError("Expected an XR ios-regex expression")
                token = m[1]
            members.append(token)
        return True

    def vyos(self, fields):
        match fields:
            case (
                "set",
                "policy",
                ("as-path-list" | "community-list" | "large-community-list") as item,
                name,
                "rule",
                number,
                ("action" | "regex") as key,
                value,
            ):
                sequence = seq("vyos", number)
                # The set tree may interleave leaves from different rules.
                rules = self.add("vyos", item.removesuffix("-list"), name)
                if item == "large-community-list":
                    self.groups[large.KIND, name]["list-type"] = "expanded"
                rule = self.vyos_rows.setdefault((item, name, sequence), {"sequence": sequence})
                if len(rule) == 1:
                    rules.append(rule)
                if key == "regex":
                    store(rule, "member", [value])
                else:
                    store(rule, key, value)
                return True
        return False

    def sonic(self, table, key, fields):
        if table not in SONIC:
            return False
        kind = SONIC[table]
        row = {"position": 1, "action": fields.get("action")}
        if kind == "community":
            if (
                set(fields) != {"action", "community_member", "match_action", "set_type"}
                or fields["set_type"] != "STANDARD"
            ):
                raise ConfigError("Unsupported SONiC community set")
            row["match-mode"] = fields["match_action"]
            row["member"] = fields["community_member"]
        else:
            if set(fields) != {"action", "as_path_set_member"}:
                raise ConfigError("Unsupported SONiC AS path set")
            row["member"] = fields["as_path_set_member"]
        self.add("sonic", kind, key).append(row)
        return True

    def data(self):
        if self.opened:
            raise ConfigError("Missing end-set")
        for group in self.groups.values():
            if group["profile"] == "vyos":
                rows = group["filter-rule"]
                rows.sort(key=lambda x: x["sequence"])
                for i, row in enumerate(rows, 1):
                    row["position"] = i
        return {"bgp-filter": list(self.groups.values())} if self.groups else {}


def render(platform, policy, db):
    lines = []
    for group in policy.get("bgp-filter", []):
        if group["profile"] != platform:
            raise ConfigError("Native routing filters require a release-specific mapping")
        kind, name = group["kind"], group["name"]
        for row in group["filter-rule"]:
            members = row["member"]
            if platform == "iosxr":
                lines.append(f"{kind}-set {name}")
                entries = [f"ios-regex '{m}'" for m in members] if kind == "as-path" else members
                lines.extend(
                    " " + s + ("," if i < len(entries) else "") for i, s in enumerate(entries, 1)
                )
                lines.append("end-set")
            elif platform == "vyos":
                base = f"set policy {kind}-list {name} rule {row['sequence']}"
                lines.extend([f"{base} action {row['action']}", f"{base} regex '{members[0]}'"])
            elif kind == large.KIND:
                lines.append(large.list_line(group, row))
            elif platform == "sonic":
                if kind == "community":
                    db.setdefault("COMMUNITY_SET", {})[name] = {
                        "action": row["action"],
                        "set_type": "STANDARD",
                        "match_action": row["match-mode"],
                        "community_member": members,
                    }
                else:
                    db.setdefault("AS_PATH_SET", {})[name] = {
                        "action": row["action"],
                        "as_path_set_member": members,
                    }
            else:
                number = f" seq {row['sequence']}" if "sequence" in row else ""
                head = (
                    "ip community-list"
                    if kind == "community" and (name.isdecimal() or platform == "eos")
                    else NATIVE[kind]
                )
                origin = " " + row["origin"] if "origin" in row else ""
                lines.append(f"{head} {name}{number} {row['action']} {' '.join(members)}{origin}")
    return lines
