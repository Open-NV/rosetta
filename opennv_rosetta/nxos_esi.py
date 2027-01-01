"""NX-OS EVPN Ethernet segments, including inherited Type 3 identifiers."""

from __future__ import annotations

import re
from ipaddress import IPv4Address

from .model import ConfigError

_MAC = r"(?:[0-9a-fA-F]{4}\.){2}[0-9a-fA-F]{4}"
_TYPE_ZERO = r"00[0-9a-fA-F]{2}(?:\.[0-9a-fA-F]{4}){4}"
_CORE = r"(?i:Ethernet)[1-9][0-9]*/[1-9][0-9]*(?:/[1-9][0-9]*)?"
_PORT = r"(?i:port-channel) ?([1-9][0-9]{0,4})"
_GLOBAL = {
    "esi-system-mac": "system-mac",
    "esi-df-election-mode": "df-election mode",
    "esi-df-election-time": "df-election time",
    "esi-ead-evi-route": "ead-evi route",
    "esi-delay-restore": "ethernet-segment delay-restore time",
    "esi-frr-source": "frr anycast source-ip",
}
FIELDS = {*_GLOBAL, "esi-core-interface", "evpn-multihoming", "cisco-esi-interface"}


def _require(ok):
    if not ok:
        raise ConfigError("Invalid or inconsistent NX-OS EVPN multihoming settings")


def _number(value, maximum):
    _require(re.fullmatch(r"0|[1-9][0-9]*", value) and len(value) <= len(str(maximum)))
    _require(int(value) <= maximum)
    return int(value)


def _identifier(command):
    if m := re.fullmatch(r"esi (" + _TYPE_ZERO + ")", command):
        return {"type-0": m[1]}
    m = re.fullmatch(r"esi system-mac(?: (" + _MAC + r"))?(?: ([0-9]+))?", command)
    _require(m)
    value = {"system-mac": m[1]} if m[1] else {}
    if m[2] is None:
        value["use-port-number"] = True
    else:
        value["discriminator"] = _number(m[2], 16777215)
    return value


def consume(data, pending, parents, command):
    if not parents and command == "evpn multihoming":
        _require("evpn-multihoming" not in data)
        data["evpn-multihoming"] = [None]
        return True
    if parents == ("evpn multihoming",):
        for key, prefix in _GLOBAL.items():
            if command == prefix and key == "esi-ead-evi-route":
                value = [None]
            elif command.startswith(prefix + " "):
                value = command[len(prefix) + 1 :]
                if key == "esi-delay-restore":
                    value = _number(value, 1000)
            else:
                continue
            _require(key not in data)
            data[key] = value
            return True
        return False
    if not parents:
        return False
    if len(parents) == 1 and command == "evpn multihoming core-tracking":
        # Match the device parser's canonical spelling for "ethernet 1/1".
        parent = re.sub(r"^interface (?i:ethernet) ", "interface Ethernet", parents[0])
        m = re.fullmatch("interface (" + _CORE + ")", parent)
        _require(m)
        data.setdefault("esi-core-interface", []).append(m[1])
        return True
    port = re.fullmatch("interface " + _PORT, parents[0])
    if port and len(parents) == 1 and command == "ethernet-segment":
        _require(port[1] not in pending)
        pending.add(port[1])
        return True
    if port and parents[1:] == ("ethernet-segment",) and command.startswith("esi "):
        _require(port[1] in pending)
        pending.remove(port[1])
        data.setdefault("cisco-esi-interface", []).append(
            {"name": "port-channel" + port[1], **_identifier(command)}
        )
        return True
    return False


def effective(data, row):
    """Resolve inheritance only for comparison. Preserve explicit CLI choices."""
    if "type-0" in row:
        return row["type-0"].replace(".", "").lower()
    mac = row.get("system-mac", data.get("esi-system-mac"))
    _require(isinstance(mac, str) and re.fullmatch(_MAC, mac))
    disc = row.get("discriminator")
    if disc is None:
        disc = int(re.fullmatch(_PORT, row["name"])[1])
    return "03" + mac.replace(".", "").lower() + f"{disc:06x}"


