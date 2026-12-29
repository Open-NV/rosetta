"""BGP large communities and platform-specific policy operations (RFC 8092)."""

import re

from .model import ConfigError
from .policy import decimal, seq, store


def triple(value):
    """Require the canonical decimal representation, including 32-bit bounds."""
    if (
        not isinstance(value, str)
        or not re.fullmatch(r"(?:0|[1-9][0-9]{0,9})(?::(?:0|[1-9][0-9]{0,9})){2}", value)
        or any(int(field) > 4294967295 for field in value.split(":"))
    ):
        raise ConfigError("Expected three canonical unsigned 32-bit fields")
    return value


CLI = {"iosxe", "nxos", "eos"}
MAPS = CLI | {"vyos"}
KIND = "large-community"
MATCH = "match-large-community"
SET = "set-large-community"
SELECT = {MATCH, SET}


def value_for(profile, value):
    """Preserve EOS asdot notation, validating both halves independently."""
    left, _, local = value.partition(":")
    if profile == "eos" and "." in left:
        hi, _, lo = left.partition(".")
        left = str(decimal(hi, 65535) * 65536 + decimal(lo, 65535))
        value = f"{left}:{local}"
    triple(value)
    if profile == "nxos" and left == "4294967295":
        raise ConfigError("Global administrator exceeds the NX-OS profile")
    return value


def _mode(profile, name, token):
    if profile == "iosxe" and name.isdecimal():
        number = decimal(name, 500)
        if not number or token:
            raise ConfigError("Expected an unqualified numeric large-community list")
        return "standard" if number < 100 else "expanded"
    if profile in {"iosxe", "nxos"} and token in {"standard", "expanded"}:
        return token
    if profile == "eos" and token in {None, "regexp"}:
        return "expanded" if token else "standard"
    raise ConfigError("Unsupported large-community list form")


def list_cli(filters, profile, command):
    if profile not in CLI:
        return False
    m = re.fullmatch(
        r"ip large-community-list (?:(standard|expanded|regexp) )?(\S+) "
        r"(?:seq ([0-9]+) )?(permit|deny) (.+)",
        command,
    )
    if not m:
        return False
    name = m[2]
    mode = _mode(profile, name, m[1])
    rules = filters.add(profile, KIND, name)
    if filters.groups[KIND, name].setdefault("list-type", mode) != mode:
        raise ConfigError("Conflicting large-community list styles")
    values = m[5]
    if mode == "expanded" and profile == "nxos" and re.fullmatch(r'"[^"]+"', values):
        values = values[1:-1]
    row = {"position": len(rules) + 1, "action": m[4], "member": values.split()}
    if m[3]:
        row["sequence"] = seq(profile, m[3])
    rules.append(row)
    return True


def check_group(group):
    profile, name, style = group["profile"], group["name"], group["list-type"]
    if profile not in MAPS | {"iosxr"}:
        raise ConfigError("No large-community list profile")
    if profile == "iosxe" and name.isdecimal():
        if style != _mode(profile, name, None):
            raise ConfigError("Wrong list range")
    elif not re.fullmatch(r"[a-zA-Z][\w.-]{0,62}", name, re.ASCII) or name in {
        "none",
        "additive",
        "delete",
        "all",
        "exact_match",
        "exact-match",
        "large-community-list",
    }:
        raise ConfigError("Expected a named large-community list")
    if profile == "vyos" and style != "expanded" or profile == "iosxr" and style != "standard":
        raise ConfigError("Invalid native large-community list style")


def check_values(profile, style, members):
    if style == "expanded":
        # Keep the expression opaque. Never compile it or pass it to a shell.
        if len(members) != 1 or not re.fullmatch(r"[0-9_:.*^$+\[\](){}\-,]{1,128}", members[0]):
            raise ConfigError("Expected one supported large-community expression")
        if profile == "vyos" and (members[0].count(":") < 2 or "," in members[0]):
            raise ConfigError(
                "VyOS large-community patterns require two separators and exclude commas"
            )
        return
    normalized = {value_for(profile, value) for value in members}
    if len(normalized) != len(members):
        raise ConfigError("Duplicate large community")
    if profile == "nxos" and len(members) > 32 or profile == "iosxe" and len(members) > 6:
        raise ConfigError("Large-community list exceeds this profile")


def list_line(group, row):
    profile, name, style = group["profile"], group["name"], group["list-type"]
    token = style + " "
    if profile == "eos":
        token = "regexp " if style == "expanded" else ""
    elif name.isdecimal():
        token = ""
    number = f" seq {row['sequence']}" if "sequence" in row else ""
    value = " ".join(row["member"])
    if profile == "nxos" and style == "expanded":
        value = f'"{value}"'
    return f"ip large-community-list {token}{name}{number} {row['action']} {value}"


