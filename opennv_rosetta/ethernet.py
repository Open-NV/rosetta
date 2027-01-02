"""Explicit Ethernet port controls. Physical capability remains a separate lab check."""

import re
from collections import Counter

from . import cisco_rep, xr_interfaces
from .model import ConfigError

IOS = {"ios", "iosxe"}
SPEEDS = {
    "ios": {10, 100, 1000},
    "iosxe": {10, 100, 1000, 2500, 5000, 10000},
    "iosxr": {10, 100, 1000},
    "vyos": {10, 100, 1000, 2500, 5000, 10000, 25000, 40000, 50000, 100000},
}
EOS_SPEED = {"10": 10, "100": 100, "1000": 1000, "10000": 10000, "40g": 40000, "100g": 100000}
# Exact EOS interface spellings from Arista AVD 6.1. Older full/half
# commands keep their existing projection. A rate alone cannot restore
# lane widths or the original advertised mode.
_EOS_BY_RATE = {
    10: ("10mfull", "10mhalf", "auto 10mfull", "auto 10mhalf"),
    100: ("100mfull", "100mhalf", "auto 100mfull", "auto 100mhalf", "sfp-1000baset auto 100full"),
    1000: ("1g", "auto 1g", "auto 1gfull"),
    2500: ("auto 2.5g", "auto 2.5gfull"),
    5000: ("auto 5g", "auto 5gfull"),
    10000: ("10g", "auto 10g", "auto 10gfull"),
    25000: ("25g", "auto 25g", "auto 25gfull", "forced 25gfull"),
    40000: ("40g", "40g-4", "auto 40g-4"),
    50000: ("50g", "50g-1", "50g-2", "auto 50g-1", "auto 50g-2", "auto 50gfull", "forced 50gfull"),
    100000: ("100g", "100g-1", "100g-2", "100g-4", "auto 100g-1", "auto 100g-2", "auto 100g-4"),
    200000: ("200g", "200g-1", "200g-2", "200g-4", "auto 200g-1", "auto 200g-2", "auto 200g-4"),
    400000: ("400g", "400g-2", "400g-4", "400g-8", "auto 400g-2", "auto 400g-4", "auto 400g-8"),
    800000: ("800g-4", "800g-8", "auto 800g-4", "auto 800g-8"),
    1600000: ("1.6t-8", "auto 1.6t-8"),
}
EOS_SPEED_MODE = {mode: rate for rate, modes in _EOS_BY_RATE.items() for mode in modes}
FEC = {
    "nxos": {
        value: f"fec {value}"
        for value in ("auto", "fc-fec", "off", "rs-cons16", "rs-fec", "rs-ieee")
    },
    "iosxr": {"standard": "fec standard"},
    "eos": {"open": "error-correction encoding open"},
}
PORTS = {
    "vyos": r"eth[0-9]+",
    "nxos": r"Ethernet[0-9]+(?:/[0-9]+){1,2}",
    "eos": r"Ethernet[0-9]+(?:/[0-9]+){0,2}",
    "iosxr": r"(?:GigabitEthernet|TenGigE|HundredGigE|FortyGigE|FourHundredGigE)[0-9]+(?:/[0-9]+){3}",
}
CATALYST = r"(?:Ethernet|FastEthernet|GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|FortyGigabitEthernet|HundredGigE)[0-9]+(?:/[0-9]+){0,3}"
CATALYST_10G = re.compile(r"TenGigabitEthernet[0-9]+/[0-9]+")
XR_MTU = {"xr-frame-mtu": "mtu", "xr-ipv4-mtu": "ipv4 mtu", "xr-ipv6-mtu": "ipv6 mtu"}
SONIC_FIELDS = {
    "sonic-mpls-enabled",
    "sonic-fast-linkup",
    "sonic-link-training",
    "sonic-autonegotiation",
    "sonic-advertised-speeds",
}
GROUP = r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}"


def _require(condition):
    if not condition:
        raise ConfigError("Unsupported or conflicting Ethernet port controls")


def _add(settings, values):
    _require(not (settings.keys() & values.keys()))
    settings.update(values)


def _validate_catalyst_10g(name, settings):
    """The documented fixed 10G fiber cases use explicit pause modes."""
    if CATALYST_10G.fullmatch(name):
        _require(
            not {
                "speed-mbps",
                "speed-auto",
                "advertised-speeds-mbps",
                "duplex",
                "autonegotiation",
                "port-settings",
            }.intersection(settings)
        )
        _require(
            settings.get("receive-pause") != "desired" and settings.get("send-pause") != "desired"
        )


