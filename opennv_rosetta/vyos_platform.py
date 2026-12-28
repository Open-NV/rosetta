"""Strict, secret-free VyOS update-check, REST flag, and container log settings."""

from __future__ import annotations

import re
from ipaddress import ip_address
from urllib.parse import urlsplit

from .model import ConfigError

PROFILES = {"vyos"}
_CONTAINER_NAME = re.compile(r"[-A-Za-z0-9]+\Z")
_LOG_DRIVERS = {"k8s-file", "journald", "none"}
_DNS_NAME = re.compile(
    r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)*"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\Z"
)


def _check(ok):
    if not ok:
        raise ConfigError("Invalid or unsupported VyOS platform setting")


def _https_url(value):
    _check(
        isinstance(value, str)
        and value
        and len(value) <= 2048
        and re.fullmatch(r"https://[A-Za-z0-9.:\[\]-]+(?:/[A-Za-z0-9_.~/-]*)?", value)
    )
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError:
        _check(False)
    host = parsed.hostname or ""
    try:
        ip_address(host)
        valid_host = True
    except ValueError:
        valid_host = bool(_DNS_NAME.fullmatch(host.rstrip(".")))
    _check(
        parsed.scheme == "https"
        and valid_host
        and len(host) <= 253
        and re.fullmatch(r"(?:\[[0-9a-fA-F:.]+\]|[A-Za-z0-9.-]+)(?::[0-9]+)?", parsed.netloc)
        and not host.endswith("..")
        and not set(parsed.path.split("/")) & {".", ".."}
        and parsed.username is None
        and parsed.password is None
        and not parsed.query
        and not parsed.fragment
        and (port is None or 1 <= port <= 65535)
    )
    return value


def _container_name(value):
    _check(isinstance(value, str) and _CONTAINER_NAME.fullmatch(value))
    return value


def validate(data):
    _check(isinstance(data, dict) and data.get("profile") == "vyos")
    _check(set(data) <= {"profile", "update-check", "https-api", "container"})
    _check(len(data) > 1)

    if "update-check" in data:
        update = data["update-check"]
        _check(isinstance(update, dict) and bool(update))
        _check(set(update) <= {"auto-check", "url"})
        if "auto-check" in update:
            _check(update["auto-check"] is True)
        if "url" in update:
            _https_url(update["url"])

    if "https-api" in data:
        api = data["https-api"]
        _check(isinstance(api, dict) and bool(api))
        _check(set(api) <= {"rest", "strict"})
        if "rest" in api:
            _check(api["rest"] is True)
        if "strict" in api:
            _check(api["strict"] is True)

    if "container" in data:
        rows = data["container"]
        _check(isinstance(rows, list) and bool(rows))
        names = set()
        for row in rows:
            _check(isinstance(row, dict) and set(row) == {"name", "log-driver"})
            name = _container_name(row["name"])
            _check(name not in names)
            names.add(name)
            _check(row["log-driver"] in _LOG_DRIVERS)


class Projection:
    """Own only explicitly supported platform paths, rejecting nearby fields."""

    def __init__(self, profile):
        _check(profile in PROFILES)
        self.config = {"profile": profile}
        self.containers = {}

    def consume(self, stmt):
        fields = stmt.fields
        if not isinstance(fields, tuple) or not fields or fields[0] != "set":
            return False

        if fields[:3] == ("set", "system", "update-check"):
            match fields[3:]:
                case ("auto-check",):
                    update = self.config.setdefault("update-check", {})
                    _check("auto-check" not in update)
                    update["auto-check"] = True
                case ("url", value):
                    update = self.config.setdefault("update-check", {})
                    _check("url" not in update)
                    update["url"] = _https_url(value)
                case _:
                    _check(False)
            return True

        if fields[:4] == ("set", "service", "https", "api"):
            match fields[4:]:
                case ("rest",):
                    api = self.config.setdefault("https-api", {})
                    _check("rest" not in api)
                    api["rest"] = True
                case ("rest", "strict"):
                    api = self.config.setdefault("https-api", {})
                    _check("strict" not in api)
                    api["strict"] = True
                case _:
                    _check(False)
            return True

        if fields[:2] == ("set", "container"):
            match fields[2:]:
                case ("name", name, "log-driver", driver):
                    name = _container_name(name)
                    _check(name not in self.containers and driver in _LOG_DRIVERS)
                    self.containers[name] = driver
                case _:
                    _check(False)
            return True

        return False

    def data(self):
        if self.containers:
            self.config["container"] = [
                {"name": name, "log-driver": self.containers[name]}
                for name in sorted(self.containers)
            ]
        if len(self.config) == 1:
            return None
        validate(self.config)
        return self.config


def render(profile, data):
    _check(profile == "vyos")
    validate(data)
    lines = []
    update = data.get("update-check", {})
    if update.get("auto-check") is True:
        lines.append("set system update-check auto-check")
    if "url" in update:
        lines.append(f"set system update-check url {update['url']}")

    api = data.get("https-api", {})
    if api.get("rest") is True:
        lines.append("set service https api rest")
    if api.get("strict") is True:
        lines.append("set service https api rest strict")

    for row in data.get("container", []):
        lines.append(f"set container name {row['name']} log-driver {row['log-driver']}")
    return "\n".join(lines) + "\n"
