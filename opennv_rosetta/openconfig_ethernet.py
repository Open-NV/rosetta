"""Map port settings without conflating fixed rates, advertisements and link state."""

import re

from . import ethernet
from . import openconfig_switching as sw
from .model import ConfigError

AUTO = "auto-negotiate"
SPEED = "port-speed"
DUPLEX = "duplex-mode"
PAUSE = "enable-flow-control"
FIELDS = {AUTO, SPEED, DUPLEX, PAUSE}
RATES = {
    mbps: "openconfig-if-ethernet:SPEED_" + label
    for mbps, label in (
        (10, "10MB"),
        (100, "100MB"),
        (1000, "1GB"),
        (2500, "2500MB"),
        (5000, "5GB"),
        (10000, "10GB"),
        (25000, "25GB"),
        (40000, "40GB"),
        (50000, "50GB"),
        (100000, "100GB"),
    )
}
BY_ID = {identity: rate for rate, identity in RATES.items()}
SONIC = {"sonic-autonegotiation", "speed-mbps", "sonic-advertised-speeds"}
COPPER = re.compile(r"(?:FastEthernet|GigabitEthernet)[0-9]+(?:/[0-9]+){0,3}")
GIGABIT = re.compile(r"GigabitEthernet[0-9]+(?:/[0-9]+){0,3}")
SDWAN = "iosxe_sdwan"
UNSUPPORTED = "Cannot preserve these Ethernet settings on the selected platform"


def _require(ok, message=UNSUPPORTED):
    if not ok:
        raise ConfigError(message)


def _rate(speed):
    _require(speed in RATES, "No matching speed in the bundled OpenConfig Ethernet model")
    return RATES[speed]


def _sonic(cfg):
    _require("sonic-autonegotiation" in cfg, "Specify SONiC autoneg before mapping PORT rates")
    auto = cfg["sonic-autonegotiation"]
    result = {AUTO: auto}
    if "speed-mbps" in cfg:
        _require(not auto, "SONiC speed is separate from advertised speeds during negotiation")
        result[SPEED] = _rate(cfg["speed-mbps"])
    if "sonic-advertised-speeds" in cfg:
        rates = cfg["sonic-advertised-speeds"]
        _require(
            auto and len(rates) == 1 and rates != ["all"],
            "OpenConfig requires a single active advertised speed",
        )
        result[SPEED] = _rate(rates[0])
    return result


def _pause(opts, result):
    if opts.pop("disable-flow-control", False):
        result[PAUSE] = False
    if "send-pause" in opts or "receive-pause" in opts:
        tx, rx = opts.pop("send-pause", None), opts.pop("receive-pause", None)
        _require(
            type(tx) is bool and tx is rx,
            "OpenConfig needs matching explicit on/off settings in both pause directions",
        )
        result[PAUSE] = tx


def _cli(name, settings, platform):
    opts = dict(settings)
    _require(opts.pop("profile") == platform, "Supply the matching Ethernet source platform")
    result = {}
    _pause(opts, result)
    if not opts:
        return result
    rates = opts.pop("advertised-speeds-mbps", None)
    speed = opts.pop("speed-mbps", None)
    duplex = opts.pop("duplex", None)
    automatic_speed = opts.pop("speed-auto", False)
    auto = opts.pop("autonegotiation", None)
    combined = opts.pop("port-settings", False)
    mode = opts.pop("eos-speed-mode", None)
    _require(not opts, "Additional Ethernet settings need the native Rosetta model")
    if rates:
        _require(len(rates) == 1, "OpenConfig cannot preserve a list of advertised speeds")
        _require(duplex is None and auto is not False)
        return {**result, AUTO: True, SPEED: _rate(rates[0])}
    if mode:
        _require(
            re.fullmatch(r"(?:auto |forced )[0-9.]+[gm](?:full|half)?", mode),
            "Cannot discard EOS lane count, media choice or implicit speed mode",
        )
    if automatic_speed or duplex == "auto":
        _require(automatic_speed and auto is None and (duplex == "auto" or platform == "eos"))
        duplex = None
    auto = ethernet.paired_negotiation(name, settings)
    _require(
        auto is not None, "Include both fixed speed and duplex or specify negotiation explicitly"
    )
    if platform == "nxos":
        _require(auto, "Disabling 25G negotiation does not configure a fixed rate")
    if auto and (speed or duplex) and platform in {"iosxe", SDWAN, "iosxr"}:
        raise ConfigError("A configured Cisco speed or duplex is not an advertised rate")
    if platform in ethernet.IOS and (automatic_speed or (speed and not combined)):
        _require(COPPER.fullmatch(name))
    result[AUTO] = auto
    if speed is not None:
        result[SPEED] = _rate(speed)
    if duplex is not None:
        result[DUPLEX] = duplex.upper()
    return result


def take_native(device, platform):
    """Extract controls from a private copy before processing VLANs and members."""
    controls = {}
    for row in device.get("interfaces", {}).get("interface", []):
        cfg, name = row["config"], row["name"]
        if SONIC.intersection(cfg):
            _require(platform == "sonic" and re.fullmatch(r"Ethernet[0-9]+", name))
            controls[name] = _sonic({key: cfg.pop(key) for key in SONIC if key in cfg})
        if "ethernet" in cfg:
            _require(name not in controls)
            controls[name] = _cli(name, cfg.pop("ethernet"), platform)
    return controls