_RECOVERY = re.compile(
    r"(?:(no|default) )?errdisable "
    r"(detect cause bpduguard shutdown vlan|recovery cause bpduguard(?: interval)?|recovery interval)"
    r"(?: ([1-9][0-9]{1,4}))?"
)


def _recovery_command(profile, match):
    """Keep cause enablement, timer overrides and explicit reset commands separate."""
    prefix, action, value = match.groups()
    _require(profile in IOS | {"nxos", "eos"})
    _require(prefix != "default" or profile == "eos")
    if action == "detect cause bpduguard shutdown vlan":
        _require(profile == "iosxe" and value is None)
        return {"bpduguard-shutdown-vlan": prefix is None}
    if action == "recovery cause bpduguard":
        _require(value is None)
        mode = {None: "enabled", "no": "disabled", "default": "default"}[prefix]
        return {"bpduguard-recovery-mode": mode}
    specific = action == "recovery cause bpduguard interval"
    _require(not specific or profile == "eos")
    field = "bpduguard-recovery-interval" if specific else "recovery-interval"
    if prefix is None:
        _require(value is not None)
        return {field: int(value)}
    if value is None:
        _require(profile in {"eos", "nxos"})
        return {field + "-reset": prefix}
    _require(profile in IOS | {"nxos"})
    return {field + "-reset": "no-with-value", field + "-reset-value": int(value)}


def global_command(profile, stmt, system):
    cmd = stmt.command
    if recovery := _RECOVERY.fullmatch(cmd):
        _require(not stmt.parents)
        fields = _recovery_command(profile, recovery)
        _add(system.setdefault("ethernet", {"profile": profile}), fields)
        return True
    if profile in IOS and stmt.parents == ("transceiver type all",):
        if m := re.fullmatch(r"monitoring interval ([1-9][0-9]{1,3})", cmd):
            settings = system.setdefault("ethernet", {"profile": profile})
            _require(settings.get("dom-interval-s") == 0)
            settings["dom-interval-s"] = int(m[1])
            return True
    if profile == "eos" and len(stmt.parents) == 1:
        parent = re.fullmatch(rf"link tracking group ({GROUP})", stmt.parents[0])
        if parent and (m := re.fullmatch(r"links minimum ([1-9][0-9]{0,5})", cmd)):
            settings = system.get("ethernet", {})
            _require(parent[1] in settings.get("tracking-group", []))
            settings.setdefault("tracking-threshold", []).append(
                {"name": parent[1], "minimum-links": int(m[1])}
            )
            return True
    if stmt.parents:
        return False
    if profile in IOS and (m := re.fullmatch(r"rep admin vlan ([1-9][0-9]{0,3})", cmd)):
        _add(system.setdefault("ethernet", {"profile": profile}), {"rep-admin-vlan": int(m[1])})
    elif profile in IOS and cmd == "transceiver type all":
        _add(system.setdefault("ethernet", {"profile": profile}), {"dom-interval-s": 0})
    elif profile == "iosxe" and (m := re.fullmatch(r"udld message time ([1-9][0-9]?)", cmd)):
        _add(
            system.setdefault("ethernet", {"profile": profile}), {"udld-message-time-s": int(m[1])}
        )
    elif profile == "eos" and (m := re.fullmatch(rf"link tracking group ({GROUP})", cmd)):
        settings = system.setdefault("ethernet", {"profile": profile})
        settings.setdefault("tracking-group", []).append(m[1])
    elif profile == "eos" and (
        m := re.fullmatch(
            r"errdisable flap-setting cause link-flap max-flaps ([1-9][0-9]{0,2}) time ([1-9][0-9]{0,3})",
            cmd,
        )
    ):
        _add(
            system.setdefault("ethernet", {"profile": profile}),
            {"link-flap": {"max-flaps": int(m[1]), "window": int(m[2])}},
        )
    elif profile == "eos" and cmd in {
        "errdisable recovery cause link-flap",
        "no errdisable recovery cause link-flap",
    }:
        _add(
            system.setdefault("ethernet", {"profile": profile}),
            {"link-flap-recovery": not cmd.startswith("no ")},
        )
    else:
        return False
    return True


def fast_linkup(key, fields, system):
    _require(
        key == "GLOBAL"
        and fields
        and set(fields) <= {"polling_time", "guard_time", "ber_threshold"}
    )
    options = {}
    for key, value in fields.items():
        _require(isinstance(value, str) and re.fullmatch("0|[1-9][0-9]{0,4}", value))
        options[key.replace("_", "-")] = int(value)
    _add(system, {"ethernet": {"profile": "sonic", "fast-linkup": options}})
    return True


