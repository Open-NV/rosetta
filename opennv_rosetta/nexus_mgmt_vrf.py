"""NX-OS DNS name-server entries with an explicit resolver VRF.

This module models only ``ip name-server ... use-vrf ...``. Unscoped resolver
entries remain in the common system name-server field.
"""

import re

from .model import ConfigError, ip

VRF = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}")


def _vrf(value):
    if not isinstance(value, str) or not VRF.fullmatch(value) or value.lower() == "all":
        raise ConfigError("Invalid NX-OS DNS resolver VRF")
    return value


def _address_list(values):
    if not isinstance(values, list) or not 1 <= len(values) <= 6:
        raise ConfigError("NX-OS DNS resolver VRF needs one to six name servers")
    addresses = [ip(value) for value in values]
    if len(set(addresses)) != len(addresses):
        raise ConfigError("Duplicate NX-OS DNS name server")
    return addresses


def consume(config, line):
    """Consume one NX-OS explicitly scoped name-server command.

    Returns False for unrelated commands. Malformed `ip name-server` commands
    that mention `use-vrf` raise instead of falling through to the generic
    resolver parser.
    """
    if not line.startswith("ip name-server ") or " use-vrf" not in line:
        return False
    match = re.fullmatch(r"ip name-server (.+) use-vrf (\S+)", line)
    if not match:
        raise ConfigError("Malformed NX-OS scoped DNS name-server command")
    addresses = _address_list(match[1].split())
    vrf = _vrf(match[2])
    rows = config.setdefault("nxos-name-server", [])
    row = next((item for item in rows if item["vrf"] == vrf), None)
    if row is not None and (not rows or rows[-1] is not row):
        raise ConfigError("Noncontiguous NX-OS DNS resolver VRF entries")
    common = config.get("name-server", [])
    if common:
        raise ConfigError("Cannot combine scoped and unscoped NX-OS DNS name servers")
    all_scoped = [address for item in rows for address in item["address"]]
    if set(addresses) & set(all_scoped):
        raise ConfigError("Duplicate NX-OS DNS name server across VRF scopes")
    if len(all_scoped) + len(addresses) > 6:
        raise ConfigError("NX-OS DNS configuration exceeds six name servers")
    if row is None:
        row = {"vrf": vrf, "address": []}
        rows.append(row)
    row["address"].extend(addresses)
    return True


def validate(config):
    rows = config.get("nxos-name-server", [])
    if not isinstance(rows, list):
        raise ConfigError("Invalid NX-OS scoped DNS name-server rows")
    if not rows:
        if "nxos-name-server" in config:
            raise ConfigError("Empty NX-OS DNS fallback list")
        return
    if config.get("name-server"):
        raise ConfigError("Cannot combine scoped and unscoped NX-OS DNS name servers")
    seen_vrfs = set()
    seen_addresses = set()
    total_addresses = 0
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"vrf", "address"}:
            raise ConfigError("Invalid NX-OS scoped DNS name-server row")
        vrf = _vrf(row["vrf"])
        if vrf in seen_vrfs:
            raise ConfigError("Duplicate NX-OS DNS resolver VRF")
        seen_vrfs.add(vrf)
        if row["address"] != _address_list(row["address"]):
            raise ConfigError("Use canonical NX-OS DNS IP addresses")
        if seen_addresses.intersection(row["address"]):
            raise ConfigError("Duplicate NX-OS DNS name server across VRF scopes")
        seen_addresses.update(row["address"])
        total_addresses += len(row["address"])
    if total_addresses > 6:
        raise ConfigError("NX-OS DNS configuration exceeds six name servers")


def render(config):
    validate(config)
    return [
        "ip name-server " + " ".join(row["address"]) + " use-vrf " + row["vrf"]
        for row in config.get("nxos-name-server", [])
    ]
