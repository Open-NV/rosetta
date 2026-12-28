"""Persistent dual-supervisor, virtual chassis and modular power settings.

EXEC election preferences and XR admin commands live outside this projection.
"""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"ios", "iosxe", "nxos", "eos", "iosxr"}
SUPPLY = r"(no )?power redundancy-mode (insrc-redundant|ps-redundant)"
MODULE = (
    r"(no |default )?power enable module (linecard|fabric|supervisor|switchcard) ([1-9][0-9]{0,2})"
)
VSS = r"switch virtual domain ([1-9][0-9]{0,2})"
EOS_ACTIONS = {"": "enabled", "no ": "disabled", "default ": "default"}


def require(test):
    if not test:
        raise ConfigError("Invalid or unsupported chassis setting")


def number(value, lo, hi):
    require(type(value) is int and lo <= value <= hi)
    return value


def insert(row, field, value):
    require(field not in row)
    row[field] = value


def unique(rows, field):
    require(isinstance(rows, list) and rows)
    seen = set()
    for row in rows:
        require(isinstance(row, dict))
        key = tuple(row.get(name) for name in field)
        require(all(type(v) in (int, str) for v in key) and key not in seen)
        seen.add(key)
        yield row


class Projection:
    def __init__(self, platform):
        self.platform = platform
        self.data_row = {"profile": platform}
        self.parents = set()

    def consume(self, stmt):
        cmd = stmt.command
        data = self.data_row
        if self.platform in {"ios", "iosxe"}:
            if not stmt.parents:
                if cmd == "redundancy":
                    require(cmd not in self.parents)
                elif self.platform == "ios" and (m := re.fullmatch(VSS, cmd)):
                    insert(data, "virtual-switch", {"domain": int(m[1])})
                elif self.platform == "iosxe" and cmd == "stackwise-virtual":
                    require(cmd not in self.parents)
                else:
                    return False
                self.parents.add(cmd)
                return True
            if stmt.parents[0] not in self.parents:
                return False
            require(len(stmt.parents) == 1)
            parent = stmt.parents[0]
            if parent == "redundancy":
                require(cmd == "mode sso")
                insert(data, "supervisor-mode", "sso")
            elif parent == "stackwise-virtual":
                match = re.fullmatch(r"domain ([1-9][0-9]{0,2})", cmd)
                require(match)
                insert(data, "stackwise-domain", int(match[1]))
            else:
                row = data["virtual-switch"]
                if m := re.fullmatch(r"switch ([12])", cmd):
                    insert(row, "local-member", int(m[1]))
                elif m := re.fullmatch(r"switch ([12]) priority ([1-9][0-9]{0,2})", cmd):
                    row.setdefault("member-priority", []).append(
                        {"member": int(m[1]), "priority": int(m[2])}
                    )
                elif m := re.fullmatch(r"standby port delay ([1-9][0-9]{0,3})", cmd):
                    insert(row, "activation-delay", int(m[1]))
                elif m := re.fullmatch(
                    r"standby port bringup ([1-9][0-9]{0,2}) ([1-9][0-9]?)", cmd
                ):
                    insert(row, "bringup", {"ports": int(m[1]), "interval": int(m[2])})
                else:
                    require(False)
            return True
        if stmt.parents:
            return False
        if self.platform == "iosxr" and cmd == "nsr process-failures switchover":
            insert(data, "nsr-process-failure-switchover", True)
            return True
        if self.platform == "nxos":
            if m := re.fullmatch(SUPPLY, cmd):
                insert(data, "supply-redundancy", {"mode": m[2], "negated": bool(m[1])})
                return True
            if m := re.fullmatch(r"(no )?poweroff module ([1-9][0-9]?)", cmd):
                data.setdefault("module-power", []).append(
                    {
                        "kind": "module",
                        "slot": int(m[2]),
                        "state": "enabled" if m[1] else "disabled",
                    }
                )
                return True
        if self.platform == "eos" and (m := re.fullmatch(MODULE, cmd)):
            data.setdefault("module-power", []).append(
                {"kind": m[2], "slot": int(m[3]), "state": EOS_ACTIONS[m[1] or ""]}
            )
            return True
        return False

    def data(self):
        require("redundancy" not in self.parents or "supervisor-mode" in self.data_row)
        require("stackwise-virtual" not in self.parents or "stackwise-domain" in self.data_row)
        if len(self.data_row) == 1:
            return None
        validate(self.data_row)
        return self.data_row