def global_lines(system):
    settings = system.get("ethernet", {})
    result = []
    if "rep-admin-vlan" in settings:
        result.append(f"rep admin vlan {settings['rep-admin-vlan']}")
    if "udld-message-time-s" in settings:
        result.append(f"udld message time {settings['udld-message-time-s']}")
    thresholds = {r["name"]: r["minimum-links"] for r in settings.get("tracking-threshold", [])}
    for group in settings.get("tracking-group", []):
        result.append("link tracking group " + group)
        if group in thresholds:
            result.extend([f" links minimum {thresholds[group]}", "!"])
    if flap := settings.get("link-flap"):
        result.append(
            f"errdisable flap-setting cause link-flap max-flaps {flap['max-flaps']} time {flap['window']}"
        )
    if "link-flap-recovery" in settings:
        prefix = "" if settings["link-flap-recovery"] else "no "
        result.append(prefix + "errdisable recovery cause link-flap")
    if "bpduguard-recovery-mode" in settings:
        mode = settings["bpduguard-recovery-mode"]
        prefix = {"enabled": "", "disabled": "no ", "default": "default "}[mode]
        result.append(prefix + "errdisable recovery cause bpduguard")
    if "recovery-interval" in settings:
        result.append(f"errdisable recovery interval {settings['recovery-interval']}")
    elif settings.get("recovery-interval-reset"):
        mode = settings["recovery-interval-reset"]
        prefix = "default" if mode == "default" else "no"
        value = settings.get("recovery-interval-reset-value")
        suffix = f" {value}" if value is not None else ""
        result.append(f"{prefix} errdisable recovery interval{suffix}")
    if "bpduguard-recovery-interval" in settings:
        result.append(
            f"errdisable recovery cause bpduguard interval {settings['bpduguard-recovery-interval']}"
        )
    elif "bpduguard-recovery-interval-reset" in settings:
        result.append(
            f"{settings['bpduguard-recovery-interval-reset']} errdisable recovery cause bpduguard interval"
        )
    if "bpduguard-shutdown-vlan" in settings:
        prefix = "" if settings["bpduguard-shutdown-vlan"] else "no "
        result.append(prefix + "errdisable detect cause bpduguard shutdown vlan")
    if "dom-interval-s" in settings:
        result.extend(
            ["transceiver type all", f" monitoring interval {settings['dom-interval-s']}", "!"]
        )
    return result


def paired_negotiation(name, settings):
    """Interpret complete speed/duplex pairs only for known command forms."""
    if "autonegotiation" in settings or settings.get("port-settings"):
        return settings.get("autonegotiation")
    profile = settings.get("profile")
    duplex = settings.get("duplex")
    copper = re.fullmatch(r"(?:Fast|Gigabit)Ethernet[0-9]+(?:/[0-9]+){0,3}", name, re.IGNORECASE)
    if profile in IOS and not copper:
        return None
    if settings.get("speed-auto") and (duplex == "auto" or profile == "eos"):
        return True
    if duplex in {"full", "half"} and "speed-mbps" in settings:
        if profile == "vyos" or (profile in IOS | {"eos"} and settings["speed-mbps"] in (10, 100)):
            return False
    return None


