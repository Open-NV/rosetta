"""Profile-bound IOS, IOS XE and Nexus 7000 LISP ITR controls for IPv4 and IPv6 EID families."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError

PROFILES = {"ios", "iosxe", "nxos"}
_FAMILIES = {"ipv4", "ipv6"}


def _fail():
    raise ConfigError("Invalid or unsupported LISP ITR configuration")


def _resolver(value):
    if not isinstance(value, str) or "%" in value:
        _fail()
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        _fail()
    if str(address) != value:
        _fail()
    return value


def validate(data):
    if (
        not isinstance(data, dict)
        or set(data) != {"profile", "lisp-address-family"}
        or not isinstance(data.get("profile"), str)
        or data.get("profile") not in PROFILES
    ):
        _fail()
    rows = data.get("lisp-address-family")
    if not isinstance(rows, list) or not rows:
        _fail()
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) - {"afi", "itr", "map-resolver"}:
            _fail()
        family = row.get("afi")
        if not isinstance(family, str) or family not in _FAMILIES or family in seen:
            _fail()
        seen.add(family)
        if "itr" in row and row["itr"] is not True:
            _fail()
        resolvers = row.get("map-resolver")
        if "map-resolver" in row:
            if not isinstance(resolvers, list) or not 1 <= len(resolvers) <= 2:
                _fail()
            checked = [_resolver(value) for value in resolvers]
            if data["profile"] == "nxos":
                for value in checked:
                    address = ipaddress.ip_address(value)
                    if (
                        address.version != 4
                        or address.is_multicast
                        or address.is_unspecified
                        or address.is_loopback
                        or address.is_link_local
                        or address.is_reserved
                    ):
                        _fail()
            if len(checked) != len(set(checked)):
                _fail()
        if "itr" not in row and "map-resolver" not in row:
            _fail()


class Projection:
    """Collect ITR roles and map resolvers in their exact native scopes."""

    def __init__(self, profile):
        if not isinstance(profile, str) or profile not in PROFILES:
            _fail()
        self.profile = profile
        self._header_seen = False
        self._families = {}

    def consume(self, statement):
        line, parents = statement.command, statement.parents
        if self.profile == "nxos":
            if not parents and (
                match := re.fullmatch(r"(ip|ipv6) lisp itr(?: map-resolver (\S+))?", line)
            ):
                return self._record("ipv4" if match[1] == "ip" else "ipv6", match[2])
            if line.startswith(("ip lisp ", "ipv6 lisp ", "router lisp")):
                _fail()
            return False
        if not parents and line == "router lisp":
            if self._header_seen:
                _fail()
            self._header_seen = True
            return True
        if parents and parents[0] == "router lisp":
            if len(parents) != 1 or not self._header_seen:
                _fail()
            match = re.fullmatch(r"(ipv4|ipv6) itr(?: map-resolver (\S+))?", line)
            if match is None:
                _fail()
            family, resolver = match.groups()
            return self._record(family, resolver)
        if line.startswith(("ipv4 itr", "ipv6 itr")):
            _fail()
        return False

    def _record(self, family, resolver):
        row = self._families.setdefault(family, {"afi": family})
        if resolver is None:
            if "itr" in row:
                _fail()
            row["itr"] = True
        else:
            value = _resolver(resolver)
            resolvers = row.setdefault("map-resolver", [])
            if value in resolvers or len(resolvers) >= 2:
                _fail()
            resolvers.append(value)
        return True

    def data(self):
        if not self._families:
            if self._header_seen:
                _fail()
            return None
        data = {
            "profile": self.profile,
            "lisp-address-family": [
                self._families[name] for name in ("ipv4", "ipv6") if name in self._families
            ],
        }
        validate(data)
        return data


def render(profile, data):
    if (
        not isinstance(profile, str)
        or profile not in PROFILES
        or not isinstance(data, dict)
        or data.get("profile") != profile
    ):
        _fail()
    validate(data)
    lines = [] if profile == "nxos" else ["router lisp"]
    for row in data["lisp-address-family"]:
        family = row["afi"]
        if profile == "nxos":
            prefix = ("ip" if family == "ipv4" else "ipv6") + " lisp itr"
        else:
            prefix = f" {family} itr"
        if row.get("itr"):
            lines.append(prefix)
        for resolver in row.get("map-resolver", []):
            lines.append(f"{prefix} map-resolver {resolver}")
    return "\n".join(lines) + "\n"
