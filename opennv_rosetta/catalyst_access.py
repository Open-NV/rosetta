"""Catalyst access-port voice VLANs and interface Authentication Manager events."""

import re

from .model import ConfigError

VOICE = "catalyst-voice-vlan"
PROFILES = {"ios", "iosxe"}
RESETS = {
    "reset-failure": ("no authentication event fail", {"failure", "failure-retry"}),
    "reset-no-response": ("no authentication event no-response", {"no-response-vlan"}),
    "reset-server-dead": (
        "no authentication event server dead",
        {"server-dead", "server-dead-voice"},
    ),
    "reset-server-alive": ("no authentication event server alive", {"server-alive-reinitialize"}),
    "reset-violation": ("no authentication violation", {"violation"}),
}
EVENTS = {
    *RESETS,
    "failure",
    "failure-retry",
    "no-response-vlan",
    "server-dead",
    "server-dead-voice",
    "server-alive-reinitialize",
    "violation",
    "reset-violation-mode",
}
VIOLATIONS = ("protect", "replace", "restrict", "shutdown")
_VLAN = r"[1-9][0-9]{0,3}"
_NAME = r"[A-Za-z0-9_.:-]{1,128}"


def _require(ok):
    if not ok:
        raise ConfigError("Invalid Catalyst voice or admission policy")


def _vlan(value):
    _require(type(value) is int and 1 <= value <= 4094)


def _access_port(config):
    _require(config.get("mode", "access") == "access" and not config.get("routed"))
    _require(
        not config.keys()
        & {
            "channel-group",
            "address",
            "native-vlan",
            "trunk-allowed",
            "dtp-mode",
            "managed-switching",
            "address-client",
            "ipv4-unnumbered",
        }
    )


def voice_command(profile, command, config):
    if not command.startswith(("switchport voice vlan", "no switchport voice vlan")):
        return False
    _require(profile in PROFILES and VOICE not in config)
    value = {"profile": profile}
    if command == "no switchport voice vlan":
        value["mode"] = "reset"
    elif m := re.fullmatch(rf"switchport voice vlan ({_VLAN})", command):
        value["vlan-id"] = int(m[1])
    elif m := re.fullmatch(r"switchport voice vlan (dot1p|none|untagged)", command):
        value["mode"] = m[1]
    elif profile == "iosxe" and (
        m := re.fullmatch(rf"switchport voice vlan name ({_NAME})", command)
    ):
        value["vlan-name"] = m[1]
    else:
        raise ConfigError("Unsupported Catalyst voice VLAN command")
    config[VOICE] = value
    return True


def validate_voice(config):
    voice = config[VOICE]
    _require(
        isinstance(voice, dict) and len(voice) == 2 and voice.get("profile") in ("ios", "iosxe")
    )
    _access_port(config)
    if "vlan-id" in voice:
        _vlan(voice["vlan-id"])
    elif "vlan-name" in voice:
        name = voice["vlan-name"]
        _require(
            voice["profile"] == "iosxe" and isinstance(name, str) and re.fullmatch(_NAME, name)
        )
    else:
        _require(voice.get("mode") in ("dot1p", "none", "untagged", "reset"))
    if "dot1x" in config:
        _require(
            isinstance(config["dot1x"], dict) and config["dot1x"].get("profile") == voice["profile"]
        )
    return voice["profile"]


def voice_line(config):
    voice = config[VOICE]
    if voice.get("mode") == "reset":
        return "no switchport voice vlan"
    if "vlan-name" in voice:
        choice = "name " + voice["vlan-name"]
    elif "vlan-id" in voice:
        choice = str(voice["vlan-id"])
    else:
        choice = voice["mode"]
    return "switchport voice vlan " + choice


def event_command(command):
    for key, (line, _) in RESETS.items():
        if line == command:
            return key, True
    if m := re.fullmatch(
        r"no authentication violation (protect|replace|restrict|shutdown)", command
    ):
        return "reset-violation-mode", m[1]
    if m := re.fullmatch(r"authentication violation (protect|replace|restrict|shutdown)", command):
        return "violation", m[1]
    if m := re.fullmatch(r"authentication event fail retry ([0-5])", command):
        return "failure-retry", int(m[1])
    if m := re.fullmatch(
        rf"authentication event fail(?: retry ([0-5]))? action (next-method|authorize vlan ({_VLAN}))",
        command,
    ):
        value = (
            {"action": "next-method"} if not m[3] else {"action": "authorize", "vlan-id": int(m[3])}
        )
        if m[1] is not None:
            value["retry"] = int(m[1])
        return "failure", value
    if m := re.fullmatch(
        rf"authentication event no-response action authorize vlan ({_VLAN})", command
    ):
        return "no-response-vlan", int(m[1])
    if command == "authentication event server alive action reinitialize":
        return "server-alive-reinitialize", True
    if command == "authentication event server dead action authorize voice":
        return "server-dead-voice", True
    if m := re.fullmatch(
        rf"authentication event server dead action (authorize|reinitialize)(?: vlan ({_VLAN}))?",
        command,
    ):
        value = {"action": m[1]}
        if m[2]:
            value["vlan-id"] = int(m[2])
        return "server-dead", value
    raise ConfigError("Unsupported Catalyst authentication event or violation")


