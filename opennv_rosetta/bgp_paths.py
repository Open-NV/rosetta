"""Profile-specific BGP decision knobs, ECMP limits and Add-Path capabilities."""

from __future__ import annotations

import re

from .bgp_controls import decimal
from .model import ConfigError

# Router process and unicast address-family scopes are deliberately independent.
CLI_FLAGS = {
    "always-compare-med": "bgp always-compare-med",
    "deterministic-med": "bgp deterministic-med",
    "missing-med-worst": "bgp bestpath med missing-as-worst",
    "multipath-relax": "bgp bestpath as-path multipath-relax",
    "compare-router-id": "bgp bestpath compare-routerid",
}
SONIC_FIELDS = {
    "always_compare_med": "always-compare-med",
    "deterministic_med": "deterministic-med",
    "med_missing_as_worst": "missing-med-worst",
    "med_confed": "med-confederation",
}
MED = {"always-compare-med", "deterministic-med", "missing-med-worst"}
PROCESS = {
    "ios": MED,
    "iosxe": MED,
    "iosxe_sdwan": set(CLI_FLAGS),
    "eos": {"multipath-relax", "maximum-paths", "ecmp-limit"},
    "sonic": set(SONIC_FIELDS.values()),
}
FAMILY = {
    "iosxe": {"select-best", "select-all"},
    "iosxr": {"send", "receive", "selection-policy"},
    "nxos": {"maximum-ebgp", "maximum-ibgp"},
    "vyos": {"maximum-ebgp", "maximum-ibgp"},
}


def _add(target, profile, **values):
    options = target.setdefault("path-selection", {"profile": profile})
    if not values or options["profile"] != profile or options.keys() & values.keys():
        raise ConfigError("Duplicate or conflicting path selection")
    options.update(values)
    return True


def process_cli(target, profile, command):
    for key, native in CLI_FLAGS.items():
        if command == native and key in PROCESS.get(profile, ()):
            return _add(target, profile, **{key: True})
    if profile == "eos" and (
        m := re.fullmatch(r"maximum-paths ([0-9]+)(?: ecmp ([0-9]+))?", command)
    ):
        values = {"maximum-paths": decimal(m[1])}
        if m[2]:
            values["ecmp-limit"] = decimal(m[2])
        return _add(target, profile, **values)
    return False


def family_cli(target, profile, command):
    if profile == "nxos" and (m := re.fullmatch(r"maximum-paths (ibgp )?([0-9]+)", command)):
        return _add(target, profile, **{"maximum-ibgp" if m[1] else "maximum-ebgp": decimal(m[2])})
    if profile == "iosxe":
        if command == "bgp additional-paths select all":
            return _add(target, profile, **{"select-all": True})
        if m := re.fullmatch(r"bgp additional-paths select best ([23])", command):
            return _add(target, profile, **{"select-best": int(m[1])})
    if profile == "iosxr":
        if m := re.fullmatch(r"additional-paths (send|receive)", command):
            return _add(target, profile, **{m[1]: True})
        if m := re.fullmatch(r"additional-paths selection route-policy (\S+)", command):
            return _add(target, profile, **{"selection-policy": m[1]})
    return False


def vyos(target, kind, count):
    return _add(target, "vyos", **{"maximum-" + kind: decimal(count)})


def sonic(target, fields):
    for key, leaf in SONIC_FIELDS.items():
        if key in fields:
            if fields[key] not in ("true", "false"):
                raise ConfigError("Expected a CONFIG_DB string boolean for BGP path selection")
            _add(target, "sonic", **{leaf: fields[key] == "true"})


def options(row, profile):
    controls = row.get("path-selection", {})
    if controls and controls["profile"] != profile:
        raise ConfigError("BGP path selection requires its original platform")
    return controls


def process_lines(row, profile):
    controls = options(row, profile)
    for field, command in CLI_FLAGS.items():
        if controls.get(field):
            yield " " + command
    if "maximum-paths" in controls:
        command = f" maximum-paths {controls['maximum-paths']}"
        if "ecmp-limit" in controls:
            command += f" ecmp {controls['ecmp-limit']}"
        yield command


def sonic_fields(row):
    controls = options(row, "sonic")
    return {
        key: str(controls[leaf]).lower() for key, leaf in SONIC_FIELDS.items() if leaf in controls
    }


def family_lines(row, profile):
    controls = options(row, profile)
    for kind in ("ebgp", "ibgp"):
        if "maximum-" + kind in controls:
            count = controls["maximum-" + kind]
            if profile == "vyos":
                yield f"set protocols bgp address-family {row['name']} maximum-paths {kind} {count}"
            else:
                yield f"  maximum-paths {'ibgp ' if kind == 'ibgp' else ''}{count}"
    if "select-best" in controls:
        yield f"  bgp additional-paths select best {controls['select-best']}"
    if controls.get("select-all"):
        yield "  bgp additional-paths select all"
    for role in ("send", "receive"):
        if controls.get(role):
            yield "  additional-paths " + role
    if "selection-policy" in controls:
        yield "  additional-paths selection route-policy " + controls["selection-policy"]


def validate(bgp):
    def check(parent, scopes):
        if "path-selection" not in parent:
            return
        item = parent["path-selection"]
        profile = item["profile"]
        leaves = item.keys() - {"profile"}
        if not leaves or not leaves <= scopes.get(profile, set()):
            raise ConfigError("Invalid path selection for platform and scope")
        if profile != "sonic" and any(val is False for val in item.values()):
            raise ConfigError("Only affirmative CLI path controls are represented")
        if "ecmp-limit" in item and (
            "maximum-paths" not in item or item["maximum-paths"] > item["ecmp-limit"]
        ):
            raise ConfigError("EOS maximum paths must fit the configured ECMP limit")
        if profile == "nxos" and any(item[key] > 8 for key in leaves):
            raise ConfigError("NX-OS lab profile covers a maximum of eight paths")
        if "select-best" in item and "select-all" in item:
            raise ConfigError("Choose only one Add-Path selection strategy")
        if profile == "iosxe" and parent.get("name") not in (None, "ipv4-unicast"):
            raise ConfigError("Only IPv4 Add-Path selection is modeled in this IOS XE profile")

    check(bgp.get("config", {}), PROCESS)
    for row in bgp.get("afi-safi", []):
        check(row, FAMILY)
