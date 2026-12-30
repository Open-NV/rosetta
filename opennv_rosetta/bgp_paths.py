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
    "iosxe": {"select-best", "select-all", "select-group-best", "send", "receive"},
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


def _methods(text, prefix):
    # Examples use both "all best 3 group-best" and "best 3 group-best all".
    if not re.fullmatch(
        r"(?:all|group-best|best [23])(?: (?:all|group-best|best [23])){0,2}", text
    ):
        raise ConfigError("Invalid Add-Path selection method")
    methods = {}
    for entry in re.findall(r"all|group-best|best [23]", text):
        method, _, count = entry.partition(" ")
        key = prefix + method
        if key in methods:
            raise ConfigError("Duplicate Add-Path selection method")
        methods[key] = int(count) if count else True
    return methods


def peer_cli(config, command):
    current = config.setdefault("iosxe-add-paths", {})
    if match := re.fullmatch(r"additional-paths (send(?: receive)?|receive)", command):
        if {"send", "receive"} & current.keys():
            raise ConfigError("Multiple neighbor Add-Path capability declarations")
        current.update(dict.fromkeys(match[1].split(), True))
    elif command.startswith("advertise additional-paths "):
        if any(key.startswith("advertise-") for key in current):
            raise ConfigError("Multiple neighbor Add-Path advertisements")
        current.update(_methods(command.removeprefix("advertise additional-paths "), "advertise-"))
    else:
        raise ConfigError("Invalid neighbor Add-Path declaration")


def peer_lines(config, neighbor):
    controls = config.get("iosxe-add-paths", {})
    roles = [role for role in ("send", "receive") if controls.get(role)]
    if roles:
        yield neighbor + " additional-paths " + " ".join(roles)
    methods = []
    if "advertise-best" in controls:
        methods.append(f"best {controls['advertise-best']}")
    if controls.get("advertise-group-best"):
        methods.append("group-best")
    if controls.get("advertise-all"):
        methods.append("all")
    if methods:
        yield neighbor + " advertise additional-paths " + " ".join(methods)


def family_cli(target, profile, command):
    if profile == "nxos" and (m := re.fullmatch(r"maximum-paths (ibgp )?([0-9]+)", command)):
        return _add(target, profile, **{"maximum-ibgp" if m[1] else "maximum-ebgp": decimal(m[2])})
    if profile == "iosxe":
        current = target.get("path-selection", {})
        if m := re.fullmatch(r"bgp additional-paths (send(?: receive)?|receive)", command):
            if {"send", "receive"} & current.keys():
                raise ConfigError("Multiple Add-Path capability declarations")
            return _add(target, profile, **dict.fromkeys(m[1].split(), True))
        if command.startswith("bgp additional-paths select "):
            if any(key.startswith("select-") for key in current):
                raise ConfigError("Multiple Add-Path selection declarations")
            return _add(
                target,
                profile,
                **_methods(command.removeprefix("bgp additional-paths select "), "select-"),
            )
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
    roles = [role for role in ("send", "receive") if controls.get(role)]
    if profile == "iosxe":
        if roles:
            yield "  bgp additional-paths " + " ".join(roles)
        methods = []
        if controls.get("select-all"):
            methods.append("all")
        if "select-best" in controls:
            methods.append(f"best {controls['select-best']}")
        if controls.get("select-group-best"):
            methods.append("group-best")
        if methods:
            yield "  bgp additional-paths select " + " ".join(methods)
    else:
        for role in roles:
            yield "  additional-paths " + role
    if "selection-policy" in controls:
        yield "  additional-paths selection route-policy " + controls["selection-policy"]


def iosxe_add_path_review(af):
    """Check explicit settings within one unicast family, before negotiation."""
    issues = set()
    controls = af.get("path-selection", {})
    family_roles = {"send", "receive"} & controls.keys()
    general = "iosxe-add-path-negotiation-and-advertisement-review-required"
    if family_roles:
        issues.add(general)
    for peer in af.get("peer", []):
        policy = peer.get("config", {}).get("iosxe-add-paths", {})
        if not policy:
            continue
        issues.add(general)
        roles = {"send", "receive"} & policy.keys()
        if family_roles and roles and roles != family_roles:
            issues.add("iosxe-add-path-peer-capability-override")
        if not any(key.startswith("advertise-") for key in policy):
            continue
        if "send" not in (roles or family_roles):
            issues.add("iosxe-add-path-advertisement-without-explicit-send")
        # On XE "all" identifies unique next hops. It does not imply the
        # separately selected best N or group-best sets.
        if (
            policy.get("advertise-best", 0) > controls.get("select-best", 0)
            or (policy.get("advertise-group-best") and not controls.get("select-group-best"))
            or (policy.get("advertise-all") and not controls.get("select-all"))
        ):
            issues.add("iosxe-add-path-advertisement-outside-selection")
    return issues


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
        if (
            profile == "iosxe"
            and scopes is FAMILY
            and (
                parent.get("name") not in {"ipv4-unicast", "ipv6-unicast"}
                or parent.get("profile", profile) != profile
            )
        ):
            raise ConfigError("IOS XE Add-Path controls require a native unicast address family")

    check(bgp.get("config", {}), PROCESS)
    for row in bgp.get("afi-safi", []):
        check(row, FAMILY)
