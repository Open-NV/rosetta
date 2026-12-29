"""Narrow IOS XR app hosting Linux networking traffic protection projection."""

from __future__ import annotations

import re

from .model import ConfigError
from .native import Statement

PROFILES = {"iosxr"}
_PATH = ("linux networking", "vrf default", "address-family ipv4", "protection")
_INTERFACE = re.compile(r"HundredGigE(?:0|[1-9][0-9]*)(?:/(?:0|[1-9][0-9]*)){3}")
_SERVICE = re.compile(r"protocol (tcp|udp) local-port ([1-9][0-9]{0,4}) default-action deny")
_PERMIT = re.compile(rf"permit interface ({_INTERFACE.pattern})")


def _fail() -> None:
    raise ConfigError("Invalid or unsupported IOS XR Linux traffic protection setting")


def _valid_interface(name: object) -> bool:
    return isinstance(name, str) and bool(_INTERFACE.fullmatch(name))


def validate(data):
    if (
        not isinstance(data, dict)
        or set(data) != {"profile", "linux-protected-service"}
        or data["profile"] != "iosxr"
    ):
        _fail()
    rows = data["linux-protected-service"]
    if not isinstance(rows, list) or not rows:
        _fail()
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {
            "protocol",
            "local-port",
            "default-action",
            "permit-interface",
        }:
            _fail()
        protocol, port, action, interfaces = (
            row[k] for k in ("protocol", "local-port", "default-action", "permit-interface")
        )
        if (
            not isinstance(protocol, str)
            or protocol not in {"tcp", "udp"}
            or type(port) is not int
            or not 1 <= port <= 65535
            or action != "deny"
        ):
            _fail()
        key = (protocol, port)
        if key in seen:
            _fail()
        seen.add(key)
        if (
            not isinstance(interfaces, list)
            or not interfaces
            or not all(_valid_interface(i) for i in interfaces)
            or len(interfaces) != len(set(interfaces))
        ):
            _fail()


class Projection:
    def __init__(self, profile: str):
        if profile != "iosxr":
            _fail()
        self.profile = profile
        self.rows = {}
        self.depth = 0

    def consume(self, statement: Statement) -> bool:
        c, p = statement.command, statement.parents
        if not c.startswith("linux networking") and (not p or p[0] != _PATH[0]):
            return False
        # A single running-config subtree owns these services. A second,
        # empty parent would otherwise disappear when the tree is rendered.
        if len(p) < len(_PATH):
            if len(p) != self.depth or p != _PATH[: self.depth] or c != _PATH[self.depth]:
                _fail()
            self.depth += 1
            return True
        if self.depth != len(_PATH) or p[:4] != _PATH or len(p) > 5:
            _fail()
        service = _SERVICE.fullmatch(c if len(p) == 4 else p[4])
        if not service:
            _fail()
        key = service[1], int(service[2])
        if len(p) == 4:
            if key[1] > 65535 or key in self.rows:
                _fail()
            self.rows[key] = {}
        else:
            permit = _PERMIT.fullmatch(c)
            if not permit or key not in self.rows or permit[1] in self.rows[key]:
                _fail()
            self.rows[key][permit[1]] = None
        return True

    def data(self):
        if not self.rows:
            if self.depth:
                _fail()
            return None
        result = {
            "profile": self.profile,
            "linux-protected-service": [
                {
                    "protocol": p,
                    "local-port": port,
                    "default-action": "deny",
                    "permit-interface": list(interfaces),
                }
                for (p, port), interfaces in self.rows.items()
            ],
        }
        validate(result)
        return result


def render(profile, data):
    if profile != "iosxr":
        _fail()
    validate(data)
    lines = ["linux networking", " vrf default", "  address-family ipv4", "   protection"]
    for row in data["linux-protected-service"]:
        lines.append(
            f"    protocol {row['protocol']} local-port {row['local-port']} default-action deny"
        )
        lines.extend(f"     permit interface {i}" for i in row["permit-interface"])
        lines.append("     !")
    lines.extend(("    !", "   !", "  !", " !", "!"))
    return "\n".join(lines) + "\n"
