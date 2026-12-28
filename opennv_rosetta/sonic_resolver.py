"""SONiC resolver options and named NTP associations, including observed DB shapes."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError, ip
from .policy import store

_LIMITS = {"attempts": (1, 5), "ndots": (0, 15), "timeout": (1, 30)}
_OPTIONS = {
    "association-type": {"server", "pool"},
    "iburst": {"on", "off"},
    "admin-state": {"enabled", "disabled"},
    "trusted": {"yes", "no"},
}
_DNS_LABEL = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?")


def _need(test):
    if not test:
        raise ConfigError("Invalid or unsupported SONiC resolver or time source")


def _literal(value):
    try:
        return ipaddress.ip_address(value)
    except (TypeError, ValueError):
        return None


def _host(value):
    _need(isinstance(value, str))
    if _literal(value):
        _need(ip(value) == value)
    else:
        _need(1 <= len(value) <= 253 and not re.fullmatch("[0-9.]+", value))
        _need(all(_DNS_LABEL.fullmatch(label) for label in value.split(".")))


def consume(cfg, table, key, fields):
    if table == "DNS_OPTIONS":
        _need(key == "GLOBAL" and fields and set(fields) <= _LIMITS.keys() | {"search"})
        opts = {}
        for k, v in fields.items():
            if k == "search":
                if isinstance(v, str):
                    opts["scalar-search"] = True
                    v = [v]
                _need(isinstance(v, list) and v)
                store(cfg, "domain-search", v)
            else:
                _need(isinstance(v, str) and re.fullmatch(r"0|[1-9][0-9]?", v))
                opts[k] = int(v)
        if opts:
            store(cfg, "sonic-dns-options", opts)
        return True
    if table != "NTP_SERVER":
        return False
    # Leave conventional numeric-address rows with the shared NTP projection.
    if _literal(key) and not {"association_type", "trusted", "resolve_as"} & fields.keys():
        return False
    _need(
        set(fields)
        <= {"association_type", "server_address", "admin_state", "iburst", "trusted", "resolve_as"}
    )
    row = {"host": key}
    for k, v in fields.items():
        if k == "server_address":
            _need(v == key)
            row["explicit-address"] = True
        else:
            row[k.replace("_", "-")] = v
    cfg.setdefault("sonic-ntp-association", []).append(row)
    return True


def validate(system):
    if "sonic-dns-options" in system:
        opts = system["sonic-dns-options"]
        _need(isinstance(opts, dict) and opts and opts.keys() <= _LIMITS.keys() | {"scalar-search"})
        if "scalar-search" in opts:
            _need(opts["scalar-search"] is True and len(system.get("domain-search", [])) == 1)
        for key, (minimum, maximum) in _LIMITS.items():
            if key in opts:
                _need(type(opts[key]) is int and minimum <= opts[key] <= maximum)
    seen = set(system.get("ntp-server", []))
    for row in system.get("sonic-ntp-association", []):
        _need(
            isinstance(row, dict)
            and row.keys() <= _OPTIONS.keys() | {"host", "explicit-address", "resolve-as"}
        )
        host = row.get("host")
        _host(host)
        _need(host.casefold() not in seen)
        seen.add(host.casefold())
        if _literal(host):
            _need(bool(row.keys() & {"association-type", "resolve-as", "trusted"}))
        if "explicit-address" in row:
            _need(row["explicit-address"] is True)
        if "resolve-as" in row:
            _host(row["resolve-as"])
        for k, choices in _OPTIONS.items():
            if k in row:
                _need(isinstance(row[k], str) and row[k] in choices)


def write(system, db):
    validate(system)
    if opts := system.get("sonic-dns-options"):
        target = db.setdefault("DNS_OPTIONS", {}).setdefault("GLOBAL", {})
        for key, value in opts.items():
            if key == "scalar-search":
                target["search"] = system["domain-search"][0]
            else:
                target[key] = str(value)
    for source in system.get("sonic-ntp-association", []):
        rows = db.setdefault("NTP_SERVER", {})
        key = source["host"]
        _need(key not in rows)
        fields = {
            name.replace("-", "_"): value
            for name, value in source.items()
            if name not in {"host", "explicit-address"}
        }
        if source.get("explicit-address"):
            fields["server_address"] = key
        rows[key] = fields


def review(system):
    issues = set()
    if opts := system.get("sonic-dns-options"):
        if opts.get("scalar-search"):
            issues.add("sonic-dns-observed-scalar-search-review-required")
        if not system.get("name-server"):
            issues.add("sonic-dns-resolver-dependency-unconfirmed")
    for source in system.get("sonic-ntp-association", []):
        issues.add("sonic-ntp-service-and-reachability-review-required")
        if not _literal(source["host"]) and not system.get("name-server"):
            issues.add("sonic-ntp-name-resolution-unconfirmed")
    return issues
