"""Offline Cyber Vision payloads from Manager's SD-WAN Other feature profile."""

from __future__ import annotations

import re
from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Interface
from uuid import UUID

from .model import ConfigError
from .native import decode_json

SCHEMA = "monitoringSourceInterfaces"
EXAMPLE = "multipleErspanSourceInterfaces"
SOURCE = "monitoringSourceInterface"
FIELDS = {
    "captureInterfaceIP": "address",
    "captureInterfaceSubnetMask": "mask",
    "collectionInterfaceIP": "address",
    "collectionInterfaceSubnetMask": "mask",
    "virtualPortGroup5Ip": "address",
    "virtualPortGroup6Ip": "preset",
    "cvcId": "center",
}
ETHERNET = re.compile(
    r"(?:GigabitEthernet|TenGigabitEthernet|FastEthernet|Ethernet)"
    r"(?:0|[1-9][0-9]*)(?:/(?:0|[1-9][0-9]*)){1,3}(?:\.[1-9][0-9]*)?"
)
VARIABLE = re.compile(r"\{\{([A-Za-z_][A-Za-z_0-9.-]*)\}\}")


@dataclass(frozen=True)
class Option:
    mode: str
    value: str | None = None

    def as_dict(self):
        obj = {"optionType": self.mode}
        if self.value is not None:
            obj["value"] = self.value
        return obj


@dataclass(frozen=True)
class CyberVision:
    name: str
    description: str | None
    encoding: str
    sources: tuple[Option, ...]
    settings: tuple[tuple[str, Option], ...]

    def payload(self):
        app = {name: option.as_dict() for name, option in self.settings}
        app[self.encoding] = [
            {SOURCE: option.as_dict()} if self.encoding == SCHEMA else option.as_dict()
            for option in self.sources
        ]
        payload = {"name": self.name, "data": {"virtualApplication": app}}
        if self.description is not None:
            payload["description"] = self.description
        return payload


def _require(condition):
    if not condition:
        raise ConfigError("Unsupported or inconsistent Cyber Vision payload")


def _json(text):
    try:
        return decode_json(text)
    except (ValueError, RecursionError):
        raise ConfigError("Invalid Cyber Vision JSON input") from None


def _option(obj, modes):
    _require(isinstance(obj, dict))
    mode = obj.get("optionType")
    _require(isinstance(mode, str) and mode in modes)
    if mode == "default":
        _require(set(obj) == {"optionType"})
        return Option(mode)
    _require(set(obj) == {"optionType", "value"})
    value = obj["value"]
    _require(isinstance(value, str) and 1 <= len(value) <= 128)
    if mode == "variable":
        _require(VARIABLE.fullmatch(value))
    return Option(mode, value)


def _value(kind, value):
    _require(isinstance(value, str))
    try:
        if kind == "source":
            _require(3 <= len(value) <= 32)
            if match := re.fullmatch(r"Vlan([1-9][0-9]{0,3})", value):
                _require(int(match[1]) <= 4094)
            else:
                _require(ETHERNET.fullmatch(value))
        elif kind == "center":
            _require(str(UUID(value)) == value.lower() and UUID(value).int)
        elif kind == "mask":
            network = IPv4Interface("0.0.0.0/" + value).network
            _require(value == str(network.netmask) and 1 <= network.prefixlen <= 30)
        else:
            addr = IPv4Address(value)
            _require(
                not (
                    addr.is_multicast or addr.is_unspecified or addr.is_loopback or addr.is_reserved
                )
            )
    except ValueError:
        raise ConfigError("Invalid Cyber Vision field value") from None
    return value


