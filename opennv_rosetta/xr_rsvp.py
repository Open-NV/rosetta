"""Narrow typed IOS XR ASR 9000 RSVP interface bandwidth projection."""

from __future__ import annotations

import re

from .model import ConfigError
from .native import Statement

PROFILES = {"iosxr"}
_MAX = 4_294_967_295
_IF = re.compile(
    r"(?:GigabitEthernet|TenGigE|HundredGigE)[0-9]+(?:/[0-9]+){2,3}(?:\.[0-9]+)?"
    r"|Bundle-Ether[0-9]+"
)


def _fail(message="Invalid or unsupported IOS XR ASR 9000 RSVP bandwidth"):
    raise ConfigError(message)


def _number(value):
    return bool(re.fullmatch(r"(?:0|[1-9][0-9]{0,9})", value)) and int(value) <= _MAX


def _bandwidth(command):
    # ASR 9000 26.x guide and command-reference forms. Unsuffixed values are
    # modeled as Kbps, matching Cisco's numeric examples and command defaults.
    m = re.fullmatch(r"bandwidth ([0-9]+)", command)
    if m and _number(m[1]):
        return {"mode": "total", "total-kbps": int(m[1])}

    m = re.fullmatch(r"bandwidth ([0-9]+) ([0-9]+) sub-pool ([0-9]+)", command)
    if m and all(_number(m[i]) for i in (1, 2, 3)):
        return {
            "mode": "prestandard",
            "total-kbps": int(m[1]),
            "max-flow-kbps": int(m[2]),
            "sub-pool-kbps": int(m[3]),
        }

    m = re.fullmatch(r"bandwidth rdm ([0-9]+) ([0-9]+)(?: bc1 ([0-9]+))?", command)
    if m and all(_number(m[i]) for i in (1, 2)) and (m[3] is None or _number(m[3])):
        result = {"mode": "rdm", "total-kbps": int(m[1]), "max-flow-kbps": int(m[2])}
        if m[3] is not None:
            result["bc1-kbps"] = int(m[3])
        return result

    m = re.fullmatch(r"bandwidth mam ([0-9]+) ([0-9]+)(?: bc0 ([0-9]+) bc1 ([0-9]+))?", command)
    if (
        m
        and all(_number(m[i]) for i in (1, 2))
        and all(m[i] is None or _number(m[i]) for i in (3, 4))
    ):
        result = {"mode": "mam", "total-kbps": int(m[1]), "max-flow-kbps": int(m[2])}
        if m[3] is not None:
            result["bc0-kbps"] = int(m[3])
            result["bc1-kbps"] = int(m[4])
        return result

    m = re.fullmatch(r"bandwidth mam ([0-9]+)", command)
    if m and _number(m[1]):
        return {"mode": "mam", "total-kbps": int(m[1])}

    m = re.fullmatch(r"bandwidth mam max-reservable-bw ([0-9]+) bc0 ([0-9]+) bc1 ([0-9]+)", command)
    if m and all(_number(m[i]) for i in (1, 2, 3)):
        return {
            "mode": "mam",
            "max-reservable-kbps": int(m[1]),
            "bc0-kbps": int(m[2]),
            "bc1-kbps": int(m[3]),
        }
    return None


class Projection:
    """Project RSVP interface bandwidth only; leave other XR features to owners."""

    def __init__(self, profile: str):
        if profile not in PROFILES:
            _fail("Unsupported RSVP bandwidth profile")
        self.profile = profile
        self.interfaces: dict[str, dict] = {}
        self._owned_interfaces: set[str] = set()
        self._owns_root = False
        self._root_seen = False

    def prepare(self, statements):
        """Claim only RSVP interface sections whose child uses this grammar."""
        sections = {}
        root_count = 0
        for statement in statements:
            parents = tuple(getattr(statement, "parents", ()))
            command = statement.command
            if not parents and command == "rsvp":
                root_count += 1
                continue
            if parents == ("rsvp",) and (match := re.fullmatch(r"interface (\S+)", command)):
                sections.setdefault(match[1], [])
                continue
            if len(parents) == 2 and parents[0] == "rsvp":
                match = re.fullmatch(r"interface (\S+)", parents[1])
                if match:
                    sections.setdefault(match[1], []).append(command)

        legacy_sections = {
            name
            for name, commands in sections.items()
            if any(
                command.startswith("bandwidth ") and " mbps " in f" {command} "
                for command in commands
            )
        }
        for name, commands in sections.items():
            if any(
                command.startswith("bandwidth ") and " mbps " not in f" {command} "
                for command in commands
            ):
                self._owned_interfaces.add(name)
        self._owns_root = bool(self._owned_interfaces)
        if self._owns_root and root_count != 1:
            _fail("New RSVP bandwidth sections require exactly one RSVP root")
        if self._owned_interfaces and legacy_sections:
            _fail("Mixed RSVP bandwidth grammars cannot share a typed root")

    def consume(self, statement: Statement) -> bool:
        parents = tuple(getattr(statement, "parents", ()))
        command = statement.command
        if not parents and command == "rsvp" and self._owns_root:
            if self._root_seen:
                _fail("Duplicate RSVP root")
            self._root_seen = True
            return True
        if parents == ("rsvp",):
            match = re.fullmatch(r"interface (\S+)", command)
            if match and match[1] in self._owned_interfaces:
                name = match[1]
                if not _IF.fullmatch(name) or name in self.interfaces:
                    _fail("Invalid or duplicate RSVP interface")
                self.interfaces[name] = {"interface": name}
                return True

        if len(parents) == 2 and parents[0] == "rsvp":
            header = re.fullmatch(r"interface (\S+)", parents[1])
            if command.startswith("bandwidth"):
                values = _bandwidth(command)
                if values is None:
                    if header and header[1] in self._owned_interfaces:
                        _fail("Unsupported RSVP bandwidth form")
                    return False
                if not header or not _IF.fullmatch(header[1]):
                    _fail("RSVP bandwidth requires a matching interface parent")
                row = self.interfaces.get(header[1])
                if row is not None and "mode" in row:
                    _fail("Duplicate RSVP interface bandwidth")
                if row is None:
                    row = {"interface": header[1]}
                    self.interfaces[header[1]] = row
                row.update(values)
                return True
        return False

    def data(self):
        if not self.interfaces:
            return None
        result = {"profile": self.profile, "rsvp-interface": list(self.interfaces.values())}
        validate(result)
        return result


