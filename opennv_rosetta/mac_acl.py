"""Profile-bound Ethernet MAC ACL definitions and interface bindings."""

from __future__ import annotations

import re

from .model import ConfigError
from .native import Statement
from .xr_interfaces import BUNDLE, ETHERNET, normalize_name

PROFILES = {"ios", "iosxe", "nxos", "eos", "iosxr"}
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,31}")
_MAC = re.compile(r"[0-9A-Fa-f]{4}(?:\.[0-9A-Fa-f]{4}){2}")
_ETHERNET = re.compile(
    r"(?i)(?:(?:FastEthernet|GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|"
    r"FortyGigabitEthernet|HundredGigE|TwoHundredGigE|FourHundredGigE|Ethernet|"
    r"Gi|Fa|Te|Twe|Fo|Hu|Eth|Et)[0-9]+(?:/[0-9]+){0,4}|"
    r"(?:Port-channel|port-channel|Po)[0-9]+)"
)


def _valid_interface(profile, name):
    return isinstance(name, str) and (
        _ETHERNET.fullmatch(name)
        or (profile == "iosxr" and re.fullmatch(rf"(?:{ETHERNET}|{BUNDLE})", name))
    )


def _fail(message="Unsupported Ethernet MAC ACL configuration"):
    raise ConfigError(message)


def _canonical_mac(value):
    if not isinstance(value, str) or not _MAC.fullmatch(value):
        _fail("MAC ACL host matches must use dotted hexadecimal notation")
    return value.lower()


def _name(value):
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        _fail("Invalid MAC ACL name")
    if value.casefold() in {"dynamic", "expanded", "summary"}:
        _fail("Reserved MAC ACL name")
    return value


def _match(words, profile):
    if not words:
        _fail("Incomplete MAC ACL rule")
    token = words.pop(0)
    if token == "any":
        return {"kind": "any"}
    if token == "host" and profile in {"ios", "iosxe", "iosxr"}:
        if not words:
            _fail("Missing MAC ACL host address")
        return {"kind": "host", "address": _canonical_mac(words.pop(0))}
    _fail("Unsupported MAC ACL match form for source profile")


def _parse_rule(profile, line, position):
    words = line.split()
    sequence = None
    if profile in {"nxos", "eos", "iosxr"} and words and words[0].isdecimal():
        if not re.fullmatch(r"[0-9]{1,10}", words[0]):
            _fail("Invalid MAC ACL sequence number")
        sequence = int(words.pop(0))
        if not 1 <= sequence <= 4294967295:
            _fail("MAC ACL sequence number is outside the supported range")
    elif profile in {"ios", "iosxe"} and words and words[0].isdecimal():
        _fail("This MAC ACL profile does not use sequence-numbered rules")
    if profile == "iosxr" and sequence is None:
        _fail("IOS XR Ethernet-services ACL rules require an explicit sequence")
    if profile == "eos" and sequence is None:
        _fail("EOS MAC ACL rules require an explicit sequence in this subset")
    if len(words) < 3 or words[0] not in {"permit", "deny"}:
        _fail("Unsupported MAC ACL rule action or syntax")
    action = words.pop(0)
    source = _match(words, profile)
    destination = _match(words, profile)
    ethertype = None
    if profile == "iosxr" and words:
        if len(words) != 1 or not re.fullmatch(r"(?:0x)?[0-9A-Fa-f]{1,4}", words[0]):
            _fail("Unsupported IOS XR Ethernet ACL protocol match")
        protocol = words.pop(0)
        ethertype = int(protocol[2:] if protocol.lower().startswith("0x") else protocol, 16)
    if words:
        _fail("Unsupported MAC ACL match option")
    row = {"position": position, "action": action, "source": source, "destination": destination}
    if sequence is not None:
        row["sequence"] = sequence
    if ethertype is not None:
        row["ethertype"] = ethertype
    return row


def _validate_match(profile, value):
    if not isinstance(value, dict) or value.get("kind") not in {"any", "host"}:
        _fail("Invalid MAC ACL match")
    if value["kind"] == "any":
        if set(value) != {"kind"}:
            _fail("Invalid any-MAC match")
        return {"kind": "any"}
    if profile not in {"ios", "iosxe", "iosxr"} or set(value) != {"kind", "address"}:
        _fail("Host-MAC matches are unsupported for this source profile")
    address = _canonical_mac(value["address"])
    if address != value["address"]:
        _fail("Use canonical lowercase dotted MAC addresses")
    return {"kind": "host", "address": address}


def _covers(outer, inner):
    return outer["kind"] == "any" or outer == inner


def _covers_rule(outer, inner):
    return (
        _covers(outer["source"], inner["source"])
        and _covers(outer["destination"], inner["destination"])
        and ("ethertype" not in outer or outer.get("ethertype") == inner.get("ethertype"))
    )


