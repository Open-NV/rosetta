"""Explicit prefix-list rules, XR prefix sets and selected route-map clauses."""

import re
from dataclasses import dataclass, field
from ipaddress import ip_network

from .model import ConfigError, ip

LIST_PLATFORMS = {"ios", "iosxe", "iosxe_sdwan", "eos", "nxos"}
SEQUENCE_MAX = {"vyos": 65535, "eos": 4294967295, "sonic": 4294967295}
LEN_FIELDS = ("ge", "le", "eq")


def decimal(text, limit):
    if (
        not isinstance(text, str)
        or not re.fullmatch(r"0|[1-9][0-9]{0,9}", text)
        or int(text) > limit
    ):
        raise ConfigError("Invalid policy integer")
    return int(text)


def seq(platform, text):
    value = decimal(text, SEQUENCE_MAX.get(platform, 4294967294))
    if not value:
        raise ConfigError("Expected a positive policy sequence")
    return value


def store(row, key, value):
    if key in row:
        raise ConfigError("Duplicate routing policy field")
    row[key] = value


def qualifiers(text, platform):
    tokens = text.split()
    if len(tokens) % 2:
        raise ConfigError("Incomplete prefix qualifier")
    result = {}
    for key, value in zip(tokens[::2], tokens[1::2], strict=True):
        if key not in LEN_FIELDS or key == "eq" and platform not in {"iosxr", "nxos"}:
            raise ConfigError("Unsupported prefix qualifier")
        store(result, key, decimal(value, 128))
    return result


def validate_rule(rule, family=None):
    value = rule["prefix"]
    prefix = ip(value, "network", family)
    obj = ip_network(prefix)
    if prefix != value:
        raise ConfigError("Use canonical prefix list networks")
    if "eq" in rule and ("le" in rule or "ge" in rule):
        raise ConfigError("Conflicting exact and range qualifiers")
    lower = rule.get("ge", rule.get("eq", obj.prefixlen))
    upper = rule.get("le", rule.get("eq", obj.max_prefixlen))
    if not obj.prefixlen <= lower <= upper <= obj.max_prefixlen:
        raise ConfigError("Invalid prefix length range")


def validate_policy(policy):
    for group in policy.get("prefix-list", []):
        if "implicit-sequence-profile" in group:
            if group["family"] != "ipv4" or [r["sequence"] for r in group["rule"]] != list(
                range(1, len(group["rule"]) + 1)
            ):
                raise ConfigError("Expected contiguous implicit IPv4 prefix-list positions")
            seen = set()
            for rule in group["rule"]:
                identity = tuple(rule.get(k) for k in ("prefix", "ge", "le", "eq"))
                if identity in seen or "eq" in rule:
                    raise ConfigError("Duplicate or unsupported implicit prefix-list match")
                seen.add(identity)
        for rule in group["rule"]:
            validate_rule(rule, 4 if group["family"] == "ipv4" else 6)
    for group in policy.get("prefix-set", []):
        for i, row in enumerate(group["prefix-entry"], start=1):
            if row["position"] != i:
                raise ConfigError("Non-contiguous prefix-set positions")
            validate_rule(row)


