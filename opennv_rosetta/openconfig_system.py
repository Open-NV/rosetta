"""Basic system settings for the bundled OpenConfig System model."""

from .model import ConfigError, ip

_IDENTITY = {"hostname", "domain-name"}
_SERVERS = {"dns": ("name-server", 53), "ntp": ("ntp-server", 123)}
_FIELDS = _IDENTITY | {"name-server", "domain-search", "ntp-server", "ntp-admin-state"}
_ERROR = "Outside the supported OpenConfig System subset"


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
        if field in config:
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
        for server in system.get(service, {}).get("servers", {}).get("server", []):
            server["config"].setdefault("port", port)


def import_system(obj):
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
            config[field] = [row["address"] for row in obj[service]["servers"]["server"]]
    return {"config": config}
