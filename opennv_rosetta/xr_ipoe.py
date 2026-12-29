"""Bounded IOS XR Ethernet IPoE dynamic-template configuration."""

from __future__ import annotations

import re

from .model import ConfigError
from .native import Statement

KEY = "xr-ipoe"
PROFILES = {"iosxr"}
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,63}")
LOOPBACK = re.compile(r"Loopback(?:0|[1-9][0-9]{0,3})")


def _fail() -> None:
    raise ConfigError("Invalid IOS XR IPoE configuration")


def _consume(statement: Statement, templates: dict, declared: set[str], in_container: bool) -> bool:
    parents = statement.parents
    command = statement.command
    if not in_container and not (not parents and command == "dynamic-template"):
        return False
    if not parents:
        if command == "dynamic-template":
            if in_container:
                _fail()
            return True
        return False
    if parents == ("dynamic-template",) and command.startswith("type "):
        match = re.fullmatch(r"type ipsubscriber (\S+)", command)
        if match is None:
            if command.startswith("type ipsubscriber"):
                raise ConfigError("Malformed IOS XR IPoE template header")
            return False
        name = match.group(1)
        if NAME.fullmatch(name) is None:
            raise ConfigError("Invalid IOS XR IPoE template name")
        if name in declared:
            raise ConfigError("Duplicate IOS XR IPoE template")
        declared.add(name)
        templates[name] = {}
        return True
    if len(parents) != 2 or parents[0] != "dynamic-template":
        return False
    header = parents[1]
    if not header.startswith("type ipsubscriber"):
        return False
    match = re.fullmatch(r"type ipsubscriber (\S+)", header)
    if match is None or match.group(1) not in templates:
        raise ConfigError("Malformed or duplicate IOS XR IPoE template")
    config = templates[match.group(1)]
    if command.startswith("accounting "):
        parsed = re.fullmatch(
            r"accounting aaa list (\S+) type session periodic-interval ([1-9][0-9]{0,4})(?: dual-stack-delay ([1-9][0-9]?))?",
            command,
        )
        if (
            parsed is None
            or not NAME.fullmatch(parsed[1])
            or not 1 <= int(parsed[2]) <= 65535
            or (parsed[3] and int(parsed[3]) > 30)
        ):
            raise ConfigError("Unsupported IOS XR IPoE accounting configuration")
        value = {"list": parsed.group(1), "periodic-interval": int(parsed.group(2))}
        if parsed.group(3):
            value["dual-stack-delay"] = int(parsed.group(3))
        _put(config, "accounting", value)
    elif command.startswith("ipv4 "):
        if command == "ipv4 verify unicast source reachable-via rx":
            _put(config, "ipv4-urpf", True)
        else:
            parsed = re.fullmatch(r"ipv4 unnumbered (\S+)", command)
            if parsed is None or LOOPBACK.fullmatch(parsed.group(1)) is None:
                raise ConfigError("Unsupported IOS XR IPoE IPv4 configuration")
            _put(config, "ipv4-unnumbered", parsed.group(1))
    elif command.startswith("ipv6 "):
        if command == "ipv6 enable":
            _put(config, "ipv6-enabled", True)
        elif command == "ipv6 verify unicast source reachable-via rx":
            _put(config, "ipv6-urpf", True)
        else:
            raise ConfigError("Unsupported IOS XR IPoE IPv6 configuration")
    else:
        raise ConfigError("Unsupported IOS XR IPoE template option")
    return True


def _put(config: dict, key: str, value) -> None:
    if key in config:
        raise ConfigError("Duplicate IOS XR IPoE template option")
    config[key] = value


def validate(templates: dict) -> None:
    """Reject empty, incomplete, or out-of-profile template candidates."""
    if templates == {}:
        return
    if (
        not isinstance(templates, dict)
        or set(templates) != {"profile", "template"}
        or templates["profile"] != "iosxr"
        or not isinstance(templates["template"], list)
        or not templates["template"]
    ):
        _fail()
    seen = set()
    allowed = {"name", "accounting", "ipv4-urpf", "ipv4-unnumbered", "ipv6-enabled", "ipv6-urpf"}
    for config in templates["template"]:
        if not isinstance(config, dict) or set(config) - allowed:
            _fail()
        name = config.get("name")
        if not isinstance(name, str) or not NAME.fullmatch(name) or name in seen:
            _fail()
        seen.add(name)
        if "accounting" in config:
            accounting = config["accounting"]
            if (
                not isinstance(accounting, dict)
                or set(accounting) - {"list", "periodic-interval", "dual-stack-delay"}
                or not isinstance(accounting.get("list"), str)
                or not NAME.fullmatch(accounting["list"])
                or type(accounting.get("periodic-interval")) is not int
                or not 1 <= accounting["periodic-interval"] <= 65535
            ):
                _fail()
            if "dual-stack-delay" in accounting and (
                type(accounting["dual-stack-delay"]) is not int
                or not 1 <= accounting["dual-stack-delay"] <= 30
            ):
                _fail()
        if "ipv4-unnumbered" in config and (
            not isinstance(config["ipv4-unnumbered"], str)
            or not LOOPBACK.fullmatch(config["ipv4-unnumbered"])
        ):
            _fail()
        for flag, family in (
            ("ipv4-urpf", "ipv4-unnumbered"),
            ("ipv6-urpf", "ipv6-enabled"),
            ("ipv6-enabled", "ipv6-enabled"),
        ):
            if flag in config and (config[flag] is not True or family not in config):
                _fail()
        if not ("ipv4-unnumbered" in config or "ipv6-enabled" in config):
            raise ConfigError("IOS XR IPoE template needs an address family")


class Projection:
    """Profile-bound consumer for IOS XR IPoE dynamic templates."""

    def __init__(self, profile: str):
        if profile not in PROFILES:
            _fail()
        self.profile = profile
        self.templates: dict = {}
        self._declared: set[str] = set()
        self._container = False

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement):
            return False
        was_container = self._container
        consumed = _consume(statement, self.templates, self._declared, was_container)
        if not statement.parents and statement.command == "dynamic-template":
            self._container = True
        return consumed

    def data(self) -> dict | None:
        if not self._container:
            return None
        data = {
            "profile": self.profile,
            "template": [{"name": name, **config} for name, config in self.templates.items()],
        }
        validate(data)
        return data


def render(profile: str, data: dict) -> str:
    if data == {}:
        return ""
    if profile not in PROFILES or not isinstance(data, dict) or data.get("profile") != profile:
        _fail()
    validate(data)
    result = ["dynamic-template"]
    for config in data["template"]:
        name = config["name"]
        result.append(f" type ipsubscriber {name}")
        accounting = config.get("accounting")
        if accounting:
            command = (
                f"  accounting aaa list {accounting['list']} type session periodic-interval "
                f"{accounting['periodic-interval']}"
            )
            if "dual-stack-delay" in accounting:
                command += f" dual-stack-delay {accounting['dual-stack-delay']}"
            result.append(command)
        if config.get("ipv4-urpf"):
            result.append("  ipv4 verify unicast source reachable-via rx")
        if "ipv4-unnumbered" in config:
            result.append(f"  ipv4 unnumbered {config['ipv4-unnumbered']}")
        if config.get("ipv6-enabled"):
            result.append("  ipv6 enable")
        if config.get("ipv6-urpf"):
            result.append("  ipv6 verify unicast source reachable-via rx")
        result.append(" !")
    result.append("!")
    return "\n".join(result) + "\n"
