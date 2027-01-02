"""Basic system settings for the bundled OpenConfig System model."""

from .model import ConfigError, ip

_IDENTITY = {"hostname", "domain-name"}
_SERVERS = {"dns": ("name-server", 53), "ntp": ("ntp-server", 123)}
_FIELDS = _IDENTITY | {
    "name-server",
    "domain-search",
    "ntp-server",
    "ntp-admin-state",
    "ntp-options",
    "sonic-ntp-association",
}
_ERROR = "Outside the supported OpenConfig System subset"


def _is_address(value):
    try:
        return ip(value) == value
    except ConfigError:
        return False


def check_system_profile(system, platform):
    """Check target capabilities before promising an OpenConfig conversion."""
    if platform == "iosxe_sdwan" and "domain-search" in system:
        raise ConfigError("Managed IOS XE DNS search list support is unverified")
    if platform == "nxos" and len(system.get("name-server", [])) > 6:
        raise ConfigError("NX-OS supports up to six DNS servers per context")
    if "ntp-admin-state" in system and platform not in (None, "sonic"):
        raise ConfigError("The explicit NTP service state needs a SONiC target")
    if "sonic-ntp-association" in system and platform != "sonic":
        raise ConfigError("Specify SONiC for named CONFIG_DB time sources")
    if any(not _is_address(addr) for addr in system.get("ntp-server", [])) and platform != "vyos":
        raise ConfigError("Specify VyOS for a named time source")
    for option in system.get("ntp-options", []):
        fields = option["config"]
        if (
            ("prefer" in fields and platform in {None, "sonic"})
            or ("version" in fields and platform in {None, "eos", "vyos"})
            or ("iburst" in fields and platform != "sonic")
            or ("pool" in fields and platform != "vyos")
        ):
            raise ConfigError("Unsupported NTP option for the selected profile")


def _time_servers(config):
    options = {row["address"]: row["config"] for row in config.get("ntp-options", [])}
    for address in config.get("ntp-server", []):
        flags = options.get(address, {})
        if flags.keys() - {"prefer", "version", "pool", "iburst"} or flags.get("prefer") is False:
            raise ConfigError(_ERROR)
        cfg = {"address": address, "port": 123}
        if flags.get("pool"):
            if _is_address(address):
                raise ConfigError("An OpenConfig NTP pool requires a DNS name")
            cfg["association-type"] = "POOL"
        if "iburst" in flags:
            cfg["iburst"] = flags["iburst"] == "on"
        cfg.update({key: flags[key] for key in ("prefer", "version") if key in flags})
        yield {"address": address, "config": cfg}
    for row in config.get("sonic-ntp-association", []):
        address = row["host"]
        if _is_address(address) or row.keys() - {"host", "association-type", "iburst"}:
            raise ConfigError(_ERROR)
        cfg = {"address": address, "port": 123}
        if "association-type" in row:
            cfg["association-type"] = row["association-type"].upper()
        if "iburst" in row:
            cfg["iburst"] = row["iburst"] == "on"
        yield {"address": address, "config": cfg}


def _read_time_servers(rows, config, platform):
    for row in rows:
        address = row["address"]
        cfg = row["config"]
        association = cfg.get("association-type")
        if association not in (None, "SERVER", "POOL"):
            raise ConfigError("A symmetric NTP peer is not a client association")
        if platform == "sonic" and not _is_address(address):
            domain = {"host": address}
            if association:
                domain["association-type"] = association.lower()
            if "iburst" in cfg:
                domain["iburst"] = "on" if cfg["iburst"] else "off"
            config.setdefault("sonic-ntp-association", []).append(domain)
            continue
        config.setdefault("ntp-server", []).append(address)
        flags = {k: cfg[k] for k in ("prefer", "version") if k in cfg}
        if association == "POOL":
            flags["pool"] = True
        if "iburst" in cfg:
            flags["iburst"] = "on" if cfg["iburst"] else "off"
        if flags:
            config.setdefault("ntp-options", []).append({"address": address, "config": flags})


def export_system(system):
    """Project validated native leaves without inferring any service enablement."""
    config = system["config"]
    if system.keys() != {"config"} or not config or config.keys() - _FIELDS:
        raise ConfigError(_ERROR)
    result = {}
    if config.keys() & _IDENTITY:
        result["config"] = {key: value for key, value in config.items() if key in _IDENTITY}
    if "domain-search" in config:
        if not config["domain-search"]:
            raise ConfigError(_ERROR)
        result["dns"] = {"config": {"search": list(config["domain-search"])}}
    if "ntp-admin-state" in config:
        result["ntp"] = {"config": {"enabled": config["ntp-admin-state"] == "enabled"}}
    for service, (field, port) in _SERVERS.items():
        if service == "ntp":
            servers = list(_time_servers(config))
            if servers:
                result.setdefault("ntp", {})["servers"] = {"server": servers}
            elif "ntp-server" in config or "sonic-ntp-association" in config:
                raise ConfigError(_ERROR)
        elif field in config:
            addresses = config[field]
            if not addresses or any(ip(address) != address for address in addresses):
                raise ConfigError(_ERROR)
            result.setdefault(service, {})["servers"] = {
                "server": [
                    {"address": address, "config": {"address": address, "port": port}}
                    for address in addresses
                ]
            }
    return result


def expand_default_ports(system):
    """Fill absent default ports in a private copy used only for comparison."""
    for service, (_, port) in _SERVERS.items():
        rows = system.get(service, {}).get("servers", {}).get("server", [])
        if service == "ntp":
            rows.sort(key=lambda r: r["address"])
        for server in rows:
            cfg = server["config"]
            cfg.setdefault("port", port)
            if service == "ntp" and cfg.get("association-type") == "SERVER":
                del cfg["association-type"]


def import_system(obj, platform=None):
    """Extract supported leaves. The caller checks the full re-export for extra settings."""
    config = {k: v for k, v in obj.get("config", {}).items() if k in _IDENTITY}
    dns = obj.get("dns", {}).get("config", {})
    if "search" in dns:
        config["domain-search"] = list(dns["search"])
    ntp = obj.get("ntp", {}).get("config", {})
    if "enabled" in ntp:
        if type(ntp["enabled"]) is not bool:
            raise ConfigError(_ERROR)
        config["ntp-admin-state"] = "enabled" if ntp["enabled"] else "disabled"
    for service, (field, _) in _SERVERS.items():
        if "servers" in obj.get(service, {}):
            rows = obj[service]["servers"]["server"]
            if service == "ntp":
                _read_time_servers(rows, config, platform)
            else:
                config[field] = [row["address"] for row in rows]
    return {"config": config}
