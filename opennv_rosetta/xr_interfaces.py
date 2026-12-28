"""Canonical IOS XR Ethernet and numbered virtual interface names."""

import re

from .model import ConfigError

_ETHERNET_TYPES = (
    "GigabitEthernet",
    "TenGigE",
    "TenGigabitEthernet",
    "TwentyFiveGigE",
    "FortyGigE",
    "HundredGigE",
    "HundredGigabitEthernet",
    "FourHundredGigE",
    "FourHundredGigabitEthernet",
)
ETHERNET = r"(?:%s)[0-9]+(?:/[0-9]+){3}" % "|".join(_ETHERNET_TYPES)
BUNDLE = r"Bundle-Ether[1-9][0-9]{0,4}"
SUBINTERFACE = r"\.(?:0|[1-9][0-9]{0,8})"
_BVI = re.compile(r"BVI([1-9][0-9]{0,9})")


def bvi_name(name):
    match = _BVI.fullmatch(name) if isinstance(name, str) else None
    if not match or int(match[1]) > 4294967295:
        raise ConfigError("Invalid IOS XR BVI interface number")
    return name


def normalize_name(name):
    """Normalize documented XR spellings, leaving unrelated interface types alone."""
    if match := re.fullmatch(r"(?i:loopback) ?(0|[1-9][0-9]*)", name):
        return "Loopback" + match[1]
    if match := re.fullmatch(r"(?i:bvi) ?([1-9][0-9]{0,9})", name):
        return bvi_name("BVI" + match[1])
    if match := re.fullmatch(rf"(?i:bundle-ether) ?([1-9][0-9]{{0,4}})({SUBINTERFACE})?", name):
        if int(match[1]) > 65535:
            raise ConfigError("Invalid IOS XR Ethernet bundle identifier")
        return "Bundle-Ether" + match[1] + (match[2] or "")
    if match := re.fullmatch(
        rf"(?i:({'|'.join(_ETHERNET_TYPES)})) ?([0-9]+(?:/[0-9]+){{3}}(?:{SUBINTERFACE})?)",
        name,
    ):
        types = {prefix.casefold(): prefix for prefix in _ETHERNET_TYPES}
        return types[match[1].casefold()] + match[2]
    if name.lower().startswith(("loopback", "bvi", "bundle-ether")):
        raise ConfigError("Invalid IOS XR numbered virtual interface")
    return name