def _validate_rule(profile, row, position):
    required = {"position", "action", "source", "destination"}
    if (
        not isinstance(row, dict)
        or not required <= set(row)
        or set(row) - (required | {"sequence", "ethertype"})
    ):
        _fail("Invalid MAC ACL rule fields")
    if (
        isinstance(row["position"], bool)
        or not isinstance(row["position"], int)
        or row["position"] != position
    ):
        _fail("MAC ACL positions must be unique and contiguous")
    if not isinstance(row["action"], str) or row["action"] not in {"permit", "deny"}:
        _fail("Invalid MAC ACL action")
    result = {
        "position": position,
        "action": row["action"],
        "source": _validate_match(profile, row["source"]),
        "destination": _validate_match(profile, row["destination"]),
    }
    if "sequence" in row:
        sequence = row["sequence"]
        if (
            isinstance(sequence, bool)
            or not isinstance(sequence, int)
            or not 1 <= sequence <= 4294967295
        ):
            _fail("Invalid MAC ACL sequence")
        result["sequence"] = sequence
    elif profile in {"eos", "iosxr"}:
        _fail("Source profile requires explicit MAC ACL sequence numbers")
    if "ethertype" in row:
        value = row["ethertype"]
        if (
            profile != "iosxr"
            or isinstance(value, bool)
            or not isinstance(value, int)
            or not 0 <= value <= 65535
        ):
            _fail("Unsupported MAC ACL EtherType field")
        result["ethertype"] = value
    return result


def validate(data):
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("profile"), str)
        or data["profile"] not in PROFILES
    ):
        _fail("MAC ACL requires a supported source profile")
    profile = data["profile"]
    if set(data) - {"profile", "access-list", "mac-binding"} or "access-list" not in data:
        _fail("Invalid MAC ACL candidate fields")
    lists = data["access-list"]
    bindings = data.get("mac-binding", [])
    if not isinstance(lists, list) or not lists:
        _fail("At least one MAC ACL is required")
    if not isinstance(bindings, list):
        _fail("Invalid MAC ACL bindings")

    names = set()
    normalized = []
    for acl in lists:
        if not isinstance(acl, dict) or set(acl) != {"name", "mac-rule"}:
            _fail("Invalid MAC ACL list")
        name = _name(acl["name"])
        if name.casefold() in names:
            _fail("Duplicate MAC ACL name")
        names.add(name.casefold())
        rules = acl["mac-rule"]
        if not isinstance(rules, list) or not rules:
            _fail("MAC ACL must contain at least one rule")
        checked = [_validate_rule(profile, row, index) for index, row in enumerate(rules, 1)]
        sequences = [row.get("sequence") for row in checked]
        present = [sequence is not None for sequence in sequences]
        if any(present) and not all(present):
            _fail("Mixed explicit and implicit MAC ACL sequence forms are ambiguous")
        if any(present) and (
            len(set(sequences)) != len(sequences) or sequences != sorted(sequences)
        ):
            _fail("MAC ACL sequence numbers must be unique and increasing")
        for index, row in enumerate(checked):
            for earlier in checked[:index]:
                if _covers_rule(earlier, row):
                    _fail("Later MAC ACL rule is fully shadowed by an earlier rule")
        normalized.append({"name": name, "mac-rule": checked})

    bindings_checked = []
    binding_keys = set()
    for row in bindings:
        if not isinstance(row, dict) or set(row) != {"interface", "access-list", "direction"}:
            _fail("Invalid MAC ACL binding fields")
        interface = row["interface"]
        acl = row["access-list"]
        direction = row["direction"]
        if not _valid_interface(profile, interface):
            _fail("MAC ACL bindings require an Ethernet interface or port channel")
        if not isinstance(acl, str) or acl not in {row["name"] for row in normalized}:
            _fail("MAC ACL binding references an undefined list")
        if direction != "in" and not (profile == "iosxr" and direction == "out"):
            _fail("Unsupported MAC ACL direction")
        if profile == "nxos" and not re.fullmatch(
            r"(?i)(?:Ethernet[0-9]+/[0-9]+(?:/[0-9]+)?|port-channel[0-9]+)", interface
        ):
            _fail("Use a full NX-OS Ethernet or port-channel identifier")
        key = (interface.casefold(), direction)
        if key in binding_keys:
            _fail("Duplicate MAC ACL binding for interface and direction")
        binding_keys.add(key)
        bindings_checked.append(
            {"interface": interface, "access-list": acl, "direction": direction}
        )
    return {
        "profile": profile,
        "access-list": normalized,
        **({"mac-binding": bindings_checked} if bindings_checked else {}),
    }


