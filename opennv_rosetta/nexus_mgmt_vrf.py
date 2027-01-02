"""NX-OS DNS clients. The enclosing VRF owns the client. use-vrf selects a fallback."""

import re
from itertools import groupby

from .model import ConfigError, ip

VRF = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}")
SOURCE = re.compile(
    r"(?:loopback\d+|mgmt\d+|vlan\d+|port-channel\d+|Ethernet\d+(?:/\d+){1,2}(?:\.\d+)?)",
    re.I | re.ASCII,
)
NXOS_KEYS = {
    "nxos-name-server",
    "nxos-lookup-enabled",
    "nxos-domain-vrf",
    "nxos-search-vrf",
    "nxos-dns-source",
}


def _vrf(value):
    if not isinstance(value, str) or not VRF.fullmatch(value) or value.lower() == "all":
        raise ConfigError("Invalid NX-OS DNS resolver VRF")
    return value


def _address_list(values):
    if not isinstance(values, list) or not 1 <= len(values) <= 6:
        raise ConfigError("NX-OS DNS client needs one to six name servers")
    addresses = [ip(value) for value in values]
    if len(set(addresses)) != len(addresses):
        raise ConfigError("Duplicate NX-OS DNS name server")
    return addresses


def _once(config, field, value):
    if field in config:
        raise ConfigError("Duplicate NX-OS DNS setting")
    config[field] = value


def consume(config, line):
    if line in ("ip domain-lookup", "no ip domain-lookup"):
        _once(config, "nxos-lookup-enabled", not line.startswith("no "))
        return True
    if domain := re.fullmatch(r"ip domain-(name|list) (\S+)(?: use-vrf (\S+))?", line):
        kind, value, vrf = domain.groups()
        if kind == "name":
            _once(config, "domain-name", value)
            if vrf:
                config["nxos-domain-vrf"] = _vrf(vrf)
        else:
            search = config.setdefault("domain-search", [])
            if value in search:
                raise ConfigError("Repeated NX-OS search suffix")
            search.append(value)
            if vrf:
                config.setdefault("nxos-search-vrf", []).append({"suffix": value, "vrf": _vrf(vrf)})
        return True
    if not line.startswith("ip name-server "):
        return False
    fields = line.split()[2:]
    vrf = source = None
    if len(fields) >= 2 and fields[-2] == "use-vrf":
        vrf = _vrf(fields.pop())
        fields.pop()
    if len(fields) >= 2 and fields[-2] == "source-interface":
        source = fields.pop()
        fields.pop()
        if not SOURCE.fullmatch(source):
            raise ConfigError("Invalid NX-OS DNS source interface")
    addresses = _address_list(fields)
    if vrf is None:
        if config.get("nxos-name-server"):
            raise ConfigError("Cannot combine scoped and unscoped NX-OS DNS name servers")
        config["name-server"] = _address_list(config.get("name-server", []) + addresses)
    else:
        if config.get("name-server"):
            raise ConfigError("Cannot combine scoped and unscoped NX-OS DNS name servers")
        rows = config.setdefault("nxos-name-server", [])
        row = next((item for item in rows if item["vrf"] == vrf), None)
        if row is not None and rows[-1] is not row:
            raise ConfigError("Noncontiguous NX-OS DNS resolver VRF entries")
        _address_list([addr for item in rows for addr in item["address"]] + addresses)
        if row is None:
            row = {"vrf": vrf, "address": []}
            rows.append(row)
        row["address"].extend(addresses)
    if source:
        config.setdefault("nxos-dns-source", []).extend(
            {"address": addr, "source-interface": source} for addr in addresses
        )
    return True


def validate(config):
    if "nxos-domain-vrf" in config:
        _vrf(config["nxos-domain-vrf"])
        if "domain-name" not in config:
            raise ConfigError("Missing default domain for NX-OS fallback VRF")
    for row in config.get("nxos-search-vrf", []):
        _vrf(row["vrf"])
        if row["suffix"] not in config.get("domain-search", []):
            raise ConfigError("Missing NX-OS search suffix for fallback VRF")
    rows = config.get("nxos-name-server", [])
    if not isinstance(rows, list) or ("nxos-name-server" in config and not rows):
        raise ConfigError("Invalid NX-OS scoped DNS name-server rows")
    if rows and config.get("name-server"):
        raise ConfigError("Cannot combine scoped and unscoped NX-OS DNS name servers")
    seen_vrfs = set()
    addresses = list(config.get("name-server", []))
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"vrf", "address"}:
            raise ConfigError("Invalid NX-OS scoped DNS name-server row")
        vrf = _vrf(row["vrf"])
        if vrf in seen_vrfs:
            raise ConfigError("Duplicate NX-OS DNS resolver VRF")
        seen_vrfs.add(vrf)
        if row["address"] != _address_list(row["address"]):
            raise ConfigError("Use canonical NX-OS DNS IP addresses")
        addresses.extend(row["address"])
    if addresses and config.keys() & NXOS_KEYS:
        _address_list(addresses)
    for source in config.get("nxos-dns-source", []):
        if source["address"] not in addresses or not SOURCE.fullmatch(source["source-interface"]):
            raise ConfigError("Invalid or unbound NX-OS DNS source interface")


def render(config):
    """Group adjacent server addresses with the same source and fallback VRF."""
    validate(config)
    sources = {r["address"]: r["source-interface"] for r in config.get("nxos-dns-source", [])}
    groups = []
    if "name-server" in config:
        groups.append((_address_list(config["name-server"]), None))
    groups.extend((row["address"], row["vrf"]) for row in config.get("nxos-name-server", []))
    lines = []
    for addresses, vrf in groups:
        # Preserve order even if two separated blocks have the same source.
        for source, values in groupby(addresses, sources.get):
            line = "ip name-server " + " ".join(values)
            if source:
                line += " source-interface " + source
            if vrf:
                line += " use-vrf " + vrf
            lines.append(line)
    return lines


def client_lines(config):
    lines = []
    if "domain-name" in config:
        value = "ip domain-name " + config["domain-name"]
        if "nxos-domain-vrf" in config:
            value += " use-vrf " + config["nxos-domain-vrf"]
        lines.append(value)
    vrfs = {row["suffix"]: row["vrf"] for row in config.get("nxos-search-vrf", [])}
    for suffix in config.get("domain-search", []):
        value = "ip domain-list " + suffix
        if suffix in vrfs:
            value += " use-vrf " + vrfs[suffix]
        lines.append(value)
    lines.extend(render(config))
    if "nxos-lookup-enabled" in config:
        lines.append(("" if config["nxos-lookup-enabled"] else "no ") + "ip domain-lookup")
    return lines