def _decode(profile, cmd):
    if cmd in FEC.get(profile, {}).values():
        return {"fec": cmd.split()[-1]}
    if profile in IOS and (
        m := re.fullmatch(r"speed auto ((?:10|100|1000)(?: (?:10|100|1000)){0,2})", cmd)
    ):
        return {"advertised-speeds-mbps": [int(s) for s in m[1].split()]}
    if profile in SPEEDS and (m := re.fullmatch(r"speed (auto|[1-9][0-9]{1,5})", cmd)):
        if m[1] == "auto" and profile != "iosxr":
            return {"speed-auto": True}
        _require(m[1].isdigit() and int(m[1]) in SPEEDS[profile])
        return {"speed-mbps": int(m[1])}
    if profile in IOS | {"vyos"} and (m := re.fullmatch(r"duplex (auto|full|half)", cmd)):
        return {"duplex": m[1]}
    if profile in IOS | {"eos", "nxos"} and (
        m := re.fullmatch(r"flowcontrol (receive|send) (on|off|desired)", cmd)
    ):
        _require(m[1] == "receive" or profile != "nxos")
        _require(m[2] != "desired" or profile in IOS)
        return {m[1] + "-pause": "desired" if m[2] == "desired" else m[2] == "on"}
    if profile in IOS and cmd in {"udld port", "udld port aggressive", "udld port disable"}:
        return {
            "udld": {
                "udld port": "normal",
                "udld port aggressive": "aggressive",
                "udld port disable": "disabled",
            }[cmd]
        }
    if profile in {"iosxe", "iosxe_sdwan"} and cmd.startswith("port-settings "):
        m = re.fullmatch(
            r"port-settings(?: speed (auto-list (?:10|100|1000)(?: (?:10|100|1000)){0,2}|[1-9][0-9]{1,4}))?(?: duplex (auto|full|half))?(?: autoneg (enable|disable))?",
            cmd,
        )
        _require(m and any(m.groups()))
        options = {"port-settings": True}
        if m[1] and m[1].startswith("auto-list "):
            options["advertised-speeds-mbps"] = [int(s) for s in m[1].split()[1:]]
        elif m[1]:
            allowed = {10, 100, 1000} if profile == "iosxe_sdwan" else SPEEDS[profile]
            _require(int(m[1]) in allowed)
            options["speed-mbps"] = int(m[1])
        if m[2]:
            _require(profile == "iosxe_sdwan" or m[2] != "auto")
            options["duplex"] = m[2]
        if m[3]:
            options["autonegotiation"] = m[3] == "enable"
        return options
    if profile == "iosxe_sdwan" and cmd == "no negotiation":
        return {"autonegotiation": False}
    if profile in {"iosxe", "iosxe_sdwan", "iosxr"} and cmd in {
        "negotiation auto",
        "no negotiation auto",
    }:
        return {"autonegotiation": cmd == "negotiation auto"}
    if profile == "eos":
        if cmd == "speed auto":
            return {"speed-auto": True}
        if cmd.startswith("speed ") and (mode := cmd[6:]) in EOS_SPEED_MODE:
            result = {"speed-mbps": EOS_SPEED_MODE[mode], "eos-speed-mode": mode}
            if mode.startswith(("auto ", "sfp-1000baset auto ")):
                result["autonegotiation"] = True
            elif mode.startswith("forced "):
                result["autonegotiation"] = False
            if mode.endswith(("full", "half")):
                result["duplex"] = mode[-4:]
            return result
        if m := re.fullmatch(
            r"speed (?:(forced|auto) )?(10|100|1000|10000|40g|100g)(full|half)", cmd
        ):
            result = {"speed-mbps": EOS_SPEED[m[2]], "duplex": m[3]}
            if m[1]:
                result["autonegotiation"] = m[1] == "auto"
            return result
        if m := re.fullmatch(
            r"link-debounce time (0|[1-9][0-9]{0,4})(?: (0|[1-9][0-9]{0,4}))?", cmd
        ):
            timer = {"up": int(m[1])}
            if m[2] is not None:
                timer["down"] = int(m[2])
            return {"link-debounce": timer}
        if m := re.fullmatch(rf"link tracking group ({GROUP}) (upstream|downstream)", cmd):
            return {"tracking-group": m[1], "tracking-role": m[2]}
    if profile == "nxos":
        if cmd in {"negotiate auto 25000", "no negotiate auto 25000"}:
            return {"autonegotiation": cmd.startswith("negotiate"), "speed-mbps": 25000}
        if cmd == "udld aggressive":
            return {"udld": "aggressive"}
    if profile == "iosxr":
        if cmd == "flow-control ingress":
            return {"receive-pause": True}
        if re.fullmatch(r"carrier-delay(?: (?:up|down) (?:0|[1-9][0-9]{0,9})){1,2}", cmd):
            timers = {}
            for direction, value in re.findall(r"(up|down) ([0-9]+)", cmd):
                _add(timers, {f"carrier-{direction}-ms": int(value)})
            return timers
    if profile == "vyos" and cmd in {"disable-link-detect", "disable-flow-control"}:
        return {cmd: True}
    return {}


# Limits are scoped to the port classes in docs/poe.md.
POE_MAX_MW = {"ios": 30000, "iosxe": 60000, "iosxe_sdwan": 60000, "nxos": 60000}