def validate(data):
    if (
        not isinstance(data, dict)
        or set(data) != {"profile", "rsvp-interface"}
        or data["profile"] != "iosxr"
        or not isinstance(data["rsvp-interface"], list)
        or not data["rsvp-interface"]
    ):
        _fail()
    seen = set()
    base = {"interface", "mode", "total-kbps"}
    allowed = {
        "total": {frozenset(base)},
        "prestandard": {frozenset(base | {"max-flow-kbps", "sub-pool-kbps"})},
        "rdm": {
            frozenset(base | {"max-flow-kbps"}),
            frozenset(base | {"max-flow-kbps", "bc1-kbps"}),
        },
        "mam": {
            frozenset(base),
            frozenset(base | {"max-flow-kbps"}),
            frozenset(base | {"max-flow-kbps", "bc0-kbps", "bc1-kbps"}),
            frozenset({"interface", "mode", "max-reservable-kbps", "bc0-kbps", "bc1-kbps"}),
        },
    }
    for row in data["rsvp-interface"]:
        if not isinstance(row, dict) or not isinstance(row.get("mode"), str):
            _fail()
        mode = row["mode"]
        if mode not in allowed or frozenset(row) not in allowed[mode]:
            _fail("Invalid RSVP bandwidth fields for mode")
        name = row["interface"]
        if not isinstance(name, str) or not _IF.fullmatch(name) or name in seen:
            _fail("Invalid or duplicate RSVP interface")
        seen.add(name)
        for key, value in row.items():
            if key.endswith("-kbps") and (type(value) is not int or not 0 <= value <= _MAX):
                _fail("Invalid RSVP bandwidth value")


def render(profile, data):
    validate(data)
    if profile != "iosxr":
        _fail("Unsupported RSVP bandwidth profile")
    lines = ["rsvp"]
    for row in sorted(data["rsvp-interface"], key=lambda item: item["interface"]):
        lines.append(f" interface {row['interface']}")
        mode = row["mode"]
        if mode == "total":
            line = f"bandwidth {row['total-kbps']}"
        elif mode == "prestandard":
            line = (
                f"bandwidth {row['total-kbps']} {row['max-flow-kbps']} "
                f"sub-pool {row['sub-pool-kbps']}"
            )
        elif mode == "rdm":
            line = f"bandwidth rdm {row['total-kbps']} {row['max-flow-kbps']}"
            if "bc1-kbps" in row:
                line += f" bc1 {row['bc1-kbps']}"
        elif mode == "mam" and "max-flow-kbps" in row:
            line = f"bandwidth mam {row['total-kbps']} {row['max-flow-kbps']}"
            if "bc0-kbps" in row:
                line += f" bc0 {row['bc0-kbps']} bc1 {row['bc1-kbps']}"
        elif mode == "mam" and "max-reservable-kbps" in row:
            line = (
                f"bandwidth mam max-reservable-bw {row['max-reservable-kbps']} "
                f"bc0 {row['bc0-kbps']} bc1 {row['bc1-kbps']}"
            )
        elif mode == "mam" and "bc0-kbps" not in row:
            line = f"bandwidth mam {row['total-kbps']}"
        else:
            line = (
                f"bandwidth mam max-reservable-bw {row['total-kbps']} "
                f"bc0 {row['bc0-kbps']} bc1 {row['bc1-kbps']}"
            )
        lines.append(f"  {line}")
    return "\n".join(lines) + "\n"