@dataclass
class Policy:
    lists: dict = field(default_factory=dict)
    implicit: dict = field(default_factory=dict)
    sets: dict = field(default_factory=dict)
    opened: str | None = None
    comma: bool = False

    def rule(self, platform, version, name, number):
        index = seq(platform, number)
        rules = self.lists.setdefault((version, name), {})
        return rules.setdefault(index, {"sequence": index})

    def flat(self, platform, version, name, body):
        key = (version, name)
        if platform in {"ios", "iosxe"} and version == 4 and body.startswith(("permit ", "deny ")):
            if key in self.lists and key not in self.implicit:
                raise ConfigError("Cannot mix explicit and implicit prefix-list numbering")
            self.implicit[key] = platform
            body = f"seq {len(self.lists.get(key, {})) + 1} {body}"
        elif key in self.implicit:
            raise ConfigError("Cannot mix explicit and implicit prefix-list numbering")
        m = re.fullmatch(r"seq ([0-9]+) (permit|deny) (\S+)(?: (.+))?", body)
        if not m:
            return False
        row = self.rule(platform, version, name, m[1])
        store(row, "action", m[2])
        store(row, "prefix", ip(m[3], "network", version))
        row.update(qualifiers(m[4] or "", platform))
        if "ge" in row and row["ge"] <= ip_network(row["prefix"]).prefixlen:
            raise ConfigError("CLI ge must be longer than the prefix")
        return True

    def xr(self, s):
        if self.opened is None:
            if not s.parents and (m := re.fullmatch(r"prefix-set (\S+)", s.command)):
                self.opened = m[1]
                store(self.sets, self.opened, [])
                return True
            return False
        rows = self.sets[self.opened]
        if not s.parents and s.command == "end-set":
            if not rows or self.comma:
                raise ConfigError("Empty or incomplete prefix-set")
            self.opened = None
            return True
        if s.parents not in [(), ("prefix-set " + self.opened,)] or rows and not self.comma:
            raise ConfigError("Malformed prefix-set boundary")
        self.comma = s.command.endswith(",")
        for expression in s.command.removesuffix(",").split(","):
            tokens = expression.strip().split(maxsplit=1)
            if not tokens:
                raise ConfigError("Empty prefix-set expression")
            row = {"position": len(rows) + 1, "prefix": ip(tokens[0], "network")}
            if len(tokens) > 1:
                row.update(qualifiers(tokens[1], "iosxr"))
            rows.append(row)
        return True

    def cli(self, platform, s):
        if platform == "iosxr":
            return self.xr(s)
        if platform not in LIST_PLATFORMS:
            return False
        if not s.parents and (
            m := re.fullmatch(r"(ip|ipv6) prefix-list (\S+)(?: (.+))?", s.command)
        ):
            family = 4 if m[1] == "ip" else 6
            if platform in {"eos", "nxos"} and m[3] is None:
                self.lists.setdefault((family, m[2]), {})
                return True
            if platform == "eos" and family == 6:
                # EOS 4.35.8M rejected the inline IPv6 rule. Use list mode.
                return False
            return self.flat(platform, family, m[2], m[3] or "")
        if (
            platform in {"eos", "nxos"}
            and len(s.parents) == 1
            and (m := re.fullmatch(r"(ip|ipv6) prefix-list (\S+)", s.parents[0]))
        ):
            return self.flat(platform, 4 if m[1] == "ip" else 6, m[2], s.command)
        return False

    def vyos(self, fields):
        match fields:
            case (
                "set",
                "policy",
                ("prefix-list" | "prefix-list6") as kind,
                name,
                "rule",
                number,
                key,
                value,
            ):
                version = 4 if kind == "prefix-list" else 6
                if key not in {"prefix", "action", "ge", "le"}:
                    return False
                if key == "prefix":
                    value = ip(value, "network", version)
                elif key in {"ge", "le"}:
                    value = decimal(value, 128)
                store(self.rule("vyos", version, name, number), key, value)
                return True
        return False

    def sonic(self, key, fields):
        name, sep, prefix = key.partition("|")
        if (
            not sep
            or not {"action", "seq", "family"} <= fields.keys()
            or fields.keys() - {"action", "seq", "family", "ge", "le"}
        ):
            return False
        if fields["family"] not in ("IPv4", "IPv6"):
            return False
        version = 4 if fields["family"] == "IPv4" else 6
        row = self.rule("sonic", version, name, fields["seq"])
        store(row, "prefix", ip(prefix, "network", version))
        store(row, "action", fields["action"])
        for k in ("ge", "le"):
            if k in fields:
                row[k] = decimal(fields[k], 128)
        return True

    def data(self):
        if self.opened is not None:
            raise ConfigError("Unterminated prefix-set")
        policy = {}
        if self.sets:
            policy["prefix-set"] = [
                {"name": n, "prefix-entry": rows} for n, rows in self.sets.items()
            ]
        if self.lists:
            policy["prefix-list"] = [
                {
                    "name": n,
                    "family": f"ipv{v}",
                    "rule": [rules[k] for k in sorted(rules)],
                    **(
                        {"implicit-sequence-profile": self.implicit[v, n]}
                        if (v, n) in self.implicit
                        else {}
                    ),
                }
                for (v, n), rules in self.lists.items()
            ]
        return policy


def clause(row):
    return row["prefix"] + "".join(f" {k} {row[k]}" for k in LEN_FIELDS if k in row)


def render(platform, policy, db=None):
    lines = []
    for group in policy.get("prefix-set", []):
        if platform != "iosxr":
            raise ConfigError(
                "No automatic conversion from an XR prefix set to an ordered permit/deny list"
            )
        lines.extend(
            [
                "prefix-set " + group["name"],
                ",\n".join(" " + clause(row) for row in group["prefix-entry"]),
                "end-set",
            ]
        )
    for group in policy.get("prefix-list", []):
        name = group["name"]
        version = group["family"][-1]
        implicit = group.get("implicit-sequence-profile")
        if implicit and implicit != platform:
            raise ConfigError("Implicit prefix numbering requires the original profile")
        eos_v6 = platform == "eos" and version == "6"
        if eos_v6:
            lines.append(f"ipv6 prefix-list {name}")
        for rule in sorted(group["rule"], key=lambda row: row["sequence"]):
            index = seq(platform, str(rule["sequence"]))
            if "eq" in rule and platform != "nxos":
                raise ConfigError("Exact length qualifier unavailable on this target")
            if platform == "vyos":
                kind = "prefix-list6" if version == "6" else "prefix-list"
                base = f"set policy {kind} {name} rule {index}"
                lines.extend(
                    f"{base} {key} {rule[key]}"
                    for key in ("action", "prefix", "ge", "le")
                    if key in rule
                )
            elif platform == "sonic":
                key = name + "|" + rule["prefix"]
                fields = {"action": rule["action"], "family": "IPv" + version, "seq": str(index)}
                fields.update({k: str(rule[k]) for k in ("ge", "le") if k in rule})
                store(db.setdefault("PREFIX_LIST", {}), key, fields)
            elif platform in LIST_PLATFORMS:
                kind = "ipv6" if version == "6" else "ip"
                if "ge" in rule and rule["ge"] <= ip_network(rule["prefix"]).prefixlen:
                    raise ConfigError("CLI ge must be longer than the prefix")
                lead = "   " if eos_v6 else f"{kind} prefix-list {name} "
                sequence = "" if implicit else f"seq {index} "
                lines.append(f"{lead}{sequence}{rule['action']} " + clause(rule))
            else:
                raise ConfigError("Target needs distinct prefix matching semantics")
    return lines