def _power_command(profile, command):
    if profile in POE_MAX_MW:
        if match := re.fullmatch(
            r"power inline (auto|static|never)(?: max ([1-9][0-9]{3,4}))?", command
        ):
            _require(profile != "iosxe_sdwan" or match[1] != "static")
            options = {"mode": match[1]}
            if match[2]:
                value = int(match[2])
                _require(match[1] != "never" and 4000 <= value <= POE_MAX_MW[profile])
                options["maximum-mw"] = value
            return options
        if match := re.fullmatch(r"power inline police(?: action (log|errdisable))?", command):
            _require(profile != "iosxe_sdwan")
            _require(profile != "nxos" or match[1] is not None)
            return {"policing": match[1] or "default-action"}
    if profile == "eos":
        if command == "poe disabled":
            return {"disabled": True}
        if match := re.fullmatch(r"poe limit class ([0-6])", command):
            return {"class": int(match[1])}
        if match := re.fullmatch(r"poe limit (0|[1-9][0-9]?) watts", command):
            _require(int(match[1]) <= 60)
            return {"watts": int(match[1])}
    return {}


def _power_lines(settings):
    _require(settings)
    if "mode" in settings:
        suffix = f" max {settings['maximum-mw']}" if "maximum-mw" in settings else ""
        yield "power inline " + settings["mode"] + suffix
    if "policing" in settings:
        action = settings["policing"]
        yield "power inline police" + ("" if action == "default-action" else " action " + action)
    if settings.get("disabled"):
        yield "poe disabled"
    if "class" in settings:
        yield f"poe limit class {settings['class']}"
    if "watts" in settings:
        yield f"poe limit {settings['watts']} watts"


def consume(profile, name, command, config):
    if cisco_rep.consume(profile, command, config):
        return True
    if power := _power_command(profile, command):
        target = config.setdefault("ethernet", {"profile": profile})
        _add(target.setdefault("poe", {}), power)
        return True
    if profile == "iosxe_sdwan" and command == "no negotiation":
        _require(re.fullmatch(r"GigabitEthernet[0-9]+(?:/[0-9]+){0,3}", name, re.IGNORECASE))
    values = _decode(profile, command)
    if not values:
        return False
    target = config.setdefault("ethernet", {"profile": profile})
    timers = {"carrier-up-ms", "carrier-down-ms"}
    _require(not (timers & target.keys() and timers & values.keys()))
    if "port-settings" in target or "port-settings" in values:
        standard = {
            "speed-mbps",
            "speed-auto",
            "advertised-speeds-mbps",
            "duplex",
            "autonegotiation",
        }
        if profile == "iosxe_sdwan" and "port-settings" in target and "port-settings" in values:
            # The second request leaves unspecified values unchanged.
            # _add still rejects duplicate or contradictory fields.
            values.pop("port-settings")
        else:
            _require(not (standard & (target if "port-settings" in values else values).keys()))
    _add(target, values)
    return True


def lines(settings):
    profile = settings["profile"]
    output = []
    speed = settings.get("speed-mbps")
    auto = settings.get("autonegotiation")
    duplex = settings.get("duplex")
    if profile == "eos" and "eos-speed-mode" in settings:
        mode = settings["eos-speed-mode"]
        _require(isinstance(mode, str) and mode in EOS_SPEED_MODE and speed == EOS_SPEED_MODE[mode])
        output.append("speed " + mode)
    elif profile == "eos" and speed:
        suffix = next((key for key, rate in EOS_SPEED.items() if rate == speed), None)
        _require(suffix and duplex in {"full", "half"})
        choice = "" if auto is None else "auto " if auto else "forced "
        output.append("speed " + choice + suffix + duplex)
    elif profile == "nxos" and auto is not None:
        output.append(("" if auto else "no ") + "negotiate auto 25000")
    else:
        options = []
        if speed:
            options.append(f"speed {speed}")
        if settings.get("speed-auto"):
            options.append("speed auto")
        if "advertised-speeds-mbps" in settings:
            prefix = "speed auto-list " if settings.get("port-settings") else "speed auto "
            options.append(prefix + " ".join(map(str, settings["advertised-speeds-mbps"])))
        if duplex:
            options.append("duplex " + duplex)
        if settings.get("port-settings"):
            if auto is not None:
                options.append("autoneg " + ("enable" if auto else "disable"))
            output.append("port-settings " + " ".join(options))
        else:
            output.extend(options)
            if auto is not None:
                output.append(("" if auto else "no ") + "negotiation auto")
    if "fec" in settings:
        value = settings["fec"]
        _require(isinstance(value, str) and value in FEC.get(profile, {}))
        output.append(FEC[profile][value])
    for direction in ("receive", "send"):
        key = direction + "-pause"
        if key in settings:
            if profile == "iosxr":
                output.append("flow-control ingress")
            else:
                value = settings[key]
                _require(type(value) is bool or (profile in IOS and value == "desired"))
                mode = "desired" if value == "desired" else "on" if value else "off"
                output.append(f"flowcontrol {direction} " + mode)
    if "udld" in settings:
        output.append(
            "udld aggressive"
            if profile == "nxos"
            else "udld port"
            + {"normal": "", "disabled": " disable", "aggressive": " aggressive"}[settings["udld"]]
        )
    if timer := settings.get("link-debounce"):
        _require("up" in timer)
        suffix = f" {timer['down']}" if "down" in timer else ""
        output.append(f"link-debounce time {timer['up']}{suffix}")
    if "tracking-group" in settings:
        output.append(
            f"link tracking group {settings['tracking-group']} {settings.get('tracking-role', '')}"
        )
    timers = [
        f"{direction} {settings[key]}"
        for direction in ("up", "down")
        if (key := f"carrier-{direction}-ms") in settings
    ]
    if timers:
        output.append("carrier-delay " + " ".join(timers))
    if "poe" in settings:
        output.extend(_power_lines(settings["poe"]))
    for key in ("disable-link-detect", "disable-flow-control"):
        if settings.get(key):
            output.append(key)
    return output