def virtual_switch(row):
    require(isinstance(row, dict) and "domain" in row and len(row) > 1)
    require(
        row.keys() <= {"domain", "local-member", "member-priority", "activation-delay", "bringup"}
    )
    yield f"switch virtual domain {number(row['domain'], 1, 255)}"
    if "local-member" in row:
        yield f" switch {number(row['local-member'], 1, 2)}"
    if "member-priority" in row:
        for entry in unique(row["member-priority"], ("member",)):
            require(entry.keys() == {"member", "priority"})
            member = number(entry["member"], 1, 2)
            yield f" switch {member} priority {number(entry['priority'], 1, 255)}"
    if "activation-delay" in row:
        yield f" standby port delay {number(row['activation-delay'], 30, 3600)}"
    if "bringup" in row:
        group = row["bringup"]
        require(isinstance(group, dict) and group.keys() == {"ports", "interval"})
        ports = number(group["ports"], 1, 100)
        yield f" standby port bringup {ports} {number(group['interval'], 1, 10)}"


def lines(profile, data):
    require(isinstance(data, dict) and data.get("profile") == profile and len(data) > 1)
    require(isinstance(profile, str) and profile in PROFILES)
    if profile == "iosxr":
        require(data.keys() == {"profile", "nsr-process-failure-switchover"})
        require(data["nsr-process-failure-switchover"] is True)
        yield "nsr process-failures switchover"
        return
    if profile in {"ios", "iosxe"}:
        domain = "virtual-switch" if profile == "ios" else "stackwise-domain"
        require(data.keys() <= {"profile", "supervisor-mode", domain})
        if "supervisor-mode" in data:
            require(data["supervisor-mode"] == "sso")
            yield "redundancy"
            yield " mode sso"
            yield "!"
        if "virtual-switch" in data:
            yield from virtual_switch(data["virtual-switch"])
            yield "!"
        if "stackwise-domain" in data:
            yield "stackwise-virtual"
            yield f" domain {number(data['stackwise-domain'], 1, 255)}"
            yield "!"
        return
    require(data.keys() <= {"profile", "supply-redundancy", "module-power"})
    if "supply-redundancy" in data:
        choice = data["supply-redundancy"]
        require(
            profile == "nxos" and isinstance(choice, dict) and choice.keys() == {"mode", "negated"}
        )
        require(
            choice["mode"] in ("insrc-redundant", "ps-redundant")
            and type(choice["negated"]) is bool
        )
        prefix = "no " if choice["negated"] else ""
        yield f"{prefix}power redundancy-mode {choice['mode']}"
    if "module-power" in data:
        for row in unique(data["module-power"], ("kind", "slot")):
            require(row.keys() == {"kind", "slot", "state"})
            kind, state = row["kind"], row["state"]
            if profile == "nxos":
                require(kind == "module" and state in ("enabled", "disabled"))
                prefix = "no " if state == "enabled" else ""
                yield f"{prefix}poweroff module {number(row['slot'], 1, 18)}"
            else:
                require(kind in ("linecard", "supervisor", "fabric", "switchcard"))
                require(state in EOS_ACTIONS.values())
                prefix = next(k for k, v in EOS_ACTIONS.items() if v == state)
                yield f"{prefix}power enable module {kind} {number(row['slot'], 1, 255)}"


def validate(data):
    require(isinstance(data, dict))
    list(lines(data.get("profile"), data))


def render(profile, data):
    return "".join(line + "\n" for line in lines(profile, data))
