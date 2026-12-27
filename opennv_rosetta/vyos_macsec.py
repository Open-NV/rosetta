"""VyOS logical MACsec interfaces. No key or key-identifier inputs."""

import re

from .model import ConfigError


def _store(cfg, field, value):
    if field in cfg and cfg[field] != value:
        raise ConfigError("Conflicting VyOS MACsec settings")
    cfg[field] = value


def security_option(settings, parts):
    """Match only public settings. A key or unknown option always fails closed."""
    match parts:
        case ["source-interface", source]:
            _store(settings, "source-interface", source)
        case ["security", "cipher", cipher]:
            _store(settings, "cipher", cipher)
        case ["security", "encrypt"]:
            _store(settings, "encrypt", True)
        case ["security", "mka", "priority", value] | ["security", "replay-window", value]:
            if not re.fullmatch(r"0|[1-9][0-9]{0,9}", value):
                raise ConfigError("Invalid MACsec number")
            field = "mka-priority" if parts[1] == "mka" else "replay-window"
            _store(settings, field, int(value))
        case ["security", "static", "peer", name, *tail]:
            peers = settings.setdefault("static-peer", [])
            peer = next((p for p in peers if p["name"] == name), None)
            if peer is None:
                peer = {"name": name}
                peers.append(peer)
            match tail:
                case ["disable"]:
                    _store(peer, "disabled", True)
                case ["mac", address]:
                    _store(peer, "mac", address.lower())
                case _:
                    return False
        case _:
            return False
    return True


def validate_interface(cfg):
    if "vyos-macsec" not in cfg:
        return
    allowed = {"name", "description", "enabled", "address", "vrf", "mtu", "vyos-macsec"}
    if (
        set(cfg) - allowed
        or not re.fullmatch("macsec[0-9]+", cfg["name"])
        or cfg.get("mtu", 0) > 16000
        or cfg.get("enabled") is True
    ):
        raise ConfigError("Unsupported attributes on a VyOS MACsec interface")
    settings = cfg["vyos-macsec"]
    if "mka-priority" in settings and "static-peer" in settings:
        raise ConfigError("Cannot combine MKA and static MACsec peers")
    macs = set()
    for peer in settings.get("static-peer", []):
        address = peer["mac"]
        if address in macs or int(address[:2], 16) & 1 or address == "00:00:00:00:00:00":
            raise ConfigError("Expected distinct unicast MACsec peer addresses")
        macs.add(address)


def render(base, settings):
    yield base + " source-interface " + settings["source-interface"]
    sec = base + " security "
    if "cipher" in settings:
        yield sec + "cipher " + settings["cipher"]
    if settings.get("encrypt"):
        yield sec + "encrypt"
    if "replay-window" in settings:
        yield sec + f"replay-window {settings['replay-window']}"
    if "mka-priority" in settings:
        yield sec + f"mka priority {settings['mka-priority']}"
    for peer in settings.get("static-peer", []):
        prefix = sec + "static peer " + peer["name"]
        yield prefix + " mac " + peer["mac"]
        if peer.get("disabled"):
            yield prefix + " disable"