def validate(data):
    if not data.keys() & FIELDS:
        return
    _require(data["profile"] == "nxos" and data.get("evpn-multihoming") == [None])
    for key, pattern in (
        ("esi-system-mac", _MAC),
        ("esi-df-election-mode", "modulo"),
        ("esi-df-election-time", r"(?:[12](?:\.[0-9])?|3(?:\.0)?)"),
    ):
        if key in data:
            _require(isinstance(data[key], str) and re.fullmatch(pattern, data[key]))
    if "esi-ead-evi-route" in data:
        _require(data["esi-ead-evi-route"] == [None])
    if "esi-delay-restore" in data:
        seconds = data["esi-delay-restore"]
        _require(type(seconds) is int and 30 <= seconds <= 1000)
    if "esi-frr-source" in data:
        addr = data["esi-frr-source"]
        _require(isinstance(addr, str))
        try:
            value = IPv4Address(addr)
        except ValueError:
            raise ConfigError("Expected a unicast IPv4 fast reroute source") from None
        _require(
            not (
                value.is_unspecified or value.is_multicast or value.is_loopback or value.is_reserved
            )
        )
    if "esi-core-interface" in data:
        names = data["esi-core-interface"]
        _require(
            isinstance(names, list)
            and names
            and all(isinstance(n, str) and re.fullmatch(_CORE, n) for n in names)
        )
        _require(len({n.casefold() for n in names}) == len(names))
    if "cisco-esi-interface" not in data:
        return
    ports = data["cisco-esi-interface"]
    _require(isinstance(ports, list) and ports)
    seen_ports, seen_segments = set(), set()
    for row in ports:
        _require(isinstance(row, dict) and isinstance(row.get("name"), str))
        port = re.fullmatch(_PORT, row["name"])
        _require(port and port[1] not in seen_ports)
        seen_ports.add(port[1])
        if "type-0" in row:
            _require(row.keys() == {"name", "type-0"} and isinstance(row["type-0"], str))
            _require(
                re.fullmatch(_TYPE_ZERO, row["type-0"])
                and row["type-0"] != "0000.0000.0000.0000.0000"
            )
        else:
            _require(row.keys() <= {"name", "system-mac", "discriminator", "use-port-number"})
            _require(("discriminator" in row) != ("use-port-number" in row))
            if "discriminator" in row:
                _require(
                    type(row["discriminator"]) is int and 0 <= row["discriminator"] <= 16777215
                )
            else:
                _require(row["use-port-number"] is True)
        segment = effective(data, row)
        _require(segment not in seen_segments)
        seen_segments.add(segment)


def validate_device(device):
    data = device["cisco-nve"]
    if "evpn-multihoming" not in data:
        return
    if "multi-chassis" in device:
        raise ConfigError("NX-OS ESI multihoming conflicts with vPC configuration")
    ports = {
        row["name"].casefold(): row["config"]
        for row in device.get("interfaces", {}).get("interface", [])
    }
    for row in data.get("cisco-esi-interface", []):
        cfg = ports.get(row["name"].casefold(), {})
        _require(cfg.get("routed") is not True and not cfg.keys() & {"address", "vrf", "dot1q"})
    for name in data.get("esi-core-interface", []):
        cfg = ports.get(name.casefold(), {})
        _require(
            cfg.get("routed") is not False
            and not cfg.keys() & {"mode", "access-vlan", "trunk-allowed", "channel-group"}
        )


def definitions(data):
    if "evpn-multihoming" not in data:
        return []
    lines = ["evpn multihoming"]
    for key, prefix in _GLOBAL.items():
        if key in data:
            suffix = "" if key == "esi-ead-evi-route" else " " + str(data[key])
            lines.append(" " + prefix + suffix)
    return lines


def identifier(row):
    if "type-0" in row:
        return "esi " + row["type-0"]
    words = ["esi system-mac"]
    if "system-mac" in row:
        words.append(row["system-mac"])
    if "discriminator" in row:
        words.append(str(row["discriminator"]))
    return " ".join(words)
