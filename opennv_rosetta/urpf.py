"""Strict interface-level reverse-path validation syntax for Ethernet profiles."""

from __future__ import annotations

import re

from .model import ConfigError

_PROFILES = {"ios", "iosxe", "nxos", "iosxr", "eos", "vyos"}
_FAMILIES = {"ipv4", "ipv6"}
VYOS_GLOBAL = "vyos-source-validation"
_GLOBAL = {"source-validation": "ipv4", "ipv6-source-validation": "ipv6"}
_MODES = {"strict", "loose"}
_ETHERNET = re.compile(
    r"(?:Ethernet|FastEthernet|GigabitEthernet|TenGigabitEthernet|FortyGigabitEthernet|HundredGigE|TenGigE|GigE|Bundle-Ether|Port-channel|Port-Channel|Vlan)[0-9]+(?:/[0-9]+){0,3}(?:\.[0-9]+)?",
    re.IGNORECASE,
)
_VYOS_ETH = re.compile(r"eth(0|[1-9][0-9]*)(?:\.(0|[1-9][0-9]*))?")
_SPACED_ETHERNET = re.compile(
    r"(?:ethernet|vlan|port-channel) [0-9]+(?:/[0-9]+){0,2}", re.IGNORECASE
)


def _fail():
    raise ConfigError("Unsupported or malformed interface reverse-path validation")


def _interface_supported(profile: str, name: str) -> bool:
    if profile == "vyos":
        return bool(_VYOS_ETH.fullmatch(name))
    return bool(_ETHERNET.fullmatch(name) or _SPACED_ETHERNET.fullmatch(name))


def _default_supported(profile: str, family: str, mode: str) -> bool:
    if profile == "ios" or (profile == "iosxe" and family == "ipv6"):
        return True
    if profile == "eos":
        return mode == "strict"
    return profile in {"iosxr", "iosxe", "nxos"} and mode == "loose"


def _valid_acl(profile: str, family: str, value: object) -> bool:
    if not isinstance(value, str):
        return False
    if family == "ipv4":
        return (
            profile == "ios"
            and bool(re.fullmatch(r"[1-9][0-9]{0,3}", value))
            and (1 <= int(value) <= 199 or 1300 <= int(value) <= 2699)
        )
    return (
        profile in {"ios", "iosxe"}
        and bool(re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,63}", value))
        and value.lower() not in {"allow-default", "allow-self-ping", "l2-src", "rx", "any"}
    )


def _valid_options(profile: str, family: str, options: dict) -> bool:
    if not isinstance(options, dict) or set(options) - {
        "mode",
        "allow-default",
        "allow-self-ping",
        "l2-src",
        "access-list",
    }:
        return False
    mode = options.get("mode")
    if not isinstance(mode, str) or mode not in (
        _MODES | {"disabled"} if profile == "vyos" else _MODES
    ):
        return False
    if any(
        options[k] is not True
        for k in ("allow-default", "allow-self-ping", "l2-src")
        if k in options
    ):
        return False
    if "allow-default" in options and not _default_supported(profile, family, mode):
        return False
    if "allow-self-ping" in options and profile != "ios":
        return False
    if "l2-src" in options and (profile, family, mode) != ("ios", "ipv4", "strict"):
        return False
    return "access-list" not in options or _valid_acl(profile, family, options["access-list"])


def _record(config: dict, profile: str, family: str, options: dict) -> None:
    state = config.setdefault("urpf", {"profile": profile})
    if not isinstance(state, dict) or state.get("profile") != profile or family in state:
        _fail()
    state[family] = options


