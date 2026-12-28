"""Typed VyOS Ethernet QinQ S-tag/C-tag subinterfaces."""

from __future__ import annotations

import re

from .model import ConfigError, ip, text_value

_TAG = re.compile(r"[1-9][0-9]{0,3}")


def _number(value: str) -> int:
    if not isinstance(value, str) or not _TAG.fullmatch(value) or not 1 <= int(value) <= 4094:
        raise ConfigError("Invalid VyOS QinQ VLAN identifier")
    return int(value)


def _service(interface: dict, outer: str) -> dict:
    number = _number(outer)
    if not isinstance(interface, dict):
        raise ConfigError("Invalid VyOS QinQ interface configuration")
    data = interface.setdefault("vyos-qinq", {"profile": "vyos", "service-vlan": []})
    if (
        not isinstance(data, dict)
        or set(data) != {"profile", "service-vlan"}
        or data.get("profile") != "vyos"
        or not isinstance(data.get("service-vlan"), list)
    ):
        raise ConfigError("Invalid VyOS QinQ service-VLAN model")
    for item in data["service-vlan"]:
        if (
            not isinstance(item, dict)
            or set(item) != {"vlan-id", "outer", "customer-vlan"}
            or not isinstance(item.get("vlan-id"), int)
            or isinstance(item.get("vlan-id"), bool)
            or not isinstance(item.get("outer"), dict)
            or not isinstance(item.get("customer-vlan"), list)
        ):
            raise ConfigError("Invalid VyOS QinQ service-VLAN entry")
    row = next((item for item in data["service-vlan"] if item["vlan-id"] == number), None)
    if row is None:
        row = {"vlan-id": number, "outer": {}, "customer-vlan": []}
        data["service-vlan"].append(row)
    return row


def _child(service: dict, inner: str) -> dict:
    number = _number(inner)
    if not isinstance(service, dict) or not isinstance(service.get("customer-vlan"), list):
        raise ConfigError("Invalid VyOS QinQ customer-VLAN model")
    for item in service["customer-vlan"]:
        if (
            not isinstance(item, dict)
            or set(item) != {"vlan-id", "config"}
            or not isinstance(item.get("vlan-id"), int)
            or isinstance(item.get("vlan-id"), bool)
            or not isinstance(item.get("config"), dict)
        ):
            raise ConfigError("Invalid VyOS QinQ customer-VLAN entry")
    row = next((item for item in service["customer-vlan"] if item["vlan-id"] == number), None)
    if row is None:
        row = {"vlan-id": number, "config": {}}
        service["customer-vlan"].append(row)
    return row["config"]


def _set(config: dict, key: str, value) -> None:
    if key in config:
        raise ConfigError("Duplicate VyOS QinQ setting")
    config[key] = value


def consume(interface: dict, tail: list[str]) -> bool:
    if not isinstance(tail, (list, tuple)) or not all(isinstance(part, str) for part in tail):
        raise ConfigError("Invalid VyOS QinQ command path")
    if len(tail) < 2 or tail[0] != "vif-s":
        return False
    service = _service(interface, tail[1])
    rest = tail[2:]
    config = service["outer"]
    if rest and rest[0] == "vif-c":
        if len(rest) < 2:
            raise ConfigError("Missing VyOS QinQ C-tag")
        config = _child(service, rest[1])
        rest = rest[2:]
    if not rest:
        return True
    if len(rest) == 2 and rest[0] in {"description", "mtu", "vrf", "protocol", "address"}:
        key, value = rest
        if key == "description":
            value = text_value(value)
        elif key == "mtu":
            if not value.isascii() or not value.isdigit() or not 68 <= int(value) <= 9216:
                raise ConfigError("Invalid VyOS QinQ MTU")
            value = int(value)
        elif key == "protocol":
            if config is not service["outer"] or value not in {"802.1ad", "802.1q"}:
                raise ConfigError("Unsupported QinQ outer tag protocol")
            key = "outer-protocol"
        elif key == "address":
            value = _address(value)
            config.setdefault("address", [])
            if value in config["address"]:
                raise ConfigError("Duplicate VyOS QinQ address")
            config["address"].append(value)
            return True
        _set(config, key, value)
        return True
    if rest == ["disable"]:
        _set(config, "enabled", False)
        return True
    raise ConfigError("Unsupported VyOS QinQ command")


def validate(config: dict) -> None:
    if not isinstance(config, dict):
        raise ConfigError("Invalid VyOS QinQ configuration")
    if "vyos-qinq" not in config:
        return
    data = config["vyos-qinq"]
    if (
        not isinstance(data, dict)
        or set(data) != {"profile", "service-vlan"}
        or data.get("profile") != "vyos"
        or not isinstance(data.get("service-vlan"), list)
        or not data["service-vlan"]
    ):
        raise ConfigError("VyOS QinQ profile and service VLAN required")
    outer_ids = set()
    for service in data["service-vlan"]:
        if not isinstance(service, dict) or set(service) != {"vlan-id", "outer", "customer-vlan"}:
            raise ConfigError("Invalid VyOS QinQ service VLAN")
        outer_id = service["vlan-id"]
        if (
            not isinstance(outer_id, int)
            or isinstance(outer_id, bool)
            or not 1 <= outer_id <= 4094
            or outer_id in outer_ids
        ):
            raise ConfigError("Invalid or duplicate QinQ S-tag")
        outer_ids.add(outer_id)
        outer = service["outer"]
        if not isinstance(outer, dict) or set(outer) - {
            "outer-protocol",
            "description",
            "mtu",
            "vrf",
            "address",
            "enabled",
        }:
            raise ConfigError("Invalid QinQ outer interface configuration")
        if "outer-protocol" in outer and (
            not isinstance(outer["outer-protocol"], str)
            or outer["outer-protocol"] not in {"802.1ad", "802.1q"}
        ):
            raise ConfigError("Invalid QinQ S-tag protocol")
        _validate_settings(outer)
        if not isinstance(service["customer-vlan"], list):
            raise ConfigError("Invalid QinQ C-tag collection")
        ids = set()
        for row in service["customer-vlan"]:
            if not isinstance(row, dict) or set(row) != {"vlan-id", "config"}:
                raise ConfigError("Invalid QinQ customer VLAN")
            inner_id = row["vlan-id"]
            if (
                not isinstance(inner_id, int)
                or isinstance(inner_id, bool)
                or not 1 <= inner_id <= 4094
                or inner_id in ids
            ):
                raise ConfigError("Invalid or duplicate QinQ C-tag")
            ids.add(inner_id)
            cfg = row["config"]
            if not isinstance(cfg, dict) or set(cfg) - {
                "description",
                "mtu",
                "vrf",
                "address",
                "enabled",
            }:
                raise ConfigError("Invalid QinQ customer interface configuration")
            _validate_settings(cfg)