def _validate_globals(settings):
    profile = settings["profile"]
    allowed = {
        "ios": {"dom-interval-s", "rep-admin-vlan"},
        "iosxe": {"dom-interval-s", "udld-message-time-s", "rep-admin-vlan"},
        "sonic": {"fast-linkup"},
        "eos": {
            "tracking-group",
            "tracking-threshold",
            "link-flap",
            "link-flap-recovery",
        },
    }
    recovery = {
        "bpduguard-recovery-mode",
        "recovery-interval",
        "recovery-interval-reset",
        "recovery-interval-reset-value",
    }
    if profile in {"ios", "iosxe", "nxos", "eos"}:
        allowed[profile] = allowed.get(profile, set()) | recovery
    if profile == "iosxe":
        allowed[profile] |= {"bpduguard-shutdown-vlan"}
    if profile == "eos":
        allowed[profile] |= {
            "bpduguard-recovery-interval",
            "bpduguard-recovery-interval-reset",
        }
    _require(len(settings) > 1 and (settings.keys() - {"profile"}) <= allowed.get(profile, set()))
    if "dom-interval-s" in settings:
        low, high = (30, 599) if profile == "ios" else (300, 3600)
        _require(low <= settings["dom-interval-s"] <= high)
    if "fast-linkup" in settings:
        _require(settings["fast-linkup"])
    if "tracking-threshold" in settings:
        declared = settings.get("tracking-group", [])
        keys = [r["name"] for r in settings["tracking-threshold"]]
        selected = set(keys)
        _require(keys and keys == [name for name in declared if name in selected])
    if "tracking-group" in settings:
        _require(
            settings["tracking-group"]
            and all(re.fullmatch(GROUP, name) for name in settings["tracking-group"])
        )
    if "bpduguard-recovery-mode" in settings:
        mode = settings["bpduguard-recovery-mode"]
        _require(mode in {"enabled", "disabled", "default"})
        _require(profile == "eos" or mode != "default")
    if "bpduguard-shutdown-vlan" in settings:
        _require(type(settings["bpduguard-shutdown-vlan"]) is bool and profile == "iosxe")
    if "recovery-interval" in settings:
        high = 65535 if profile == "nxos" else 86400
        _require(
            type(settings["recovery-interval"]) is int
            and 30 <= settings["recovery-interval"] <= high
        )
    if "recovery-interval-reset" in settings:
        mode = settings["recovery-interval-reset"]
        _require(mode in {"no", "default", "no-with-value"})
        _require("recovery-interval" not in settings)
        has_value = "recovery-interval-reset-value" in settings
        _require(has_value == (mode == "no-with-value"))
        if profile in {"ios", "iosxe"}:
            _require(mode == "no-with-value")
        elif profile == "nxos":
            _require(mode in {"no", "no-with-value"})
        else:
            _require(mode in {"no", "default"})
        if has_value:
            value = settings["recovery-interval-reset-value"]
            high = 65535 if profile == "nxos" else 86400
            _require(type(value) is int and 30 <= value <= high)
    else:
        _require("recovery-interval-reset-value" not in settings)
    if "bpduguard-recovery-interval" in settings:
        _require(
            profile == "eos"
            and type(settings["bpduguard-recovery-interval"]) is int
            and 30 <= settings["bpduguard-recovery-interval"] <= 86400
        )
    if "bpduguard-recovery-interval-reset" in settings:
        _require(
            profile == "eos"
            and settings["bpduguard-recovery-interval-reset"] in {"no", "default"}
            and "bpduguard-recovery-interval" not in settings
        )


