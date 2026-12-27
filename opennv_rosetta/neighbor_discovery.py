"""Explicit IPv6 neighbor discovery options with separate wire timer units."""

import re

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
    if m := re.fullmatch(r"(no )?ipv6 nd (managed-config-flag|other-config-flag)", line):
        return {FLAGS[m[2]]: not m[1]}
    if not line.startswith("ipv6 nd "):
        return None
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