def read(port, controls):
    """Hold Ethernet settings separately until the target names are known."""
    cfg = port.get(sw.ETHERNET, {}).get("config", {})
    fields = {key: cfg[key] for key in FIELDS if key in cfg}
    if fields:
        _require(port["config"]["type"] == sw.ETH)
        _require(
            AUTO in fields or fields.keys() == {PAUSE},
            "Specify auto-negotiate to distinguish a fixed setting from an advertisement",
        )
        _require(SPEED not in fields or fields[SPEED] in BY_ID)
        _require(all(type(fields[key]) is bool for key in (AUTO, PAUSE) if key in fields))
        controls[port["name"]] = fields


def emit(controls, ports):
    by_name = {p["name"]: p for p in ports}
    for name, fields in controls.items():
        port = by_name[name]
        _require(port["config"]["type"] == sw.ETH)
        port.setdefault(sw.ETHERNET, {}).setdefault("config", {}).update(fields)


def _eos(auto, speed, duplex):
    if speed is None:
        _require(auto and duplex is None)
        return {"speed-auto": True}
    if speed == 1000 and duplex and not auto:
        # A bare 1000full has media-specific behavior. Preserve an explicit
        # force request and leave PHY support to the device review.
        return {"speed-mbps": speed, "duplex": duplex, "autonegotiation": False}
    if speed in (10, 100) and duplex:
        return {
            "speed-mbps": speed,
            "duplex": duplex,
            **({"autonegotiation": True} if auto else {}),
        }
    # Only synthesize explicit modes. Do not guess a lane count, transceiver,
    # or whether a bare rate forces negotiation off.
    _require(duplex != "half")
    mode = ("auto " if auto else "forced ") + f"{speed / 1000:g}g" + (duplex or "")
    if mode in ethernet.EOS_SPEED_MODE:
        return {
            "eos-speed-mode": mode,
            "speed-mbps": speed,
            "autonegotiation": auto,
            **({"duplex": duplex} if duplex else {}),
        }
    _require(speed in (10000, 40000, 100000) and duplex == "full")
    return {"speed-mbps": speed, "duplex": duplex, "autonegotiation": auto}


def _cli_target(platform, name, fields):
    opts = {"profile": platform}
    if PAUSE in fields:
        pause = fields[PAUSE]
        if platform == "vyos" and not pause:
            opts["disable-flow-control"] = True
        else:
            _require(
                platform == "eos"
                or platform in ethernet.IOS
                and (GIGABIT.fullmatch(name) or ethernet.CATALYST_10G.fullmatch(name))
            )
            opts["receive-pause"] = opts["send-pause"] = pause
    if AUTO not in fields:
        return opts
    speed = BY_ID.get(fields.get(SPEED))
    duplex = fields.get(DUPLEX, "").lower() or None
    auto = fields[AUTO]
    if platform == "eos":
        opts.update(_eos(auto, speed, duplex))
        return opts
    if platform in ethernet.IOS | {SDWAN} and auto and speed:
        _require(speed in (10, 100, 1000) and GIGABIT.fullmatch(name) and duplex is None)
        opts["advertised-speeds-mbps"] = [speed]
        if platform == SDWAN:
            opts.update({"port-settings": True, "autonegotiation": True})
        return opts
    if platform == "nxos":
        _require(auto and speed == 25000 and duplex is None)
    elif platform == "iosxr":
        _require(GIGABIT.fullmatch(name) and duplex is None and not (auto and speed))
    elif platform in {"ios", "vyos"} or (
        platform == "iosxe"
        and COPPER.fullmatch(name)
        and speed in (10, 100)
        and duplex
        and not auto
    ):
        _require(platform == "vyos" or COPPER.fullmatch(name))
        if auto:
            _require(not speed and not duplex)
            return {**opts, "speed-auto": True, "duplex": "auto"}
        _require(speed and duplex and (platform == "vyos" or speed in (10, 100)))
        return {**opts, "speed-mbps": speed, "duplex": duplex}
    elif platform in {"iosxe", SDWAN}:
        if speed or duplex:
            _require(not auto and GIGABIT.fullmatch(name) and speed in (None, 10, 100, 1000))
            opts["port-settings"] = True
        else:
            _require(GIGABIT.fullmatch(name) or name.startswith("TenGigabitEthernet"))
    else:
        raise ConfigError(UNSUPPORTED)
    opts["autonegotiation"] = auto
    if speed:
        opts["speed-mbps"] = speed
    if duplex:
        opts["duplex"] = duplex
    return opts


def bind(device, controls, platform, names):
    """Attach after renaming and bundle binding. Recheck the target projection."""
    if not controls:
        return
    _require(platform, "Specify a target platform for Ethernet controls")
    ports = {p["name"]: p["config"] for p in device["interfaces"]["interface"]}
    for source, fields in controls.items():
        name = names.get(source, source)
        cfg = ports[name]
        if platform == "sonic":
            _require(re.fullmatch(r"Ethernet[0-9]+", name) and not fields.keys() - {AUTO, SPEED})
            cfg["sonic-autonegotiation"] = fields[AUTO]
            if SPEED in fields:
                rate = BY_ID[fields[SPEED]]
                if fields[AUTO]:
                    cfg["sonic-advertised-speeds"] = [rate]
                else:
                    cfg["speed-mbps"] = rate
        else:
            cfg["ethernet"] = _cli_target(platform, name, fields)
            _require(_cli(name, cfg["ethernet"], platform) == fields)