def validate(system, interfaces):
    profiles = set()
    if "ethernet" in system:
        _validate_globals(system["ethernet"])
        profiles.add(system["ethernet"]["profile"])
    for row in interfaces:
        name, cfg = row["name"], row["config"]
        if "rep" in cfg:
            cisco_rep.validate(name, cfg)
            profiles.add(cfg["rep"]["profile"])
        if cfg.keys() & XR_MTU.keys():
            _require(
                re.fullmatch(
                    rf"(?:{xr_interfaces.ETHERNET}|{xr_interfaces.BUNDLE})(?:{xr_interfaces.SUBINTERFACE})?",
                    name,
                )
                and xr_interfaces.normalize_name(name) == name
            )
            profiles.add("iosxr")
        if SONIC_FIELDS & cfg.keys():
            _require(re.fullmatch(r"Ethernet[0-9]+", name))
            profiles.add("sonic")
        if "sonic-advertised-speeds" in cfg:
            rates = cfg["sonic-advertised-speeds"]
            _require(rates and len(rates) == len(set(rates)))
            _require(rates == ["all"] or all(type(rate) is int for rate in rates))
        if "ethernet" not in cfg:
            continue
        settings = cfg["ethernet"]
        profile = settings["profile"]
        profiles.add(profile)
        _require(
            re.fullmatch(
                PORTS.get(profile, CATALYST), name, re.IGNORECASE if profile != "vyos" else 0
            )
        )
        gigabit = re.fullmatch(r"GigabitEthernet[0-9]+(?:/[0-9]+){0,3}", name, re.IGNORECASE)
        if "advertised-speeds-mbps" in settings:
            offers = settings["advertised-speeds-mbps"]
            _require(profile in IOS | {"iosxe_sdwan"} and gigabit)
            _require(offers and len(set(offers)) == len(offers))
            _require(not ({"speed-mbps", "speed-auto"} & settings.keys()))
            _require(settings.get("autonegotiation") is not False)
            _require(settings.get("duplex") != "half" or 1000 not in offers)
        if profile == "iosxr" and "autonegotiation" in settings:
            _require(gigabit)
        if profile in IOS:
            # Retain receive-only coverage on other modules with configurable speeds.
            if settings.get("receive-pause") == "desired":
                _require(gigabit)
            if "send-pause" in settings:
                _require(gigabit or CATALYST_10G.fullmatch(name))
                _validate_catalyst_10g(name, settings)
        if (
            profile == "iosxe_sdwan"
            and not settings.get("port-settings")
            and "autonegotiation" in settings
        ):
            # Managed Gigabit Ethernet negotiation and documented 10G SFP+ templates.
            _require(
                gigabit
                or re.fullmatch(r"TenGigabitEthernet[0-9]+/[0-9]+/[0-9]+", name, re.IGNORECASE)
            )
        if settings.get("port-settings") and profile == "iosxe_sdwan":
            _require(re.fullmatch(r"GigabitEthernet[0-9]+/[0-9]+/[0-9]+", name, re.IGNORECASE))
            _require(
                not (settings.get("duplex") == "auto" and settings.get("autonegotiation") is False)
            )
        _require(not ({"speed-mbps", "fec", "dot1q", "lanes"} & cfg.keys()))
        if "poe" in settings:
            if profile == "iosxe_sdwan":
                _require(re.fullmatch(r"GigabitEthernet[0-9]+/[0-9]+/[0-9]+", name, re.IGNORECASE))
            elif profile in IOS:
                _require(
                    re.fullmatch(
                        r"(?:Fast|Gigabit|TenGigabit)Ethernet[0-9]+(?:/[0-9]+){1,2}",
                        name,
                        re.IGNORECASE,
                    )
                )
            elif profile == "nxos":
                _require(re.fullmatch(r"Ethernet[0-9]+/[0-9]+", name, re.IGNORECASE))
            else:
                _require(profile == "eos" and re.fullmatch(r"Ethernet[0-9]+", name, re.IGNORECASE))
        _require(not (settings.get("speed-auto") and "speed-mbps" in settings))
        _require(
            settings.get("duplex") != "half"
            or settings.get("speed-mbps", 0) <= (1000 if profile == "eos" else 100)
        )
        rebuilt = {}
        for line in lines(settings):
            _require(consume(profile, name, line, rebuilt))
        _require(rebuilt.get("ethernet") == settings)
    _require(len(profiles) <= 1)


