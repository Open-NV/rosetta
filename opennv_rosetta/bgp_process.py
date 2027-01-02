"""Profile-bound process-wide BGP timers and graceful-restart settings."""

from __future__ import annotations

import re

from .model import ConfigError

IOS_TIMERS = {"ios", "iosxe", "iosxe_sdwan"}
TIMER_PROFILES = IOS_TIMERS | {"nxos", "eos"}


def _setting(profile: str, **values: object) -> dict:
    return {
        "process-tuning": {
            "profile": profile,
            **{key.replace("_", "-"): value for key, value in values.items()},
        }
    }


def parse_cli(profile: str, command: str) -> dict | None:
    """Parse only global BGP timer and GR commands with explicit scope."""
    if profile in TIMER_PROFILES:
        if m := re.fullmatch(r"timers bgp ([0-9]{1,5}) ([0-9]{1,5})(?: ([0-9]{1,5}))?", command):
            values = {"keepalive_interval": int(m[1]), "hold_time": int(m[2])}
            if m[3] is not None:
                if profile not in IOS_TIMERS:
                    return None
                values["minimum_hold_time"] = int(m[3])
            return _setting(profile, **values)
    if profile == "iosxe_sdwan" and command == "no bgp graceful-restart":
        return _setting(profile, graceful_restart=False)
    if profile in IOS_TIMERS and command == "bgp graceful-restart":
        return _setting(profile, graceful_restart=True)
    if profile in {"nxos", "eos"} and command == "graceful-restart":
        return _setting(profile, graceful_restart=True)
    if profile == "eos" and command in {
        "bgp default ipv4-unicast",
        "no bgp default ipv4-unicast",
    }:
        return _setting(profile, default_ipv4_unicast=not command.startswith("no "))
    if profile in {"ios", "iosxe"}:
        m = re.fullmatch(
            r"bgp graceful-restart (restart-time|stalepath-time) ([0-9]{1,4})", command
        )
        if m:
            key = "restart_time" if m[1] == "restart-time" else "stale_path_time"
            return _setting(profile, **{key: int(m[2])})
    if profile == "nxos":
        m = re.fullmatch(r"graceful-restart (restart-time|stalepath-time) ([0-9]{1,4})", command)
        if m:
            key = "restart_time" if m[1] == "restart-time" else "stale_path_time"
            return _setting(profile, **{key: int(m[2])})
    if profile == "eos":
        m = re.fullmatch(r"graceful-restart stalepath-time ([0-9]{1,4})", command)
        if m:
            return _setting(profile, stale_path_time=int(m[1]))
    if profile == "vyos":
        if command == "set protocols bgp parameters ebgp-requires-policy":
            return _setting(profile, ebgp_requires_policy=[None])
        m = re.fullmatch(
            r"set protocols bgp parameters graceful-restart stalepath-time ([0-9]{1,4})",
            command,
        )
        if m:
            return _setting(profile, stale_path_time=int(m[1]))
    return None


def merge(config: dict, incoming: dict) -> None:
    """Merge one parsed setting into BGP config while rejecting conflicts."""
    tuning = incoming["process-tuning"]
    current = config.get("process-tuning", {"profile": tuning["profile"]})
    if current["profile"] != tuning["profile"]:
        raise ConfigError("BGP process tuning requires one native profile")
    for key, value in tuning.items():
        if key == "profile":
            continue
        if key == "default-ipv4-unicast" and key in current:
            raise ConfigError("Duplicate EOS BGP default IPv4 unicast setting")
        if key in current and current[key] != value:
            raise ConfigError("Conflicting BGP process tuning")
    config["process-tuning"] = current | tuning


