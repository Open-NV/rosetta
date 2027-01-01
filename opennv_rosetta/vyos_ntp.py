"""VyOS chrony service and per-server options, including NIC timestamp filters."""

import re
from ipaddress import ip_address

from .model import ConfigError, ip
from .vyos_interface_route import check_interface, check_vrf_name

KEY = "vyos-ntp"
FLAGS = ("ptp", "prefer", "pool", "noselect", "nts", "interleave", "extfield-f323")
NUMERIC = {"minpoll": 24, "maxpoll": 24, "presend": 10}
EXTRA = (set(FLAGS) | NUMERIC.keys()) - {"prefer", "ptp"}
_LABEL = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?")


def endpoint(value):
    """Use the existing IP representation or a fully qualified DNS name."""
    try:
        return ip(value)
    except ConfigError:
        if not isinstance(value, str) or len(value) > 253:
            raise ConfigError("Expected an NTP server name or address") from None
    parts = value.split(".")
    if len(parts) < 2 or parts[-1].isdigit() or not all(_LABEL.fullmatch(p) for p in parts):
        raise ConfigError("Invalid NTP server name")
    return value


def _dns(value):
    try:
        ip_address(value)
    except ValueError:
        return True
    return False


def _once(target, name, value):
    if name in target:
        raise ConfigError("Duplicate VyOS NTP setting")
    target[name] = value


def _number(token):
    if not re.fullmatch(r"0|[1-9][0-9]{0,4}", token):
        raise ConfigError("Invalid VyOS NTP number")
    return int(token)


def consume(projection, path):
    system = projection.system
    match path:
        case ("server", address):
            projection.ntp(address)
        case ("server", address, flag) if flag in FLAGS:
            projection.ntp(address, **{flag: True})
        case ("server", address, field, value) if field in NUMERIC:
            projection.ntp(address, **{field: _number(value)})
        case ("ptp",):
            if projection.vyos_ntp_explicit_ptp:
                raise ConfigError("Duplicate VyOS NTP transport")
            projection.vyos_ntp_explicit_ptp = True
            system["ntp-ptp"] = True
        case ("ptp", "port", port):
            value = _number(port)
            if not 1 <= value <= 65535:
                raise ConfigError("NTP PTP transport port is outside the valid range")
            # VyOS 'show configuration commands' can emit just the child.
            system["ntp-ptp"] = True
            _once(system, "ntp-ptp-port", value)
        case ("timestamp", "interface", name, *tail):
            rows = system.setdefault(KEY, {}).setdefault("timestamp-interface", [])
            row = next((r for r in rows if r["name"] == name), None)
            if row is None:
                row = {"name": name}
                rows.append(row)
            elif not tail:
                raise ConfigError("Duplicate NTP timestamp interface")
            if tail:
                if len(tail) != 2 or tail[0] != "receive-filter":
                    raise ConfigError("Unknown NTP timestamp setting")
                _once(row, "receive-filter", tail[1])
        case ("allow-client", "address", addr):
            value = ip(addr, "network" if "/" in addr else "host")
            system.setdefault(KEY, {}).setdefault("allow-client", []).append(value)
        case (("listen-address" | "source-address") as field, addr):
            system.setdefault(KEY, {}).setdefault(field, []).append(ip(addr))
        case ("local-stratum", value):
            _once(system.setdefault(KEY, {}), "local-stratum", _number(value))
        case (("leap-second" | "vrf" | "source-interface" | "interface") as field, value):
            _once(system.setdefault(KEY, {}), field, value)
        case _:
            return False
    return True


def validate(system):
    servers = system.get("ntp-server", [])
    if any(endpoint(s) != s for s in servers) or len({s.lower() for s in servers}) != len(servers):
        raise ConfigError("Use distinct NTP names and canonical IP addresses")
    for item in system.get("ntp-options", []):
        cfg = item.get("config", {})
        if any(cfg[k] is not True for k in EXTRA.intersection(FLAGS) & cfg.keys()):
            raise ConfigError("An explicit VyOS NTP flag must be true")
        for key in NUMERIC.keys() & cfg.keys():
            if type(cfg[key]) is not int or not 0 <= cfg[key] <= NUMERIC[key]:
                raise ConfigError("Invalid NTP poll or presend value")
        if "minpoll" in cfg and "maxpoll" in cfg and cfg["minpoll"] > cfg["maxpoll"]:
            raise ConfigError("NTP minpoll exceeds maxpoll")
    if KEY not in system:
        return
    data = system[KEY]
    if not data:
        raise ConfigError("Empty VyOS NTP options")
    if "vrf" in data:
        check_vrf_name(data["vrf"], "NTP VRF")
    for field in ("interface", "source-interface"):
        if field in data:
            check_interface(data[field])
    for row in data.get("timestamp-interface", []):
        if row["name"] != "all":
            check_interface(row["name"])
    for field in ("listen-address", "source-address"):
        seen = set()
        for value in data.get(field, []):
            if ip(value) != value or ip_address(value).version in seen:
                raise ConfigError("Expected at most one NTP address per family and binding")
            seen.add(ip_address(value).version)
    for value in data.get("allow-client", []):
        if ip(value, "network" if "/" in value else "host") != value:
            raise ConfigError("Use a canonical NTP client address or network")


