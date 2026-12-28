"""Strict interface-level reverse-path validation syntax for Ethernet profiles."""

from __future__ import annotations

import re

from .model import ConfigError

_PROFILES = {"ios", "iosxe", "nxos", "iosxr", "eos", "vyos"}
_FAMILIES = {"ipv4", "ipv6"}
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


def _record(
    config: dict, profile: str, family: str, mode: str, allow_default: bool = False
) -> None:
    if "urpf" not in config:
        config["urpf"] = {"profile": profile}
    if not isinstance(config["urpf"], dict):
        _fail()
    if config["urpf"].get("profile") != profile or family in config["urpf"]:
        _fail()
    config["urpf"][family] = {"mode": mode}
    if allow_default:
        config["urpf"][family]["allow-default"] = True


def consume(profile: str, name: str, command: str, config: dict) -> bool:
    """Consume one native interface child and update config['urpf']."""
    if profile not in _PROFILES or not _interface_supported(profile, name):
        return False
    if profile == "vyos":
        match = re.fullmatch(r"(ip|ipv6) source-validation (strict|loose|disable)", command)
        if not match:
            return False
        family = "ipv4" if match[1] == "ip" else "ipv6"
        mode = {"strict": "strict", "loose": "loose", "disable": "disabled"}[match[2]]
        _record(config, profile, family, mode)
        return True

    if profile == "iosxr":
        match = re.fullmatch(
            r"(ipv4|ipv6) verify unicast source reachable-via (rx|any)( allow-default)?",
            command,
        )
        if not match:
            return False
        family = match[1]
        mode = {"rx": "strict", "any": "loose"}[match[2]]
        allow_default = bool(match[3])
        if allow_default and mode != "loose":
            return False
        _record(config, profile, family, mode, allow_default)
        return True

    match = re.fullmatch(
        r"(ip|ipv6) verify unicast source reachable-via (rx|any)( allow-default)?",
        command,
    )
    if not match:
        return False
    family = "ipv4" if match[1] == "ip" else "ipv6"
    mode = {"rx": "strict", "any": "loose"}[match[2]]
    allow_default = bool(match[3])
    if profile == "nxos" and allow_default and mode != "loose":
        return False
    if profile == "eos" and allow_default and mode != "strict":
        return False
    if profile in {"ios", "iosxe"} and allow_default and mode != "loose":
        return False
    _record(config, profile, family, mode, allow_default)
    return True


def validate(name: str, config: dict) -> None:
    """Validate the profile-neutral typed interface subtree."""
    if "urpf" not in config:
        return
    profile = config["urpf"].get("profile") if isinstance(config["urpf"], dict) else None
    if profile not in _PROFILES or not _interface_supported(profile, name):
        _fail()
    urpf = config["urpf"]
    if not isinstance(urpf, dict) or not set(urpf) <= _FAMILIES | {"profile"}:
        _fail()
    if not any(family in urpf for family in _FAMILIES):
        _fail()
    for family, options in urpf.items():
        if family == "profile":
            continue
        if not isinstance(options, dict) or set(options) - {"mode", "allow-default"}:
            _fail()
        mode = options.get("mode")
        allow_default = options.get("allow-default", False)
        if mode not in _MODES | {"disabled"} or type(allow_default) is not bool:
            _fail()
        if mode == "disabled" and allow_default:
            _fail()


def _command(profile: str, family: str, options: dict) -> str:
    mode = options["mode"]
    allow_default = options.get("allow-default", False)
    if profile == "vyos":
        return (
            f"{family.replace('ipv4', 'ip')} source-validation "
            + {
                "strict": "strict",
                "loose": "loose",
                "disabled": "disable",
            }[mode]
        )
    if mode == "disabled":
        _fail()
    if allow_default:
        supported = (
            profile == "iosxr"
            and mode == "loose"
            or profile == "nxos"
            and mode == "loose"
            or profile in {"ios", "iosxe"}
            and mode == "loose"
            or profile == "eos"
            and mode == "strict"
        )
        if not supported:
            _fail()
    keyword = {"strict": "rx", "loose": "any"}[mode]
    prefix = family if profile == "iosxr" else family.replace("ipv4", "ip")
    return f"{prefix} verify unicast source reachable-via {keyword}" + (
        " allow-default" if allow_default else ""
    )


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
