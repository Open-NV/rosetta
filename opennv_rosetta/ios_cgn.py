"""Global carrier-grade NAT, paired-address pooling and bulk logging on IOS XE."""

from __future__ import annotations

import re
from ipaddress import IPv4Address, IPv4Network

from .model import ConfigError

PROFILES = {"iosxe"}
KEY = "ios-cgn"
_MODE = re.compile(r"ip nat settings mode (cgn|default)")
_PAP = re.compile(
    r"ip nat settings pap(?: limit (30|60|120|250|500|1000))?"
    r"(?: (bpa)(?: set-size (64|128|256|512|1024|2048))?"
    r"(?: step-size (1|2|4|8))?(?: (single-set))?)?"
)
_EXPORT = re.compile(
    r"ip nat log translations flow-export v9 udp destination ([0-9.]+) ([1-9][0-9]{0,4})"
)
# Cisco's guide lists maximum step sizes by the explicit PAP limit. The
# command reference independently restricts the literal step-size token.
MAX_STEPS = {30: 2, 60: 4, 120: 8, 250: 4, 500: 8, 1000: 16}


def _require(condition: bool, message: str = "Invalid IOS XE CGN configuration") -> None:
    if not condition:
        raise ConfigError(message)


class Projection:
    def __init__(self, profile: str):
        _require(isinstance(profile, str) and profile in PROFILES)
        self.settings = {"profile": profile}

    def consume(self, statement) -> bool:
        command = statement.command
        if not re.match(
            r"(?:no )?ip nat (?:settings (?:mode|pap)|log translations flow-export)(?:\s|$)",
            command,
        ):
            return False
        _require(not statement.parents, "Expected global IOS XE NAT configuration scope")
        if m := _MODE.fullmatch(command):
            key, value = "mode", m[1]
        elif command == "no ip nat settings pap":
            key, value = "paired-address-pooling", {"enabled": False}
        elif m := _PAP.fullmatch(command):
            key, value = "paired-address-pooling", {"enabled": True}
            if m[1]:
                value["limit"] = int(m[1])
            if m[2]:
                bulk = {}
                if m[3]:
                    bulk["set-size"] = int(m[3])
                if m[4]:
                    bulk["step-size"] = int(m[4])
                if m[5]:
                    bulk["single-set"] = True
                value["bulk-port-allocation"] = bulk
        elif m := _EXPORT.fullmatch(command):
            key, value = "flow-export", {"address": m[1], "port": int(m[2])}
        else:
            raise ConfigError("Unsupported IOS XE NAT setting or exporter")
        _require(key not in self.settings, "Repeated NAT setting")
        self.settings[key] = value
        return True

    def data(self) -> dict | None:
        return validate(self.settings) if len(self.settings) > 1 else None


def _validate_pap(pap, mode):
    _require(isinstance(pap, dict) and not set(pap) - {"enabled", "limit", "bulk-port-allocation"})
    _require(type(pap.get("enabled")) is bool and (pap["enabled"] or len(pap) == 1))
    if "limit" in pap:
        _require(type(pap["limit"]) is int and pap["limit"] in MAX_STEPS)
    if "bulk-port-allocation" not in pap:
        return
    _require(mode != "default", "Bulk port allocation requires CGN mode")
    bulk = pap["bulk-port-allocation"]
    _require(isinstance(bulk, dict) and not set(bulk) - {"set-size", "step-size", "single-set"})
    if "set-size" in bulk:
        _require(
            type(bulk["set-size"]) is int and bulk["set-size"] in (64, 128, 256, 512, 1024, 2048)
        )
    if "step-size" in bulk:
        step = bulk["step-size"]
        _require(type(step) is int and step in (1, 2, 4, 8))
        if "limit" in pap:
            _require(step <= MAX_STEPS[pap["limit"]], "Step exceeds the maximum for this PAP limit")
    if "single-set" in bulk:
        _require(bulk["single-set"] is True)


def validate(data: dict) -> dict:
    _require(
        isinstance(data, dict)
        and data.get("profile") == "iosxe"
        and len(data) > 1
        and not set(data) - {"profile", "mode", "paired-address-pooling", "flow-export"}
    )
    if "mode" in data:
        _require(data["mode"] in ("cgn", "default"))
    if "paired-address-pooling" in data:
        _validate_pap(data["paired-address-pooling"], data.get("mode"))
    if "flow-export" in data:
        export = data["flow-export"]
        _require(isinstance(export, dict) and set(export) == {"address", "port"})
        _require(type(export["port"]) is int and 1 <= export["port"] <= 65535)
        _require(isinstance(export["address"], str))
        try:
            address = IPv4Address(export["address"])
        except ValueError:
            raise ConfigError("Invalid CGN collector address") from None
        _require(
            not (
                address.is_multicast
                or address.is_unspecified
                or address.is_loopback
                or str(address) == "255.255.255.255"
            )
        )
    return data


def validate_mappings(data, nat):
    """Catch an explicit mismatch even when both fragments validate separately."""
    if nat:
        _require(nat["profile"] == "iosxe", "Incompatible NAT profiles")
    if "bulk-port-allocation" in data.get("paired-address-pooling", {}):
        _require(
            not any(
                "interface" in row and row.get("overload") for row in nat.get("dynamic-mapping", [])
            ),
            "Bulk port allocation is incompatible with interface overload",
        )
        used = {row.get("pool") for row in nat.get("dynamic-mapping", [])}
        _require(
            not any("global-interface" in row for row in nat.get("static-mapping", [])),
            "Cannot check an interface address against a bulk port allocation pool",
        )
        static = {
            IPv4Network((row["global-address"], row.get("network-prefix-length", 32)))
            for row in nat.get("static-mapping", [])
        }
        for pool in nat.get("address-pool", []):
            if pool["name"] in used:
                first, last = IPv4Address(pool["first"]), IPv4Address(pool["last"])
                _require(
                    not any(
                        first <= block.broadcast_address and block.network_address <= last
                        for block in static
                    ),
                    "Static translation overlaps a bulk port allocation pool",
                )


def render(profile: str, data: dict) -> str:
    _require(profile == "iosxe", "CGN settings require autonomous IOS XE")
    validate(data)
    lines = []
    if "mode" in data:
        lines.append("ip nat settings mode " + data["mode"])
    if pap := data.get("paired-address-pooling"):
        line = ("" if pap["enabled"] else "no ") + "ip nat settings pap"
        if "limit" in pap:
            line += f" limit {pap['limit']}"
        if "bulk-port-allocation" in pap:
            bulk = pap["bulk-port-allocation"]
            line += " bpa"
            for key in ("set-size", "step-size"):
                if key in bulk:
                    line += f" {key} {bulk[key]}"
            if bulk.get("single-set"):
                line += " single-set"
        lines.append(line)
    if target := data.get("flow-export"):
        lines.append(
            f"ip nat log translations flow-export v9 udp destination {target['address']} {target['port']}"
        )
    return "\n".join(lines) + "\n"
