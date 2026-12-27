"""Offline authorization metadata. Credential-bearing commands are outside this model."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .model import ConfigError

# Privilege-only lines describe a partial account. Never send them to a lab.
ACCOUNTS = {"ios", "iosxe", "iosxe_sdwan", "eos"}
HEADERS = {"nxos": ("role name ", "nxos-role"), "iosxr": ("taskgroup ", "xr-task-group")}
PATTERN = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}")
KNOWN_TASKS = {"bgp", "interface", "ospf", "isis", "routing", "rib", "static", "ipv4", "ipv6"}
SHOW_PATH = re.compile(r"show(?: [A-Za-z0-9][A-Za-z0-9_.:/-]{0,62}){0,10}")


def _require(condition):
    if not condition:
        raise ConfigError("Invalid or unsupported local access metadata")


def _name(value):
    _require(isinstance(value, str) and PATTERN.fullmatch(value))
    return value


def _insert(rows, key, value):
    if any(r[key] == value[key] for r in rows):
        raise ConfigError("Duplicate local access definition")
    rows.append(value)


@dataclass
class Access:
    data: dict = field(default_factory=dict)

    def cli(self, platform, stmt):
        line = stmt.command
        if platform in ACCOUNTS and not stmt.parents:
            m = re.fullmatch(r"username (\S+) privilege (0|[1-9]|1[0-5])(?: role (\S+))?", line)
            if not m:
                return False
            _require(bool(m[3]) == (platform == "eos"))
            row = {"name": _name(m[1]), "privilege": int(m[2])}
            if m[3]:
                row["role"] = _name(m[3])
            _insert(self.data.setdefault("account-privilege", []), "name", row)
            return True
        if platform not in HEADERS or len(stmt.parents) > 1:
            return False
        prefix, collection = HEADERS[platform]
        header = stmt.parents[0] if stmt.parents else line
        if not header.startswith(prefix):
            return False
        name = _name(header[len(prefix) :])
        if not stmt.parents:
            _insert(self.data.setdefault(collection, []), "name", {"name": name})
            return True
        definition = self.data[collection][-1]
        _require(definition["name"] == name)
        if platform == "nxos":
            m = re.fullmatch(
                r"rule ([1-9][0-9]{0,2}) (permit|deny) (read|read-write) (feature|feature-group) (\S+)",
                line,
            )
            if not m:
                return False
            rule = {
                "sequence": int(m[1]),
                "action": m[2],
                "access": m[3],
                "scope": m[4],
                "target": _name(m[5]),
            }
            _insert(definition.setdefault("role-rule", []), "sequence", rule)
        else:
            m = re.fullmatch(r"task (read|write|execute|debug) (\S+)", line)
            if not m:
                return False
            tasks = definition.setdefault("permission", [])
            entry = {"operation": m[1], "task": _name(m[2])}
            _require(entry not in tasks)
            tasks.append(entry)
        return True

    def vyos(self, stmt):
        f = stmt.fields
        if len(f) != 8 or f[:3] != ("set", "system", "login"):
            return False
        if f[3] == "operator-group" and f[5:7] == ("command-policy", "allow"):
            collection, leaf = "operator-group", "allow"
            _require(SHOW_PATH.fullmatch(f[7]))
        elif f[3] == "user" and f[5:7] == ("operator", "group"):
            collection, leaf = "operator-membership", "group"
            _name(f[7])
        else:
            return False
        name = _name(f[4])
        rows = self.data.setdefault(collection, [])
        row = next((r for r in rows if r["name"] == name), None)
        if row is None:
            row = {"name": name, leaf: []}
            rows.append(row)
        _require(f[7] not in row[leaf])
        row[leaf].append(f[7])
        return True


def render(platform, data):
    """Produce a fragment only after YANG verification. Do not infer membership or grants."""
    _require(data["profile"] == platform)
    lines = []
    allowed = set()
    if platform in ACCOUNTS:
        allowed.add("account-privilege")
        for row in data.get("account-privilege", []):
            _require(("role" in row) == (platform == "eos"))
            line = f"username {_name(row['name'])} privilege {row['privilege']}"
            if "role" in row:
                line += " role " + _name(row["role"])
            lines.append(line)
    elif platform == "nxos":
        allowed.add("nxos-role")
        for role in data.get("nxos-role", []):
            _require(len(role["name"]) <= 16 and role.get("role-rule"))
            lines.append("role name " + _name(role["name"]))
            for r in role["role-rule"]:
                lines.append(
                    f" rule {r['sequence']} {r['action']} {r['access']} {r['scope']} {_name(r['target'])}"
                )
            lines.append("!")
    elif platform == "iosxr":
        allowed.add("xr-task-group")
        for group in data.get("xr-task-group", []):
            _require(group.get("permission"))
            lines.append("taskgroup " + _name(group["name"]))
            for entry in group["permission"]:
                _require(entry["task"] in KNOWN_TASKS)
                lines.append(f" task {entry['operation']} {entry['task']}")
            lines.append("!")
    elif platform == "vyos":
        allowed.update({"operator-group", "operator-membership"})
        for group in data.get("operator-group", []):
            _require(group.get("allow"))
            for command in group["allow"]:
                _require(SHOW_PATH.fullmatch(command))
                value = f"'{command}'" if " " in command else command
                lines.append(
                    f"set system login operator-group {_name(group['name'])} command-policy allow {value}"
                )
        for user in data.get("operator-membership", []):
            _require(user.get("group"))
            for group in user["group"]:
                lines.append(
                    f"set system login user {_name(user['name'])} operator group {_name(group)}"
                )
    _require(lines and set(data) - {"profile"} <= allowed)
    return "\n".join(lines) + "\n"
