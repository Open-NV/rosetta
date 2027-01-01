"""Portable static unicast destinations in the default network instance."""

from . import static_fdb
from .model import ConfigError


def take_native(device, platform):
    if "static-fdb" not in device:
        return []
    table = device.pop("static-fdb")
    if platform != table["profile"]:
        raise ConfigError("Supply the matching source profile for static MAC entries")
    ports = {
        row["name"]: row["config"] for row in device.get("interfaces", {}).get("interface", [])
    }
    for entry in table["entry"]:
        if "interface" not in entry:
            raise ConfigError("OpenConfig static MAC entries require one unicast forwarding port")
        port = ports.get(entry["interface"], {})
        if port.get("routed") is not False or "mode" not in port:
            raise ConfigError("Confirm the Layer 2 port and mode before moving a static MAC")
    return table["entry"]


def export(entries):
    result = []
    for row in entries:
        mac = bytes.fromhex(row["mac-address"].replace(".", "")).hex(":")
        keys = {"mac-address": mac, "vlan": row["vlan"]}
        reference = {"config": {"interface": row["interface"]}}
        result.append({**keys, "config": keys, "interface": {"interface-ref": reference}})
    return {"mac-table": {"entries": {"entry": result}}}


def read(table, platform):
    """Keep original port names during the lossless OpenConfig comparison."""
    if platform not in static_fdb.PROFILES:
        raise ConfigError("Specify a supported static MAC target (ios, iosxe, nxos or eos)")
    entries = []
    for row in table["mac-table"]["entries"]["entry"]:
        keys = {"mac-address": row["mac-address"], "vlan": row["vlan"]}
        if row["config"] != keys:
            raise ConfigError("Static MAC keys and configuration disagree")
        interface = row["interface"]["interface-ref"]["config"]["interface"]
        mac = bytes.fromhex(row["mac-address"].replace(":", "")).hex(".", 2)
        entries.append({"mac-address": mac, "vlan": row["vlan"], "interface": interface})
    if not entries:
        raise ConfigError("Expected at least one static MAC entry")
    return entries


def bind(device, entries, platform, names):
    if entries:
        device["static-fdb"] = {
            "profile": platform,
            "entry": [
                {**row, "interface": names.get(row["interface"], row["interface"])}
                for row in entries
            ],
        }