def _check(profile, variables):
    used = set()

    def resolve(kind, option):
        if option.mode == "default":
            return None
        if option.mode == "variable":
            if variables is None:
                return None
            name = VARIABLE.fullmatch(option.value)[1]
            _require(name in variables)
            used.add(name)
            return _value(kind, variables[name])
        return _value(kind, option.value)

    values = {key: resolve(FIELDS[key], opt) for key, opt in profile.settings}
    sources = [resolve("source", item) for item in profile.sources]
    known = [s for s in sources if s is not None]
    _require(len(known) == len(set(known)))
    if variables is not None:
        _require(used == set(variables))
    capture = values["captureInterfaceIP"]
    capture_mask = values["captureInterfaceSubnetMask"]
    collection = values["collectionInterfaceIP"]
    mask = values["collectionInterfaceSubnetMask"]
    vpg = values["virtualPortGroup5Ip"]
    _require((capture is None) == (capture_mask is None))
    _require(not (collection and collection == vpg))
    if capture:
        subnet = IPv4Interface(f"{capture}/{capture_mask}").network
        _require(IPv4Address(capture) not in {subnet.network_address, subnet.broadcast_address})
    if mask and (collection or vpg):
        network = IPv4Interface(f"{collection or vpg}/{mask}").network
        for addr in (IPv4Address(x) for x in (collection, vpg) if x):
            _require(
                addr in network and addr not in {network.network_address, network.broadcast_address}
            )
    return sources


def parse_cybervision(text: str) -> CyberVision:
    """Parse a single payload, without Manager audit metadata or deployment tokens."""
    obj = _json(text)
    _require(
        isinstance(obj, dict) and set(obj) in ({"name", "data"}, {"name", "data", "description"})
    )
    _require(isinstance(obj["name"], str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", obj["name"]))
    if "description" in obj:
        _require(isinstance(obj["description"], str))
    data = obj["data"]
    _require(isinstance(data, dict) and set(data) == {"virtualApplication"})
    app = data["virtualApplication"]
    _require(isinstance(app, dict))
    encoding = SCHEMA if SCHEMA in app else EXAMPLE
    _require(set(app) == set(FIELDS) | {encoding})
    _require(isinstance(app[encoding], list) and app[encoding])
    sources = []
    for item in app[encoding]:
        if encoding == SCHEMA:
            _require(isinstance(item, dict) and set(item) == {SOURCE})
            item = item[SOURCE]
        sources.append(_option(item, ("global", "variable")))
    _require(len(set(sources)) == len(sources))
    settings = []
    for key in FIELDS:
        modes = ("global", "variable")
        if key.startswith("capture"):
            modes = ("global", "default")
        if key == "virtualPortGroup6Ip":
            modes = ("default",)
        settings.append((key, _option(app[key], modes)))
    profile = CyberVision(
        obj["name"], obj.get("description"), encoding, tuple(sources), tuple(settings)
    )
    _check(profile, None)
    _require(profile.payload() == obj)
    return profile


def check_cybervision(
    text: str, bindings: str | None = None, *, context: str | None = None
) -> dict:
    """Resolve one device's inputs, without echoing addresses, IDs or descriptions."""
    profile = parse_cybervision(text)
    variables = _json(bindings) if bindings is not None else {}
    _require(isinstance(variables, dict))
    sources = _check(profile, variables)
    result = {
        "encoding": profile.encoding,
        "source-count": len(sources),
        "schema-form": profile.encoding == SCHEMA,
        "controller-verified": False,
        "review": [
            "verify-device-and-manager-release",
            "verify-switchport-or-routed-role-and-session-limits",
            "check-vpg5-vpg6-and-l2-vlan-2340-availability",
            "check-unique-addresses-across-service-vpn",
            "confirm-center-reachability-and-capture-authorization",
            "compare-manager-preview-and-device-readback",
        ],
    }
    if context is not None:
        from .cybervision_context import validate

        _require(isinstance(context, str) and 0 < len(context) <= 2048)
        platform = _json(context)
        result["platform-check"] = validate(platform)
        # Manager selects source interfaces. A single entry cannot establish
        # both a switchport and a routed interface for this profile.
        if platform["monitoring"] == "both":
            _require(len(sources) >= 2)
    return result
