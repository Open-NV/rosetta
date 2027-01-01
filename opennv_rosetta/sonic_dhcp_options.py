"""SONiC DHCP customized-option checks against the enabled-server scope.

The catalog and generator come from sonic-net/sonic-buildimage revision
07b0b1a0c25ee58a97959932c46ac11afcce4982, under src/sonic-dhcp-utilities/
dhcp_utilities/dhcpservd. See docs/sonic-dhcp.md for the lab results.
Only codes accepted by that generator are listed here.
"""

from __future__ import annotations

import ipaddress
import re

# Runtime-supported standard options and their expected wire types. The
# formal YANG model admits a narrower set of explicit type overrides.
_STANDARD_TYPES = {
    **dict.fromkeys((63, 77, 99), "binary"),
    **dict.fromkeys((19, 20, 27, 29, 30, 31, 34, 36, 39), "boolean"),
    **dict.fromkeys(
        (
            4,
            5,
            6,
            7,
            8,
            9,
            10,
            11,
            16,
            21,
            28,
            32,
            33,
            41,
            42,
            44,
            45,
            48,
            49,
            54,
            65,
            68,
            69,
            70,
            71,
            72,
            73,
            74,
            75,
            76,
            85,
            89,
            112,
            136,
            138,
        ),
        "ipv4-address",
    ),
    **dict.fromkeys(
        (14, 17, 18, 40, 47, 56, 60, 62, 64, 66, 67, 86, 87, 98, 100, 101, 113, 114),
        "string",
    ),
    **dict.fromkeys((13, 22, 25, 26, 57, 93, 117), "uint16"),
    **dict.fromkeys((24, 35, 38, 108, 125), "uint32"),
    **dict.fromkeys((23, 37, 46, 52, 116), "uint8"),
}
_CUSTOM_CODES = frozenset(
    (*range(147, 150), *range(163, 175), *range(178, 208), *range(214, 220), 222, 223)
)
_CUSTOM_TYPES = frozenset(
    {"binary", "boolean", "ipv4-address", "string", "uint8", "uint16", "uint32"}
)
_UINT = re.compile(r"[0-9]+\Z", re.ASCII)


def _valid_value(value: object, kind: str) -> bool:
    if not isinstance(value, str):
        return False
    if kind == "string":
        return len(value) <= 253
    if kind == "boolean":
        return value in {"true", "false"}
    if kind == "binary":
        return (
            bool(value)
            and len(value) % 2 == 0
            and all(c in "0123456789abcdefABCDEF" for c in value)
        )
    if kind == "ipv4-address":
        try:
            return ipaddress.ip_address(value).version == 4
        except ValueError:
            return False
    if kind.startswith("uint") and _UINT.fullmatch(value):
        bits = int(kind[4:])
        return int(value) <= (1 << bits) - 1
    return False


def issues(cfg: dict, server: dict) -> set[str]:
    """Return option issue codes for one enabled typed VLAN server row."""
    if server.get("state") != "enabled":
        return set()
    referenced = set(server.get("customized-options", []))
    options = {
        row["name"]: row for row in cfg.get("custom-option", []) if row.get("name") in referenced
    }
    problems: set[str] = set()
    ids: set[int] = set()
    for row in options.values():
        code = row["id"]
        expected = _STANDARD_TYPES.get(code)
        custom = code in _CUSTOM_CODES
        if expected is None and not custom:
            problems.add("sonic-dhcp-option-unsupported")
            continue
        if code in ids:
            problems.add("sonic-dhcp-option-duplicate-code")
        ids.add(code)
        if expected is not None:
            if "type" in row and row["type"] != expected:
                problems.add("sonic-dhcp-option-type-mismatch")
            effective_type = expected
        else:
            effective_type = row.get("type", "string")
            if effective_type not in _CUSTOM_TYPES:
                problems.add("sonic-dhcp-option-type-mismatch")
                continue
        if not _valid_value(row["value"], effective_type):
            problems.add("sonic-dhcp-option-value-invalid")
    return problems
