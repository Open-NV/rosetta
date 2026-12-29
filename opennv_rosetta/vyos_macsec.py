"""VyOS MACsec public fields and fixed lab markers. Never store key material."""

import re

from .model import ConfigError


def _store(cfg, field, value):
    if field in cfg and cfg[field] != value:
        raise ConfigError("Conflicting VyOS MACsec settings")
    cfg[field] = value


# These are exact public fixture labels. They never come from an environment,
# a key provider or a user-supplied identifier. The static fixture
# uses its original CAK label for the local transmit SAK.
MARKERS = {
    "mka-cak": "${LAB_CAK_128_HEX}",
    "mka-ckn": "${LAB_CKN_64_HEX}",
    "static-tx": "${LAB_CAK_128_HEX}",
    "static-rx": "${LAB_PEER_CAK_128_HEX}",
}
MARKERS_256 = {
    "mka-cak": "${LAB_CAK_256_HEX}",
    "static-tx": "${LAB_SAK_256_HEX}",
    "static-rx": "${LAB_PEER_SAK_256_HEX}",
}


def _template(target, slot, value):
    if value == MARKERS.get(slot):
        field = slot + "-template"
    elif value == MARKERS_256.get(slot):
        field = slot + "-256-template"
    else:
        raise ConfigError("Expected a single fixed public MACsec marker")
    if field in target or slot + "-template" in target or slot + "-256-template" in target:
        raise ConfigError("Expected a single fixed public MACsec marker")
    target[field] = True


def security_option(settings, parts):
    """Only recognize public fields and the exact pinned fixture spellings."""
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
        case ["security", "mka", ("cak" | "ckn") as role, value]:
            _template(settings, "mka-" + role, value)
        case ["security", "static", "key", value]:
            _template(settings, "static-tx", value)
        case ["security", "static", "peer", name, *tail]:
            peers = settings.setdefault("static-peer", [])
            peer = next((p for p in peers if p["name"] == name), None)
            if peer is None:
                peer = {"name": name}
                peers.append(peer)
            match tail:
                case ["disable"]:
                    _store(peer, "disabled", True)
                case ["key", value]:
                    _template(peer, "static-rx", value)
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
    peers = settings.get("static-peer", [])
    mka_cak = {"mka-cak-template", "mka-cak-256-template"} & settings.keys()
    mka = mka_cak | ({"mka-ckn-template"} & settings.keys())
    tx_slots = {"static-tx-template", "static-tx-256-template"} & settings.keys()
    tx = bool(tx_slots)
    rx_slots = {"static-rx-template", "static-rx-256-template"}
    rx = sum(bool(rx_slots & peer.keys()) for peer in peers)
    if mka or tx or rx:
        expected_cipher = (
            "gcm-aes-256"
            if "mka-cak-256-template" in mka_cak
            or "static-tx-256-template" in tx_slots
            or any("static-rx-256-template" in p for p in peers)
            else "gcm-aes-128"
        )
        if settings.get("cipher") != expected_cipher:
            raise ConfigError("Fixed VyOS lab markers require the matching explicit cipher")
        if mka and (len(mka) != 2 or len(mka_cak) != 1 or tx or peers):
            raise ConfigError("Expected both MKA markers without static settings")
        if (tx or rx) and not (tx and len(tx_slots) == 1 and rx == len(peers) == 1):
            raise ConfigError("Static lab markers require one transmit and one receive slot")
        if tx and any(
            ("static-rx-256-template" in p) != ("static-tx-256-template" in tx_slots) for p in peers
        ):
            raise ConfigError("Static VyOS lab markers must use one cipher width")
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
    for key, command in (
        ("mka-cak", "mka cak"),
        ("mka-ckn", "mka ckn"),
        ("static-tx", "static key"),
    ):
        if settings.get(key + "-template"):
            yield sec + command + " '" + MARKERS[key] + "'"
        if settings.get(key + "-256-template"):
            yield sec + command + " '" + MARKERS_256[key] + "'"
    if "mka-priority" in settings:
        yield sec + f"mka priority {settings['mka-priority']}"
    for peer in settings.get("static-peer", []):
        prefix = sec + "static peer " + peer["name"]
        yield prefix + " mac " + peer["mac"]
        if peer.get("static-rx-template"):
            yield prefix + " key '" + MARKERS["static-rx"] + "'"
        if peer.get("static-rx-256-template"):
            yield prefix + " key '" + MARKERS_256["static-rx"] + "'"
        if peer.get("disabled"):
            yield prefix + " disable"