def validate_events(config, settings):
    if not settings.keys() & EVENTS:
        return
    _require(settings["profile"] in PROFILES)
    _access_port(config)
    for key, (_, conflicts) in RESETS.items():
        if key in settings:
            _require(settings[key] is True and not settings.keys() & conflicts)
    for key in ("server-dead-voice", "server-alive-reinitialize"):
        if key in settings:
            _require(settings[key] is True)
    if "reset-violation-mode" in settings:
        _require(
            settings["reset-violation-mode"] in VIOLATIONS
            and not settings.keys() & {"violation", "reset-violation"}
        )
    if "violation" in settings:
        _require(settings["violation"] in VIOLATIONS)
    if "no-response-vlan" in settings:
        _vlan(settings["no-response-vlan"])
    if "failure-retry" in settings:
        _require(type(settings["failure-retry"]) is int and 0 <= settings["failure-retry"] <= 5)
    if "failure" in settings:
        fail = settings["failure"]
        _require(isinstance(fail, dict) and set(fail) <= {"action", "retry", "vlan-id"})
        if "retry" in fail:
            _require(
                type(fail["retry"]) is int
                and 0 <= fail["retry"] <= 5
                and "failure-retry" not in settings
            )
        if fail.get("action") == "authorize":
            _vlan(fail.get("vlan-id"))
            _require(settings.get("host-mode", "single-host") == "single-host")
        else:
            _require(fail.get("action") == "next-method" and "vlan-id" not in fail)
    if "server-dead" in settings:
        dead = settings["server-dead"]
        _require(isinstance(dead, dict) and set(dead) <= {"action", "vlan-id"})
        _require(dead.get("action") in ("authorize", "reinitialize"))
        if settings["profile"] == "ios" and dead["action"] == "reinitialize":
            _require("vlan-id" in dead)
        if "vlan-id" in dead:
            _vlan(dead["vlan-id"])
    voice = config.get(VOICE, {})
    if "server-dead-voice" in settings:
        _require("mode" not in voice)
    if "vlan-id" in voice:
        _require(
            voice["vlan-id"]
            not in (settings.get("no-response-vlan"), settings.get("failure", {}).get("vlan-id"))
        )


def event_lines(settings):
    for key, (line, _) in RESETS.items():
        if settings.get(key):
            yield line
    if fail := settings.get("failure"):
        retry = f" retry {fail['retry']}" if "retry" in fail else ""
        action = (
            "next-method"
            if fail["action"] == "next-method"
            else f"authorize vlan {fail['vlan-id']}"
        )
        yield f"authentication event fail{retry} action {action}"
    if "failure-retry" in settings:
        yield f"authentication event fail retry {settings['failure-retry']}"
    if "no-response-vlan" in settings:
        yield f"authentication event no-response action authorize vlan {settings['no-response-vlan']}"
    if dead := settings.get("server-dead"):
        suffix = f" vlan {dead['vlan-id']}" if "vlan-id" in dead else ""
        yield "authentication event server dead action " + dead["action"] + suffix
    if settings.get("server-dead-voice"):
        yield "authentication event server dead action authorize voice"
    if settings.get("server-alive-reinitialize"):
        yield "authentication event server alive action reinitialize"
    if "violation" in settings:
        yield "authentication violation " + settings["violation"]
    if "reset-violation-mode" in settings:
        yield "no authentication violation " + settings["reset-violation-mode"]


def validate_device(device):
    """Reject explicit guest or restricted assignments to a known voice or private VLAN."""
    ports = device.get("interfaces", {}).get("interface", [])
    if not any(
        row["config"].get("dot1x", {}).keys() & {"no-response-vlan", "failure"} for row in ports
    ):
        return
    blocked = set()
    for domain in device.get("private-vlan", {}).get("pvlan-domain", []):
        blocked.add(domain["primary-vlan"])
        blocked.update(v["vlan-id"] for v in domain.get("pvlan-secondary", []))
    labels = set()
    for row in ports:
        voice = row["config"].get(VOICE, {})
        if "vlan-id" in voice:
            blocked.add(voice["vlan-id"])
        if "vlan-name" in voice:
            labels.add(voice["vlan-name"])
    for vlan in device.get("vlans", {}).get("vlan", []):
        if vlan.get("config", {}).get("name") in labels:
            blocked.add(vlan["vlan-id"])
    for row in ports:
        auth = row["config"].get("dot1x", {})
        if (
            auth.get("no-response-vlan") in blocked
            or auth.get("failure", {}).get("vlan-id") in blocked
        ):
            raise ConfigError("Guest and restricted VLANs cannot use a voice or private VLAN")


def issues(config):
    auth = config.get("dot1x", {})
    if VOICE in config:
        yield "catalyst-voice-vlan-phone-and-access-policy-review-required"
    if auth.keys() & EVENTS:
        yield "dot1x-authentication-event-access-and-recovery-review-required"
    if "server-dead" in auth or auth.get("server-dead-voice"):
        yield "dot1x-server-outage-admission-review-required"
    if auth.get("server-dead-voice") and auth.get("host-mode") not in (
        "multi-domain",
        "multi-auth",
    ):
        yield "dot1x-critical-voice-host-mode-review-required"
    if (
        auth.get("failure", {}).get("action") == "next-method"
        and len(auth.get("method-order", [])) < 2
    ):
        yield "dot1x-next-method-selection-review-required"
    if (
        VOICE in config
        and "port-security" in config
        and config["port-security"].get("maximum", 1) < 2
    ):
        yield "catalyst-voice-port-security-capacity-review-required"
    if (
        auth.keys() & RESETS.keys()
        or "reset-violation-mode" in auth
        or config.get(VOICE, {}).get("mode") == "reset"
    ):
        yield "catalyst-access-default-reset-review-required"
    if "webauth" in auth.get("method-order", []) or "webauth" in auth.get("method-priority", []):
        yield "dot1x-webauth-portal-and-policy-review-required"
