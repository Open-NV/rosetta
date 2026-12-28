"""Explicit VyOS login controls. No user, password, key or default injection."""

from __future__ import annotations

import re
import shlex
from ipaddress import ip_address

from .model import ConfigError

MODE = {"mandatory", "optional"}
GLOBAL = {
    "radius": ("vrf", "security-mode"),
    "tacacs": ("vrf", "security-mode", "timeout", "source-address"),
}
FIELDS = {f"{p}-{k}" for p, keys in GLOBAL.items() for k in keys}
SECOND = "radius-additional-source"


def fail():
    raise ConfigError("Invalid or unsupported VyOS authentication settings")


def literal(value, *, v4=False):
    if not isinstance(value, str) or "%" in value:
        fail()
    try:
        address = ip_address(value)
    except ValueError:
        raise ConfigError("VyOS AAA requires a literal IP address") from None
    if v4 and address.version != 4:
        fail()
    return str(address)


def validate(controls, source):
    if source is not None and literal(source) != source:
        fail()
    if controls is None:
        return
    if not isinstance(controls, dict) or not controls or set(controls) - FIELDS - {SECOND}:
        fail()
    for key, value in controls.items():
        if key == "tacacs-timeout":
            if type(value) is not int or not 1 <= value <= 240:
                fail()
        elif not isinstance(value, str):
            fail()
        elif key == SECOND:
            if (
                source is None
                or literal(value) != value
                or ip_address(source).version == ip_address(value).version
            ):
                fail()
        elif key == "tacacs-source-address":
            if literal(value, v4=True) != value:
                fail()
        elif key.endswith("-vrf"):
            if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,14}", value):
                fail()
        elif value not in MODE:
            fail()


def parse(text):
    from .aaa_servers import AAAConfig, _integer, _server

    controls, servers = {}, {}
    source = None
    for line in text.splitlines():
        try:
            words = shlex.split(line, comments=False)
        except ValueError:
            raise ConfigError("Invalid AAA quoting") from None
        if words[:3] != ["set", "system", "login"]:
            continue
        if len(words) < 6 or words[3] not in GLOBAL:
            fail()
        proto, field = words[3:5]
        if field == "server":
            address = literal(words[5], v4=proto == "tacacs")
            opts = servers.setdefault(("radius" if proto == "radius" else "tacacs+", address), {})
            if words[6:] == ["disable"]:
                key, value = "disabled", True
            else:
                if len(words) != 8:
                    fail()
                key, raw = words[6:]
                limits = {"port": 65535}
                if proto == "radius":
                    limits.update(timeout=240, priority=255)
                if key not in limits:
                    fail()
                value = _integer(raw, 1, limits[key], key)
            if key in opts:
                fail()
            opts[key] = value
            continue
        if len(words) != 6:
            fail()
        value = words[5]
        if proto == "radius" and field == "source-address":
            value = literal(value)
            if source is None:
                source = value
                continue
            key = SECOND
        else:
            if field not in GLOBAL[proto]:
                fail()
            key = f"{proto}-{field}"
            if key == "tacacs-timeout":
                value = _integer(value, 1, 240, "timeout")
            elif key == "tacacs-source-address":
                value = literal(value, v4=True)
        if key in controls:
            fail()
        controls[key] = value
    validate(controls or None, source)
    endpoints = tuple(_server(proto, addr, **options) for (proto, addr), options in servers.items())
    return AAAConfig(servers=endpoints, source_address=source, vyos_login=controls or None)


def lines(config):
    validate(config.vyos_login, config.source_address)
    for server in config.servers:
        radius = server.protocol == "radius"
        protocol = "radius" if radius else "tacacs"
        if literal(server.address, v4=not radius) != server.address:
            fail()
        if server.name or not any((server.port, server.timeout, server.priority, server.disabled)):
            fail()
        if not radius and (server.timeout is not None or server.priority is not None):
            fail()
        if server.timeout is not None and server.timeout > 240:
            fail()
        prefix = f"set system login {protocol} server {server.address}"
        for field in ("port", "priority", "timeout"):
            if (value := getattr(server, field)) is not None:
                yield f"{prefix} {field} {value}"
        if server.disabled:
            yield f"{prefix} disable"
    opts = config.vyos_login or {}
    for source in (config.source_address, opts.get(SECOND)):
        if source:
            yield f"set system login radius source-address {source}"
    for proto, keys in GLOBAL.items():
        for key in keys:
            if (value := opts.get(f"{proto}-{key}")) is not None:
                yield f"set system login {proto} {key} {value}"


def issues(aaa):
    """Apply commit checks from the pinned system_login.py to an assembled device."""
    protocols = {row["protocol"] for row in aaa.get("server", [])}
    options = aaa.get("vyos-login", {})
    if aaa.get("source-address") or any(k.startswith("radius-") for k in options):
        protocols.add("radius")
    if any(k.startswith("tacacs-") for k in options):
        protocols.add("tacacs-plus")
    if not protocols:
        return set()
    result = {"aaa-access-review-required", "vyos-aaa-external-keys-required"}
    if len(protocols) > 1:
        result.add("vyos-aaa-mutually-exclusive-backends")
    for proto in protocols:
        active = [
            s for s in aaa.get("server", []) if s["protocol"] == proto and not s.get("disabled")
        ]
        if not active:
            result.add("vyos-aaa-no-active-server")
        if len(active) > 8:
            result.add("vyos-aaa-active-server-limit")
        if proto == "radius" and sum(s.get("timeout", 2) for s in active) > 50:
            result.add("vyos-aaa-radius-timeout-budget")
    return result