def xr_payload(cfg):
    """Main Ethernet payload for the documented 14-byte header convention."""
    return cfg["xr-frame-mtu"] - 14


def xr_mtu_review(ports):
    """Compare configured main Ethernet limits without predicting ASIC behavior."""
    issues = set()
    for cfg in ports:
        if not cfg.keys() & XR_MTU.keys():
            continue
        issues.add("iosxr-mtu-platform-and-encapsulation-review-required")
        if "." in cfg["name"] or "xr-frame-mtu" not in cfg:
            continue
        ip_limit = xr_payload(cfg)
        for family in ("ipv4", "ipv6"):
            explicit = cfg.get(f"xr-{family}-mtu")
            if explicit is not None and explicit > ip_limit:
                issues.add(f"iosxr-{family}-mtu-exceeds-ethernet-payload")
        if ip_limit < 1280 and any(":" in address for address in cfg.get("address", ())):
            issues.add("iosxr-ethernet-payload-below-ipv6-minimum")
    return issues


def eos_review(system, ports):
    """Keep entered values intact and call out platform and topology assumptions."""
    issues = set()
    settings = system.get("ethernet", {})
    if "recovery-interval" in settings:
        issues.add("eos-global-errdisable-recovery-interval-review-required")
    if settings.get("link-flap-recovery"):
        issues.add("eos-link-flap-auto-recovery-review-required")
    upstream = Counter()
    downstream = set()
    for row in ports:
        cfg = row["config"]
        port = cfg.get("ethernet", {})
        if "tracking-group" in port:
            group = port["tracking-group"]
            if port["tracking-role"] == "upstream":
                upstream[group] += 1
            else:
                downstream.add(group)
        if "mtu" in cfg:
            # cEOS 4.35.8M retains 9216, above the manual's documented IP limit.
            if cfg["mtu"] > 9214:
                issues.add("eos-ip-mtu-above-documented-limit")
            if cfg["mtu"] <= 1280 and (
                any(":" in addr for addr in cfg.get("address", [])) or "neighbor-discovery" in cfg
            ):
                issues.add("eos-ipv6-mtu-activation-review-required")
            if (
                cfg.get("routed") is False
                or {"mode", "access-vlan", "trunk-allowed", "native-vlan"} & cfg.keys()
            ):
                issues.add("eos-ip-mtu-on-switched-port-review-required")
    minimum = {r["name"]: r["minimum-links"] for r in settings.get("tracking-threshold", [])}
    for group in settings.get("tracking-group", []):
        if upstream[group] < minimum.get(group, 1):
            issues.add("eos-tracking-insufficient-upstreams")
        if group not in downstream:
            issues.add("eos-tracking-no-downstream")
    return issues


def recovery_review(system):
    """Flag errdisable recovery choices for explicit operational review."""
    settings = system.get("ethernet", {})
    profile = settings.get("profile")
    issues = set()
    if settings.get("bpduguard-recovery-mode") == "enabled":
        issues.add(f"{profile}-bpduguard-auto-recovery-review-required")
    if "bpduguard-shutdown-vlan" in settings:
        issues.add("iosxe-bpduguard-vlan-shutdown-review-required")
    if (
        "recovery-interval" in settings or "recovery-interval-reset" in settings
    ) and profile != "eos":
        issues.add(f"{profile}-global-errdisable-recovery-interval-review-required")
    if profile == "eos" and "recovery-interval-reset" in settings:
        issues.add("eos-global-errdisable-recovery-interval-review-required")
    if "bpduguard-recovery-interval" in settings or "bpduguard-recovery-interval-reset" in settings:
        issues.add("eos-bpduguard-recovery-interval-review-required")
    return issues


def require_profile(platform, system, interfaces):
    _require(system.get("ethernet", {}).get("profile", platform) == platform)
    for row in interfaces:
        cfg = row["config"]
        for key in ("ethernet", "urpf", "storm-control", "port-security", "rep"):
            _require(cfg.get(key, {}).get("profile", platform) == platform)
        if cfg.keys() & XR_MTU.keys() and platform != "iosxr":
            raise ConfigError("Review IOS XR frame and IP MTUs before changing platforms")
        if "mtu" in cfg and platform == "iosxr":
            raise ConfigError("Choose an explicit IOS XR frame or IP MTU before translating")
        if SONIC_FIELDS & cfg.keys():
            _require(platform == "sonic")
