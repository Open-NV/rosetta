"""Compare a saved IOS XE show interface sample with one Ethernet tunnel."""

from __future__ import annotations

import re
from ipaddress import ip_address, ip_interface

from . import iosxe_eogre
from .model import ROOT, ConfigError
from .parsers import parse

_HEADER = re.compile(
    r"Tunnel([1-9][0-9]{0,4}) is (up|down|administratively down)(?:, line protocol is (up|down))?"
)
_LABELS = {
    "Hardware is": ("hardware", r"Tunnel"),
    "Internet address is": ("address", r"[0-9.]+/[0-9]{1,2}"),
    "Tunnel source": ("source", r"[0-9a-fA-F:.]+"),
    "Tunnel MAC address": ("mac", r"[0-9a-fA-F]{4}(?:\.[0-9a-fA-F]{4}){2}"),
    "Tunnel Vlan-id": ("vlan", r"[0-9]{1,4}"),
    "Tunnel protocol/transport": ("mode", r"Ethernet-GRE/(?:IP|IPv6)"),
    "Key": (
        "key",
        r"0x[0-9a-fA-F]{1,8}(?:, sequencing (?:enabled|disabled)(?: Checksumming of packets (?:enabled|disabled))?)?",
    ),
}


def _fail():
    raise ConfigError("Invalid IOS XE EoGRE status input")


def _parse_status(text: str) -> dict:
    if type(text) is not str or len(text) > 65536:
        _fail()
    text = text.replace("\r\n", "\n")
    if re.search(r"[^\t\n\x20-\x7e]", text):
        _fail()
    lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    header = _HEADER.fullmatch(lines[0]) if lines else None
    if header is None or int(header[1]) > 65535:
        _fail()
    result = {"id": int(header[1]), "state": header[2], "line": header[3]}
    for line in lines[1:]:
        if re.match(
            r"^(?:Tunnel\s*\d+ is |\S+ is (?:up|down|administratively down)\b)", line, re.I
        ):
            _fail()
        # IOS XE prints the key either after the transport or on its own line.
        if line.startswith("Tunnel protocol/transport "):
            line = line.replace(" Key ", "\nKey ", 1)
        for field in line.splitlines():
            for label, (name, pattern) in _LABELS.items():
                if not field.lower().startswith(label.lower()):
                    continue
                value = field.removeprefix(label + " ")
                if name in result or not re.fullmatch(pattern, value):
                    _fail()
                result[name] = value
                break
    if "hardware" not in result:
        _fail()
    try:
        if "source" in result:
            result["source"] = str(ip_address(result["source"]))
        if "address" in result:
            result["address"] = str(ip_interface(result["address"]))
        if "mode" in result:
            result["mode"] = "ipv4" if result["mode"].endswith("/IP") else "ipv6"
        if "key" in result:
            result["key"] = int(result["key"].split(",")[0], 16)
        if "vlan" in result:
            result["vlan"] = int(result["vlan"])
            if not 1 <= result["vlan"] <= 4094:
                _fail()
        if "mac" in result:
            result["mac"] = result["mac"].lower()
    except ValueError:
        raise ConfigError("Invalid IOS XE EoGRE status input") from None
    return result


def check(native: str, status: str) -> dict:
    """Report only issue codes. A matching sample cannot prove forwarding."""
    try:
        observed = _parse_status(status)
        interfaces = parse("iosxe", native)[ROOT].get("interfaces", {}).get("interface", [])
        ports = [row["config"] for row in interfaces]
    except ConfigError:
        raise ConfigError("Invalid IOS XE EoGRE status input") from None
    name = f"Tunnel{observed['id']}"
    tunnels = {port["name"]: port for port in ports if "iosxe-eogre" in port}
    if not tunnels:
        _fail()
    issues = []
    if name not in tunnels:
        issues.append("tunnel-id-mismatch")
    else:
        cfg = tunnels[name]
        tunnel = cfg["iosxe-eogre"]
        if cfg.get("enabled") is False:
            issues.append("configured-shutdown")
        if observed["state"] != "up" or observed["line"] == "down":
            issues.append("interface-not-up")
        if observed["line"] is None:
            issues.append("line-protocol-unverified")
        expected = {
            "mode": tunnel["transport"],
            "key": tunnel["tunnel-key"],
            "vlan": tunnel["vlan-id"],
        }
        if "virtual-mac" in tunnel:
            expected["mac"] = tunnel["virtual-mac"]
        if "address-client" in cfg:
            issues.append("dhcp-address-unverified")
        else:
            expected["address"] = cfg["address"][0]
        index = iosxe_eogre.source_index(ports)
        sources = iosxe_eogre.source_addresses(tunnel, index)
        if len(sources) != 1 or iosxe_eogre.source_findings(tunnel, index):
            issues.append("source-interface-unverified")
        if len(sources) == 1:
            expected["source"] = next(iter(sources))
        for field, value in expected.items():
            if field not in observed:
                issues.append(field + "-unverified")
            elif observed[field] != value:
                issues.append(field + "-mismatch")
    return {
        "consistent": not issues,
        "issues": issues,
        "unverified": ["peer-reachability", "ethernet-frame-forwarding"],
        "forwarding_proven": False,
    }
