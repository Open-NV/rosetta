"""Lossless mappings for a subset of the OpenConfig models bundled by NTC."""

import re
from copy import deepcopy
from decimal import DecimalException
from ipaddress import ip_interface

from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from .model import ROOT, ConfigError, validate

SYSTEM = "openconfig-system:system"
INTERFACES = "openconfig-interfaces:interfaces"
IPV4 = "openconfig-if-ip:ipv4"
IPV6 = "openconfig-if-ip:ipv6"
_ETHERNET = re.compile(
    r"(?:Ethernet|(?:Ten|TwentyFive|Forty|Hundred|FourHundred)?GigabitEthernet|FastEthernet|TenGigE|TwentyFiveGigE|"
    r"FortyGigE|HundredGigE|FourHundredGigE|eth)[0-9]+(?:/[0-9]+)*"
)
_ERROR = "Outside the supported OpenConfig system and interface subset"


def _check_schema(data):
    # Keep the larger OpenConfig library off the default CLI path.
    from ntc_rosetta.yang import get_data_model

    if not isinstance(data, dict) or not data or data.keys() - {SYSTEM, INTERFACES}:
        raise ConfigError(_ERROR)
    try:
        tree = get_data_model().from_raw(deepcopy(data))
        tree.validate(ctype=ContentType.config)
        if tree.raw_value() != data:
            raise ConfigError(_ERROR)
    except (
        YangsonException,
        DecimalException,
        KeyError,
        TypeError,
        ValueError,
        AttributeError,
        IndexError,
        RecursionError,
    ):
        raise ConfigError("Invalid OpenConfig configuration data") from None


def _interface_type(name):
    if re.fullmatch(r"(?:Loopback[0-9]+|lo[0-9]*)", name):
        return "iana-if-type:softwareLoopback"
    if _ETHERNET.fullmatch(name):
        return "iana-if-type:ethernetCsmacd"
    raise ConfigError("OpenConfig requires a recognized loopback or Ethernet interface")


def _export_interface(item):
    cfg = item["config"]
    if item.keys() != {"name", "config"} or cfg.keys() - {
        "name",
        "description",
        "enabled",
        "address",
    }:
        raise ConfigError(_ERROR)
    name = item["name"]
    config = {"name": name, "type": _interface_type(name)}
    for key in ("description", "enabled"):
        if key in cfg:
            config[key] = cfg[key]
    row = {"name": name, "config": config}
    if "address" in cfg:
        unit = {"index": 0, "config": {"index": 0}}
        for address in cfg["address"]:
            iface = ip_interface(address)
            family = IPV4 if iface.version == 4 else IPV6
            if family == IPV4 and family in unit:
                # A keyed OpenConfig list alone cannot encode which IPv4 is primary.
                raise ConfigError("Multiple IPv4 addresses need explicit primary address semantics")
            ip = str(iface.ip)
            entry = {"ip": ip, "config": {"ip": ip, "prefix-length": iface.network.prefixlen}}
            unit.setdefault(family, {"addresses": {"address": []}})["addresses"]["address"].append(
                entry
            )
        row["subinterfaces"] = {"subinterface": [unit]}
    return row


def _export(candidate):
    device = candidate[ROOT]
    if not device or device.keys() - {"system", "interfaces"}:
        raise ConfigError(_ERROR)
    result = {}
    if "system" in device:
        system = device["system"]
        if (
            system.keys() != {"config"}
            or not system["config"]
            or system["config"].keys() - {"hostname", "domain-name"}
        ):
            raise ConfigError(_ERROR)
        result[SYSTEM] = deepcopy(system)
    if "interfaces" in device:
        interfaces = device["interfaces"]
        if interfaces.keys() != {"interface"} or not interfaces["interface"]:
            raise ConfigError(_ERROR)
        result[INTERFACES] = {
            "interface": [_export_interface(row) for row in interfaces["interface"]]
        }
    return result


def to_openconfig(candidate):
    """Convert a Rosetta candidate and validate it with the packaged OpenConfig YANG."""
    result = _export(validate(candidate))
    _check_schema(result)
    return result


def _import_interface(item):
    cfg = {"name": item["name"]}
    for key in ("description", "enabled"):
        if key in item["config"]:
            cfg[key] = item["config"][key]
    if "subinterfaces" in item:
        units = item["subinterfaces"]["subinterface"]
        if len(units) != 1 or type(units[0]["index"]) is not int or units[0]["index"] != 0:
            raise ConfigError("Only OpenConfig subinterface 0 is supported")
        unit = units[0]
        for family in (IPV4, IPV6):
            if family not in unit:
                continue
            for address in unit[family]["addresses"]["address"]:
                prefix = address["config"]["prefix-length"]
                cfg.setdefault("address", []).append(f"{address['ip']}/{prefix}")
    return {"name": item["name"], "config": cfg}


def from_openconfig(data):
    """Require a reversible mapping. Reject extra settings even if valid in OpenConfig."""
    _check_schema(data)
    device = {}
    try:
        if SYSTEM in data:
            device["system"] = {"config": deepcopy(data[SYSTEM]["config"])}
        if INTERFACES in data:
            device["interfaces"] = {
                "interface": [_import_interface(item) for item in data[INTERFACES]["interface"]]
            }
    except (KeyError, IndexError, TypeError):
        raise ConfigError(_ERROR) from None
    candidate = validate({ROOT: device})
    if _export(candidate) != data:
        raise ConfigError(_ERROR)
    return candidate