def _address(value) -> str:
    if isinstance(value, str) and value in {"dhcp", "dhcpv6"}:
        return value
    return ip(value, "interface")


def _validate_settings(config: dict) -> None:
    if "description" in config:
        try:
            text_value(config["description"])
        except (TypeError, ValueError):
            raise ConfigError("Invalid VyOS QinQ description") from None
    if "mtu" in config:
        mtu = config["mtu"]
        if not isinstance(mtu, int) or isinstance(mtu, bool) or not 68 <= mtu <= 9216:
            raise ConfigError("Invalid VyOS QinQ MTU")
    if "vrf" in config and (
        not isinstance(config["vrf"], str)
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}", config["vrf"])
    ):
        raise ConfigError("Invalid VyOS QinQ VRF name")
    if "enabled" in config and config["enabled"] is not False:
        raise ConfigError("Only explicit VyOS QinQ disable is modeled")
    if "address" in config:
        if not isinstance(config["address"], list):
            raise ConfigError("Invalid VyOS QinQ address list")
        if any(not isinstance(address, str) for address in config["address"]):
            raise ConfigError("Invalid VyOS QinQ address")
        if len(set(config["address"])) != len(config["address"]):
            raise ConfigError("Duplicate VyOS QinQ address")
        for address in config["address"]:
            if address not in {"dhcp", "dhcpv6"} and ip(address, "interface") != address:
                raise ConfigError("Use canonical VyOS QinQ addresses")


def validate_device(device: dict) -> None:
    if not isinstance(device, dict):
        raise ConfigError("Invalid device model for VyOS QinQ validation")
    interfaces = device.get("interfaces", {})
    if not isinstance(interfaces, dict):
        raise ConfigError("Invalid interface collection")
    rows = interfaces.get("interface", [])
    if not isinstance(rows, list):
        raise ConfigError("Invalid interface collection")
    for row in rows:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("name"), str)
            or not isinstance(row.get("config"), dict)
        ):
            raise ConfigError("Invalid interface row")
    names = {row["name"] for row in rows}
    for row in rows:
        name, cfg = row["name"], row["config"]
        if "vyos-qinq" not in cfg:
            continue
        validate({"vyos-qinq": cfg["vyos-qinq"]})
        if not re.fullmatch(r"(?:eth|lan)[0-9]+", name):
            raise ConfigError("VyOS QinQ requires a physical Ethernet parent")
        if set(cfg) - {"name", "description", "mtu", "vrf", "address", "enabled", "vyos-qinq"}:
            raise ConfigError("QinQ conflicts with another interface service")
        for service in cfg["vyos-qinq"]["service-vlan"]:
            outer = service["vlan-id"]
            for conflict in (
                f"{name}.{outer}",
                *(f"{name}.{outer}.{v['vlan-id']}" for v in service["customer-vlan"]),
            ):
                if conflict in names:
                    raise ConfigError("QinQ tag conflicts with an existing routed VIF")


def render(name: str, data: dict) -> list[str]:
    validate({"vyos-qinq": data})
    if not isinstance(name, str) or not re.fullmatch(r"(?:eth|lan)[0-9]+", name):
        raise ConfigError("Invalid physical VyOS Ethernet interface")
    lines = []
    for service in data["service-vlan"]:
        base = f"set interfaces ethernet {name} vif-s {service['vlan-id']}"
        outer = service["outer"]
        for key in ("outer-protocol", "description", "mtu", "vrf"):
            if key in outer:
                native_key = "protocol" if key == "outer-protocol" else key
                value = f"'{outer[key]}'" if key == "description" else str(outer[key])
                lines.append(f"{base} {native_key} {value}")
        for address in outer.get("address", []):
            lines.append(f"{base} address {address}")
        if outer.get("enabled") is False:
            lines.append(f"{base} disable")
        if not outer and not service["customer-vlan"]:
            lines.append(base)
        for row in service["customer-vlan"]:
            child = f"{base} vif-c {row['vlan-id']}"
            cfg = row["config"]
            for key in ("description", "mtu", "vrf"):
                if key in cfg:
                    value = f"'{cfg[key]}'" if key == "description" else str(cfg[key])
                    lines.append(f"{child} {key} {value}")
            for address in cfg.get("address", []):
                lines.append(f"{child} address {address}")
            if cfg.get("enabled") is False:
                lines.append(f"{child} disable")
            if not cfg:
                lines.append(child)
    return lines
