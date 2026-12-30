"""Explicit IPv6 neighbor discovery options with separate wire timer units."""

import re

from . import pref64
from .model import ConfigError
from .policy import decimal, store

PROFILES = {"ios", "iosxe", "nxos", "eos", "iosxr"}
FLAGS = {"managed-config-flag": "managed-address", "other-config-flag": "other-configuration"}
TIMERS = {"reachable-time": "reachable-ms", "ns-interval": "solicitation-interval-ms"}


def ra(platform):
    return "ra-" if platform in {"iosxr", "nxos"} else "ra "


def check_platform(platform, nd):
    if platform == "eos" and nd.get("solicitation-interval-ms", 1000) < 1000:
        raise ConfigError("EOS solicitation interval must be at least 1000 milliseconds")


def parse(platform, line):
    if platform not in PROFILES:
        return None
    pref64_command = {
        "eos": "ipv6 nd ra pref64",
        "iosxe": "ipv6 nd ra nat64-prefix",
    }.get(platform)
    if pref64_command and (line == pref64_command or line.startswith(pref64_command + " ")):
        if line == pref64_command:
            raise ConfigError("PREF64 requires a prefix")
        return {"pref64": pref64.prefix(line[len(pref64_command) + 1 :])}
    if m := re.fullmatch(r"(no )?ipv6 nd (managed-config-flag|other-config-flag)", line):
        return {FLAGS[m[2]]: not m[1]}
    if not line.startswith("ipv6 nd "):
        return None
    if platform == "iosxr":
        xr_ra = {
            "ipv6 nd unsolicited-ra disable": ("xr-unsolicited-ra-disabled", True),
            "ipv6 nd solicited-ra disable": ("xr-solicited-ra", "disable"),
            "ipv6 nd solicited-ra unicast": ("xr-solicited-ra", "unicast"),
        }
        if line in xr_ra:
            leaf, value = xr_ra[line]
            return {leaf: value}
    command = line.removeprefix("ipv6 nd ")
    for token, leaf in {**TIMERS, ra(platform) + "lifetime": "router-lifetime-s"}.items():
        if m := re.fullmatch(token + r" ([0-9]+)", command):
            values = {leaf: decimal(m[1], 4294967295)}
            check_platform(platform, values)
            return values
    if m := re.fullmatch(ra(platform) + r"interval ([0-9]+)(?:( min)? ([0-9]+))?", command):
        data = {"max-interval-s": decimal(m[1], 1800)}
        if m[3] is not None:
            if platform == "iosxr" or (platform == "nxos") != bool(m[2]):
                raise ConfigError("Unexpected minimum advertisement interval syntax")
            data["min-interval-s"] = decimal(m[3], 1350)
        return data
    return None


def add(config, values):
    nd = config.setdefault("neighbor-discovery", {})
    for key, value in values.items():
        store(nd, key, value)


def validate(config):
    if "neighbor-discovery" not in config:
        return
    nd = config["neighbor-discovery"]
    if not nd:
        raise ConfigError("Empty neighbor discovery configuration")
    if "xr-unsolicited-ra-disabled" in nd and nd["xr-unsolicited-ra-disabled"] is not True:
        raise ConfigError("Invalid XR unsolicited RA setting")
    if "xr-solicited-ra" in nd and nd["xr-solicited-ra"] not in ("disable", "unicast"):
        raise ConfigError("Invalid XR solicited RA setting")
    if "pref64" in nd:
        if pref64.prefix(nd["pref64"]) != nd["pref64"]:
            raise ConfigError("PREF64 prefix must use canonical IPv6 network notation")
    maximum = nd.get("max-interval-s")
    if "min-interval-s" in nd and (not maximum or 4 * nd["min-interval-s"] > 3 * maximum):
        raise ConfigError("Advertisement minimum requires a compatible maximum")
    lifetime = nd.get("router-lifetime-s")
    if lifetime and maximum and lifetime < maximum:
        raise ConfigError("Nonzero router lifetime must cover an advertisement interval")


def render(platform, nd):
    if not nd:
        return
    if platform not in PROFILES:
        raise ConfigError("No equivalent neighbor discovery settings for this profile")
    xr_fields = {"xr-unsolicited-ra-disabled", "xr-solicited-ra"} & nd.keys()
    if xr_fields and platform != "iosxr":
        raise ConfigError("XR neighbor discovery settings are unsupported for this profile")
    if "pref64" in nd:
        if platform not in {"eos", "iosxe"}:
            raise ConfigError("PREF64 advertisement is unsupported for this profile")
        command = "pref64" if platform == "eos" else "nat64-prefix"
        yield f" ipv6 nd ra {command} {pref64.prefix(nd['pref64'])}"
    if "max-interval-s" in nd:
        line = f" ipv6 nd {ra(platform)}interval {nd['max-interval-s']}"
        if "min-interval-s" in nd:
            if platform == "iosxr":
                raise ConfigError("Explicit minimum requires a separate XR mapping")
            line += (" min " if platform == "nxos" else " ") + str(nd["min-interval-s"])
        yield line
    if "router-lifetime-s" in nd:
        yield f" ipv6 nd {ra(platform)}lifetime {nd['router-lifetime-s']}"
    check_platform(platform, nd)
    for token, leaf in TIMERS.items():
        if leaf in nd:
            yield f" ipv6 nd {token} {nd[leaf]}"
    for token, leaf in FLAGS.items():
        if leaf in nd:
            yield (" " if nd[leaf] else " no ") + "ipv6 nd " + token
    if nd.get("xr-unsolicited-ra-disabled") is True:
        yield " ipv6 nd unsolicited-ra disable"
    if "xr-solicited-ra" in nd:
        yield f" ipv6 nd solicited-ra {nd['xr-solicited-ra']}"