def consume(profile: str, name: str, command: str, config: dict) -> bool:
    """Consume a complete native setting without retaining a partially parsed option."""
    if profile not in _PROFILES or not _interface_supported(profile, name):
        return False
    if profile == "vyos":
        match = re.fullmatch(r"(ip|ipv6) source-validation (strict|loose|disable)", command)
        if not match:
            return False
        family = "ipv4" if match[1] == "ip" else "ipv6"
        _record(
            config, profile, family, {"mode": "disabled" if match[2] == "disable" else match[2]}
        )
        return True
    match = re.fullmatch(
        r"(ip|ipv4|ipv6) verify unicast source reachable-via (rx|any)"
        r"( l2-src)?( allow-default)?( allow-self-ping)?( l2-src)?(?: ([^\s]+))?",
        command,
    )
    if (
        not match
        or (profile == "iosxr" and match[1] == "ip")
        or (profile != "iosxr" and match[1] == "ipv4")
    ):
        return False
    family = "ipv6" if match[1] == "ipv6" else "ipv4"
    options = {"mode": "strict" if match[2] == "rx" else "loose"}
    if match[3] and match[6]:
        return False
    for value in (match[3], match[4], match[5], match[6]):
        if value:
            options[value.strip()] = True
    if match[7]:
        options["access-list"] = match[7]
    if not _valid_options(profile, family, options):
        return False
    _record(config, profile, family, options)
    return True


def validate(name: str, config: dict) -> None:
    if "urpf" not in config:
        return
    urpf = config["urpf"]
    profile = urpf.get("profile") if isinstance(urpf, dict) else None
    if (
        not isinstance(profile, str)
        or profile not in _PROFILES
        or not _interface_supported(profile, name)
        or set(urpf) - _FAMILIES - {"profile"}
        or not _FAMILIES.intersection(urpf)
    ):
        _fail()
    for family in _FAMILIES.intersection(urpf):
        if not _valid_options(profile, family, urpf[family]):
            _fail()


def _command(profile: str, family: str, options: dict) -> str:
    mode = options["mode"]
    prefix = "ip" if family == "ipv4" and profile != "iosxr" else family
    if profile == "vyos":
        value = "disable" if mode == "disabled" else mode
        return f"{prefix} source-validation {value}"
    keyword = {"strict": "rx", "loose": "any"}[mode]
    words = [prefix, "verify", "unicast", "source", "reachable-via", keyword]
    words.extend(key for key in ("l2-src", "allow-default", "allow-self-ping") if key in options)
    if "access-list" in options:
        words.append(options["access-list"])
    return " ".join(words)


def lines(profile: str, name: str, config: dict) -> list[str]:
    """Render unindented native interface children, or VyOS set lines."""
    if "urpf" not in config:
        return []
    if profile not in _PROFILES or not _interface_supported(profile, name):
        _fail()
    validate(name, config)
    if config["urpf"]["profile"] != profile:
        _fail()
    result = []
    for family in ("ipv4", "ipv6"):
        if family not in config["urpf"]:
            continue
        command = _command(profile, family, config["urpf"][family])
        if profile != "vyos":
            result.append(command)
            continue
        match = _VYOS_ETH.fullmatch(name)
        path = f"set interfaces ethernet eth{match[1]}"
        if match[2] is not None:
            path += f" vif {match[2]}"
        result.append(f"{path} {command}")
    return result


def consume_vyos_global(fields: tuple[str, ...], data: dict) -> bool:
    if (
        len(fields) < 4
        or fields[:3] != ("set", "firewall", "global-options")
        or fields[3] not in _GLOBAL
    ):
        return False
    family = _GLOBAL[fields[3]]
    if len(fields) != 5 or fields[4] not in {"strict", "loose", "disable"} or family in data:
        _fail()
    data["profile"] = "vyos"
    data[family] = "disabled" if fields[4] == "disable" else fields[4]
    return True


def vyos_global_lines(data: dict) -> list[str]:
    """Preserve omitted families and explicit disable independently."""
    return [
        f"set firewall global-options {key} {'disable' if data[family] == 'disabled' else data[family]}"
        for key, family in _GLOBAL.items()
        if family in data
    ]