class Projection:
    """Collect a single profile's supported Ethernet MAC ACL subset."""

    def __init__(self, profile):
        if profile not in PROFILES:
            _fail("Unsupported MAC ACL profile")
        self.profile = profile
        self.config = {"profile": profile, "access-list": []}
        self._by_name = {}
        self._bindings = []

    def _header(self, command):
        if self.profile in {"ios", "iosxe"}:
            match = re.fullmatch(r"mac access-list extended (\S+)", command)
        elif self.profile == "iosxr":
            match = re.fullmatch(r"ethernet-services access-list (\S+)", command)
        else:
            match = re.fullmatch(r"mac access-list (\S+)", command)
        return match[1] if match else None

    def consume(self, stmt):
        if not isinstance(stmt, Statement):
            return False
        line, parents = stmt.command, stmt.parents
        if not parents:
            name = self._header(line)
            if name is None:
                if line.startswith("mac access-list ") or line.startswith(
                    "ethernet-services access-list "
                ):
                    _fail("Unsupported or malformed MAC ACL header for source profile")
                return False
            name = _name(name)
            if name.casefold() in self._by_name:
                _fail("Duplicate MAC ACL definition")
            row = {"name": name, "mac-rule": []}
            self.config["access-list"].append(row)
            self._by_name[name.casefold()] = row
            return True

        if len(parents) == 1 and parents[0].startswith("interface "):
            interface = parents[0][len("interface ") :]
            if self.profile == "nxos":
                match = re.fullmatch(r"mac port access-group (\S+) in", line)
            elif self.profile == "iosxr":
                match = re.fullmatch(r"ethernet-services access-group (\S+) (ingress|egress)", line)
                if match:
                    interface = normalize_name(interface.removesuffix(" l2transport"))
            else:
                match = re.fullmatch(r"mac access-group (\S+) in", line)
            if not match:
                if line.startswith(
                    (
                        "mac access-group ",
                        "mac port access-group ",
                        "ethernet-services access-group ",
                    )
                ):
                    _fail("Unsupported or malformed MAC ACL interface binding")
                return False
            direction = "out" if self.profile == "iosxr" and match[2] == "egress" else "in"
            binding = {"interface": interface, "access-list": match[1], "direction": direction}
            if any(
                row["interface"].casefold() == interface.casefold()
                and row["direction"] == direction
                for row in self._bindings
            ):
                _fail("Duplicate MAC ACL binding on interface")
            self._bindings.append(binding)
            return True

        if len(parents) == 1:
            parent_name = self._header(parents[0])
            if parent_name is not None:
                acl = self._by_name.get(parent_name.casefold())
                if acl is None:
                    _fail("MAC ACL rule precedes its list definition")
                rule = _parse_rule(self.profile, line, len(acl["mac-rule"]) + 1)
                acl["mac-rule"].append(rule)
                return True
        return False

    def data(self):
        if not self.config["access-list"] and not self._bindings:
            return None
        value = {"profile": self.profile, "access-list": self.config["access-list"]}
        if self._bindings:
            value["mac-binding"] = self._bindings
        return validate(value)


def _match_cli(profile, match):
    if match["kind"] == "any":
        return "any"
    if profile not in {"ios", "iosxe", "iosxr"}:
        _fail("Host-MAC matches are unsupported for this profile")
    return f"host {match['address']}"


def render(profile, data):
    checked = validate(data)
    if profile != checked["profile"]:
        _fail("MAC ACL rendering requires the source profile")
    output = []
    for acl in checked["access-list"]:
        if profile in {"ios", "iosxe"}:
            output.append(f"mac access-list extended {acl['name']}\n")
            indent = " "
        elif profile == "iosxr":
            output.append(f"ethernet-services access-list {acl['name']}\n")
            indent = "  "
        else:
            output.append(f"mac access-list {acl['name']}\n")
            indent = "   " if profile == "eos" else "  "
        for rule in acl["mac-rule"]:
            parts = []
            if "sequence" in rule:
                parts.append(str(rule["sequence"]))
            parts.extend(
                [
                    rule["action"],
                    _match_cli(profile, rule["source"]),
                    _match_cli(profile, rule["destination"]),
                ]
            )
            if "ethertype" in rule:
                parts.append(f"{rule['ethertype']:04x}")
            output.append(indent + " ".join(parts) + "\n")
    return "".join(output)


def interface_lines(profile, name, data):
    checked = validate(data)
    if profile != checked["profile"]:
        _fail("MAC ACL interface rendering requires the source profile")
    if not _valid_interface(profile, name):
        _fail("MAC ACL interface rendering requires an Ethernet interface")
    matches = [
        row
        for row in checked.get("mac-binding", [])
        if row["interface"].casefold() == name.casefold()
    ]
    lines = []
    for row in matches:
        if profile == "nxos":
            lines.append(f"mac port access-group {row['access-list']} in\n")
        elif profile == "iosxr":
            direction = "ingress" if row["direction"] == "in" else "egress"
            lines.append(f"ethernet-services access-group {row['access-list']} {direction}\n")
        else:
            lines.append(f"mac access-group {row['access-list']} in\n")
    return lines