def require_target(platform, system):
    if platform != "vyos" and (
        KEY in system
        or any(_dns(addr) for addr in system.get("ntp-server", []))
        or any(EXTRA.intersection(r.get("config", {})) for r in system.get("ntp-options", []))
    ):
        raise ConfigError("These NTP settings require a VyOS target")


def lines(system):
    data = system.get(KEY, {})
    prefix = "set service ntp"
    for key in ("vrf", "interface", "source-interface", "local-stratum", "leap-second"):
        if key in data:
            yield f"{prefix} {key} {data[key]}"
    for key in ("source-address", "listen-address", "allow-client"):
        path = "allow-client address" if key == "allow-client" else key
        for address in data.get(key, []):
            yield f"{prefix} {path} {address}"
    for row in data.get("timestamp-interface", []):
        cmd = f"{prefix} timestamp interface {row['name']}"
        if "receive-filter" in row:
            cmd += " receive-filter " + row["receive-filter"]
        yield cmd
    attributes = {r["address"]: r["config"] for r in system.get("ntp-options", [])}
    for server in system.get("ntp-server", []):
        options = attributes.get(server, {})
        if options.keys() - FLAGS - NUMERIC.keys() or options.get("prefer") is False:
            raise ConfigError("NTP server options are outside the VyOS profile")
        cmd = f"{prefix} server {server}"
        if not options:
            yield cmd
        for key in FLAGS:
            if options.get(key):
                yield f"{cmd} {key}"
        for key in NUMERIC:
            if key in options:
                yield f"{cmd} {key} {options[key]}"


def references(system, interfaces, vrfs, ref):
    """Check declared interface membership and source addresses in a complete candidate."""
    data = system.get(KEY)
    if not data:
        return
    vrf = data.get("vrf")
    if vrf is not None:
        ref("vyos-ntp-vrf", 1, vrf in vrfs)
    names = {row["name"] for row in interfaces} | {"lo"}
    bound = {row["name"]: row["config"] for row in interfaces if row["config"].get("vrf") == vrf}
    if vrf is None:
        bound.setdefault("lo", {})
    for field in ("interface", "source-interface"):
        if field in data:
            ref("vyos-ntp-" + field, 1, data[field] in bound)
    addresses = {
        prefix.split("/")[0] for cfg in bound.values() for prefix in cfg.get("address", [])
    }
    if vrf is None:
        addresses.update(("127.0.0.1", "::1"))
    for index, addr in enumerate(data.get("source-address", []), 1):
        ref("vyos-ntp-source-address", index, addr in addresses)
    for index, row in enumerate(data.get("timestamp-interface", []), 1):
        ref("vyos-ntp-timestamp-interface", index, row["name"] == "all" or row["name"] in names)


def review(system):
    data = system.get(KEY, {})
    issues = set()
    if data.get("timestamp-interface"):
        issues.add("vyos-ntp-nic-timestamp-capability-review-required")
        if any(row.get("receive-filter", "none") == "none" for row in data["timestamp-interface"]):
            issues.add("vyos-ntp-service-health-after-commit-review-required")
    if data.keys() & {"vrf", "interface", "source-interface", "source-address", "listen-address"}:
        issues.add("vyos-ntp-interface-address-and-vrf-review-required")
    if "allow-client" in data:
        issues.add("vyos-ntp-client-access-review-required")
    if "local-stratum" in data:
        issues.add("vyos-ntp-local-clock-source-review-required")
    if any(_dns(value) for value in system.get("ntp-server", [])):
        issues.add("vyos-ntp-dns-resolution-review-required")
    for item in system.get("ntp-options", []):
        cfg = item["config"]
        if cfg.keys() & {"nts", "interleave", "extfield-f323"}:
            issues.add("vyos-ntp-peer-and-trust-review-required")
        if cfg.get("minpoll", 6) > cfg.get("maxpoll", 10):
            issues.add("vyos-ntp-poll-bounds-and-defaults-review-required")
        if cfg.get("noselect") and cfg.get("prefer"):
            issues.add("vyos-ntp-preferred-source-excluded")
    return issues