def cli(profile, row, command):
    if profile not in CLI:
        return False
    if command.startswith("match large-community "):
        parts = command.split()[2:]
        marker = "exact_match" if profile == "eos" else "exact-match"
        op = "exact" if parts and parts[-1] == marker else "match"
        if op == "exact":
            parts.pop()
        if not parts or (profile != "eos" and len(parts) != 1):
            raise ConfigError("Expected a large-community list name")
        operand = {"list-refs": parts} if profile == "eos" else {"list-ref": parts[0]}
        store(row, MATCH, {"profile": profile, "operator": op, **operand})
        return True
    if command == "set large-community none" and profile in {"iosxe", "nxos"}:
        store(row, SET, {"profile": profile, "operation": "none"})
        return True
    if command.startswith("set large-community "):
        parts = command.split()[2:]
        op = "replace"
        if parts and parts[-1] == "additive":
            op = "add"
            parts.pop()
        elif profile == "eos" and parts and parts[-1] == "delete":
            op = "delete"
            parts.pop()
        if profile == "eos" and parts and parts[0] == "large-community-list":
            operand = {"list-refs": parts[1:]}
        else:
            operand = {"member": parts}
        store(row, SET, {"profile": profile, "operation": op, **operand})
        return True
    if profile in DELETE and (m := re.fullmatch(rf"set {DELETE[profile]} (\S+) delete", command)):
        store(row, SET, {"profile": profile, "operation": "delete", "list-ref": m[1]})
        return True
    return False


DELETE = {"nxos": "large-community-list", "iosxe": "largecomm-list"}


def vyos(row, rest):
    match rest:
        case "match", "large-community", "large-community-list", name:
            store(row, MATCH, {"profile": "vyos", "operator": "match", "list-ref": name})
        case "set", "large-community", ("add" | "replace") as op, value:
            data = row.setdefault(SET, {"profile": "vyos", "operation": op, "member": []})
            if data["operation"] != op:
                raise ConfigError("Mixed large-community actions")
            data["member"].append(triple(value))
        case "set", "large-community", "delete", name:
            store(row, SET, {"profile": "vyos", "operation": "delete", "list-ref": name})
        case "set", "large-community", "none":
            store(row, SET, {"profile": "vyos", "operation": "none"})
        case _:
            return False
    return True


def references(data):
    if "list-ref" in data:
        return [data["list-ref"]]
    return data.get("list-refs", [])


def validate(row, definitions, *, xr=False):
    from . import xr_large_community

    for field in SELECT & row.keys():
        data = row[field]
        profile = data["profile"]
        if xr:
            if "prefix-set-ref" in row and field == MATCH:
                raise ConfigError("Overlapping IOS XR policy conditions")
            if field == MATCH:
                xr_large_community.render_condition(data)
            else:
                xr_large_community.render_action(data)
        elif profile not in MAPS:
            raise ConfigError("Unsupported route-map profile")
        else:
            _validate_map(field, data)
        for name in references(data):
            group = definitions.get((profile, name))
            if group is None:
                raise ConfigError("Undefined or foreign large-community list")
            if group["list-type"] == "expanded" and (
                data.get("operator") == "exact"
                and profile == "iosxe"
                or field == SET
                and profile == "eos"
                and data["operation"] != "delete"
            ):
                raise ConfigError("Expected an explicit large-community list")


def _validate_map(field, data):
    profile = data["profile"]
    ref_key = "list-refs" if profile == "eos" else "list-ref"
    if field == MATCH:
        if (
            ref_key not in data
            or data["operator"] not in {"match", "exact"}
            or (profile == "vyos" and data["operator"] != "match")
        ):
            raise ConfigError("Unsupported large-community match")
        return
    op = data["operation"]
    if op == "none":
        if profile == "eos" or set(data) != {"profile", "operation"}:
            raise ConfigError("Unsupported large-community clear")
        return
    if op not in {"replace", "add", "delete"}:
        raise ConfigError("Unsupported large-community operation")
    if profile != "eos" and (op == "delete") != (ref_key in data):
        raise ConfigError("Expected a list for selective deletion and literals for assignment")
    if "member" in data:
        check_values(profile, "standard", data["member"])
    elif ref_key not in data:
        raise ConfigError("Expected large-community operand")


def render_match(profile, data):
    if profile == "vyos":
        return "match large-community large-community-list " + data["list-ref"]
    marker = " exact_match" if profile == "eos" else " exact-match"
    suffix = marker if data["operator"] == "exact" else ""
    return "match large-community " + " ".join(references(data)) + suffix


def render_action(profile, data):
    op = data["operation"]
    if op == "none":
        return "set large-community none"
    if profile == "vyos":
        if op == "delete":
            return "set large-community delete " + data["list-ref"]
        raise ConfigError("Render each VyOS large community on its own line")
    if profile in DELETE and op == "delete":
        return f"set {DELETE[profile]} {data['list-ref']} delete"
    suffix = {"replace": "", "add": " additive", "delete": " delete"}[op]
    if "list-refs" in data:
        body = "large-community-list " + " ".join(data["list-refs"])
    else:
        body = " ".join(data["member"])
    return "set large-community " + body + suffix
