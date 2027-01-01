"""Explicit LLDP settings. A missing direction is not a configured default."""

import re

from . import vyos_lldp
from .model import ConfigError
from .policy import decimal, store
from .xr_interfaces import ETHERNET

IOS_LIMITS = {"timer": (5, 65534), "holdtime": (0, 65535), "reinit": (2, 5)}
LIMITS = {
    "ios": IOS_LIMITS,
    "iosxe": IOS_LIMITS,
    "iosxr": IOS_LIMITS,
    "nxos": {"timer": (5, 254), "holdtime": (10, 255), "reinit": (1, 10)},
    "eos": {"timer": (5, 32768), "holdtime": (10, 65535), "reinit": (1, 20)},
    "sonic": {"timer": (5, 254)},
}
EOS_KEYWORDS = {"holdtime": "hold-time", "reinit": "timer reinitialization"}
EOS_TLVS = {
    "link-aggregation",
    "management-address",
    "max-frame-size",
    "port-description",
    "port-vlan",
    "power-via-mdi",
}
DIRECTIONS = ("transmit", "receive")
PORT_KEYS = {"lldp-" + action for action in DIRECTIONS}
VYOS = {
    "vyos-lldp-service",
    "vyos-lldp-cdp",
    "vyos-lldp-legacy-parent",
    "lldp-interface",
    "vyos-lldp-mode",
} | vyos_lldp.KEYS
SONIC = {
    "lldp-port",
    "lldp-multiplier",
    "lldp-mode",
    "lldp-system-name",
    "lldp-system-description",
    "lldp-suppress-mgmt-address-tlv",
    "lldp-suppress-system-capabilities-tlv",
}


def check_timer(platform, key, value):
    limits = LIMITS.get(platform, {}).get(key)
    if limits is None or not limits[0] <= value <= limits[1]:
        raise ConfigError(f"Unsupported LLDP {key} for {platform}")


def timer(platform, cfg, line):
    for key in LIMITS.get(platform, {}):
        word = EOS_KEYWORDS.get(key, key) if platform == "eos" else key
        if match := re.fullmatch(word + r" ([0-9]+)", line):
            number = decimal(match[1], 65535)
            check_timer(platform, key, number)
            store(cfg, "lldp-" + key, number)
            return True
    return False


def global_command(platform, cfg, line):
    if line == "no feature lldp" and platform == "nxos":
        store(cfg, "lldp-enabled", False)
    elif line == "no lldp run" and platform in {"ios", "iosxe", "eos"}:
        store(cfg, "lldp-enabled", False)
    elif line == "lldp run" and platform in {"ios", "iosxe", "iosxe_sdwan", "eos"}:
        store(cfg, "lldp-enabled", True)
    elif line == "lldp" and platform == "iosxr":
        store(cfg, "lldp-enabled", True)
    elif platform == "eos" and (m := re.fullmatch(r"(no )?lldp tlv transmit (\S+)", line)):
        if m[2] not in EOS_TLVS:
            return False
        cfg.setdefault("lldp-tlv", []).append({"name": m[2], "enabled": not m[1]})
    elif line.startswith("lldp "):
        return timer(platform, cfg, line[5:])
    else:
        return False
    return True


def xr_headers(statements):
    seen = set()
    for i, stmt in enumerate(statements):
        if (
            stmt.command != "lldp"
            or len(stmt.parents) != 1
            or not stmt.parents[0].startswith("interface ")
        ):
            continue
        if (
            stmt.parents in seen
            or i + 1 == len(statements)
            or statements[i + 1].parents != (*stmt.parents, "lldp")
        ):
            raise ConfigError("Repeated or empty IOS XR interface LLDP section")
        seen.add(stmt.parents)


def xr_command(system, interfaces, stmt):
    if stmt.parents == ("lldp",):
        return timer("iosxr", system, stmt.command)
    if not stmt.parents or not stmt.parents[0].startswith("interface "):
        return False
    name = stmt.parents[0][10:]
    if name not in interfaces or not re.fullmatch(ETHERNET, name):
        return False
    if len(stmt.parents) == 1 and stmt.command == "lldp":
        return True
    if stmt.parents[1:] == ("lldp",) and (
        m := re.fullmatch(r"(transmit|receive) disable", stmt.command)
    ):
        store(interfaces[name], "lldp-" + m[1], False)
        return True
    return False


def validate(cfg):
    if "vyos-lldp-legacy-parent" in cfg and "vyos-lldp-cdp" in cfg:
        raise ConfigError("Empty VyOS legacy-protocols conflicts with CDP")
    if vyos_lldp.KEYS & cfg.keys():
        vyos_lldp.validate(cfg)
    if "lldp-enabled" in cfg and "lldp" in cfg.get("nxos-feature", []):
        raise ConfigError("Conflicting LLDP activation")
    if any(row["name"] in cfg.get("lldp-interface", []) for row in cfg.get("vyos-lldp-mode", [])):
        raise ConfigError("Duplicate VyOS LLDP port selection")
    if any(row["name"] not in EOS_TLVS for row in cfg.get("lldp-tlv", [])):
        raise ConfigError("Unknown LLDP advertisement")


def require_profile(platform, cfg):
    if (platform != "sonic" and SONIC & cfg.keys()) or (platform != "vyos" and VYOS & cfg.keys()):
        raise ConfigError("LLDP settings require the source profile")
    if "lldp-tlv" in cfg and platform != "eos":
        raise ConfigError("Explicit LLDP advertisement selection requires EOS")
    for key in IOS_LIMITS:
        if "lldp-" + key in cfg:
            check_timer(platform, key, cfg["lldp-" + key])
    if "lldp-enabled" in cfg:
        if platform == "vyos" or (platform == "nxos" and cfg["lldp-enabled"]):
            raise ConfigError("Use the target profile's LLDP activation")
        if not cfg["lldp-enabled"] and platform in {"iosxr", "iosxe_sdwan"}:
            raise ConfigError("No global LLDP disable mapping for this profile")


def global_lines(platform, cfg):
    enabled = cfg.get("lldp-enabled")
    if enabled is not None:
        if platform == "nxos":
            yield "no feature lldp"
        elif platform == "iosxr":
            yield "lldp"
        else:
            yield "lldp run" if enabled else "no lldp run"
    nested = platform == "iosxr" and enabled
    for key in IOS_LIMITS:
        if "lldp-" + key in cfg:
            word = EOS_KEYWORDS.get(key, key) if platform == "eos" else key
            prefix = " " if nested else "lldp "
            yield f"{prefix}{word} {cfg['lldp-' + key]}"
    if nested and any("lldp-" + key in cfg for key in IOS_LIMITS):
        yield "!"
    for row in cfg.get("lldp-tlv", []):
        prefix = "" if row["enabled"] else "no "
        yield f"{prefix}lldp tlv transmit {row['name']}"


def require_xr_port(name, cfg):
    if not re.fullmatch(ETHERNET, name) or any(cfg.get(key) for key in PORT_KEYS):
        raise ConfigError("IOS XR LLDP requires disabled directions on a physical port")


def port_lines(platform, name, cfg):
    if not PORT_KEYS & cfg.keys():
        return
    if platform == "iosxr":
        require_xr_port(name, cfg)
        yield " lldp"
        for action in DIRECTIONS:
            if "lldp-" + action in cfg:
                yield f"  {action} disable"
        yield " !"
    else:
        for action in DIRECTIONS:
            if "lldp-" + action in cfg:
                keyword = "" if cfg["lldp-" + action] else "no "
                yield f" {keyword}lldp {action}"