def _validate(tuning: dict) -> None:
    profile = tuning.get("profile")
    if not isinstance(profile, str) or profile not in TIMER_PROFILES | {"vyos"} or len(tuning) < 2:
        raise ConfigError("Unsupported BGP process-tuning profile")
    allowed = {
        "profile",
        "keepalive-interval",
        "hold-time",
        "minimum-hold-time",
        "graceful-restart",
        "restart-time",
        "stale-path-time",
        "ebgp-requires-policy",
        "default-ipv4-unicast",
    }
    if set(tuning) - allowed:
        raise ConfigError("Unsupported BGP process tuning")
    has_keepalive = "keepalive-interval" in tuning
    has_hold = "hold-time" in tuning
    if has_keepalive != has_hold:
        raise ConfigError("BGP process timers require an explicit pair")
    if has_keepalive:
        maximum = 3600 if profile in {"nxos", "eos"} else 65535
        max_hold = 7200 if profile == "eos" else maximum
        keepalive, hold = tuning["keepalive-interval"], tuning["hold-time"]
        if (
            type(keepalive) is not int
            or type(hold) is not int
            or not (0 <= keepalive <= maximum and 0 <= hold <= max_hold)
        ):
            raise ConfigError("BGP process timer is outside the native range")
        if profile == "eos" and hold != 0 and hold < 3:
            raise ConfigError("EOS BGP hold time must be zero or at least three seconds")
    if "minimum-hold-time" in tuning:
        minimum = tuning["minimum-hold-time"]
        if (
            profile not in IOS_TIMERS
            or not has_hold
            or type(minimum) is not int
            or not 0 <= minimum <= tuning["hold-time"]
        ):
            raise ConfigError("Invalid minimum acceptable BGP hold time")
    if "graceful-restart" in tuning and (
        profile not in TIMER_PROFILES
        or type(tuning["graceful-restart"]) is not bool
        or (profile != "iosxe_sdwan" and not tuning["graceful-restart"])
    ):
        raise ConfigError("Unsupported explicit BGP graceful restart state")
    if "restart-time" in tuning and (
        profile not in {"ios", "iosxe", "nxos"}
        or type(tuning["restart-time"]) is not int
        or not 1 <= tuning["restart-time"] <= 3600
    ):
        raise ConfigError("BGP graceful-restart timer is outside the native range")
    if "stale-path-time" in tuning and (
        profile not in {"ios", "iosxe", "nxos", "eos", "vyos"}
        or type(tuning["stale-path-time"]) is not int
        or not 1 <= tuning["stale-path-time"] <= 3600
    ):
        raise ConfigError("BGP graceful-restart timer is outside the native range")
    if "ebgp-requires-policy" in tuning and (
        profile != "vyos" or tuning["ebgp-requires-policy"] != [None]
    ):
        raise ConfigError("Invalid native VyOS eBGP policy requirement")
    if "default-ipv4-unicast" in tuning and (
        profile != "eos" or type(tuning["default-ipv4-unicast"]) is not bool
    ):
        raise ConfigError("Invalid EOS default IPv4 unicast activation state")
    if profile == "vyos" and set(tuning) - {
        "profile",
        "stale-path-time",
        "ebgp-requires-policy",
    }:
        raise ConfigError("Unsupported VyOS BGP process tuning")


def validate(bgp: dict) -> None:
    if "process-tuning" in bgp.get("config", {}):
        _validate(bgp["config"]["process-tuning"])


def lines(profile: str, tuning: dict) -> list[str]:
    """Render process-wide controls in their native BGP process context."""
    _validate(tuning)
    if tuning["profile"] != profile:
        raise ConfigError("BGP process tuning is bound to another native profile")
    out = []
    if "keepalive-interval" in tuning:
        out.append(f" timers bgp {tuning['keepalive-interval']} {tuning['hold-time']}")
        if "minimum-hold-time" in tuning:
            out[-1] += f" {tuning['minimum-hold-time']}"
    if profile in {"ios", "iosxe"}:
        if tuning.get("graceful-restart"):
            out.append(" bgp graceful-restart")
        if "restart-time" in tuning:
            out.append(f" bgp graceful-restart restart-time {tuning['restart-time']}")
        if "stale-path-time" in tuning:
            out.append(f" bgp graceful-restart stalepath-time {tuning['stale-path-time']}")
    elif profile == "iosxe_sdwan" and "graceful-restart" in tuning:
        out.append(
            " bgp graceful-restart" if tuning["graceful-restart"] else " no bgp graceful-restart"
        )
    elif profile == "nxos":
        if tuning.get("graceful-restart"):
            out.append(" graceful-restart")
        if "restart-time" in tuning:
            out.append(f" graceful-restart restart-time {tuning['restart-time']}")
        if "stale-path-time" in tuning:
            out.append(f" graceful-restart stalepath-time {tuning['stale-path-time']}")
    elif profile == "eos":
        if "default-ipv4-unicast" in tuning:
            command = "bgp default ipv4-unicast"
            if not tuning["default-ipv4-unicast"]:
                command = "no " + command
            out.append(" " + command)
        if tuning.get("graceful-restart"):
            out.append(" graceful-restart")
        if "stale-path-time" in tuning:
            out.append(f" graceful-restart stalepath-time {tuning['stale-path-time']}")
    elif profile == "vyos":
        if "stale-path-time" in tuning:
            out.append(
                "set protocols bgp parameters graceful-restart stalepath-time "
                f"'{tuning['stale-path-time']}'"
            )
        if "ebgp-requires-policy" in tuning:
            out.append("set protocols bgp parameters ebgp-requires-policy")
    return out
