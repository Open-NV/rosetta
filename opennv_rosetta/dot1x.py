"""Strict wired 802.1X authenticator and MAB configuration subset."""

from __future__ import annotations

import re

from . import catalyst_access
from .model import ConfigError

PROFILES = {"ios", "iosxe", "iosxe_sdwan", "nxos", "eos"}
INTERFACE_PROFILES = {"ios", "iosxe", "nxos", "eos"}
_PORTS = {
    "ios": re.compile(
        r"(?i)(?:Ethernet|FastEthernet|GigabitEthernet|TenGigabitEthernet|"
        r"TwentyFiveGigE|FortyGigabitEthernet|HundredGigE|Fa|Gi|Te|Twe|Fo|Hu)"
        r"[0-9]+(?:/[0-9]+){1,4}"
    ),
    "iosxe": re.compile(
        r"(?i)(?:Ethernet|FastEthernet|GigabitEthernet|TenGigabitEthernet|"
        r"TwentyFiveGigE|FortyGigabitEthernet|HundredGigE|Fa|Gi|Te|Twe|Fo|Hu)"
        r"[0-9]+(?:/[0-9]+){1,4}"
    ),
    "nxos": re.compile(r"(?i)Ethernet[0-9]+/[0-9]+(?:/[0-9]+)?"),
    "eos": re.compile(r"(?i)Ethernet[0-9]+(?:/[0-9]+){0,2}"),
}


def _fail(message="Unsupported or conflicting 802.1X configuration"):
    raise ConfigError(message)


def _profile(profile):
    if not isinstance(profile, str) or profile not in PROFILES:
        _fail("Unsupported 802.1X profile")


def _put(row, key, value):
    if key in row:
        _fail("Duplicate or conflicting 802.1X setting")
    row[key] = value


def global_command(profile, line, system):
    """Consume global dot1x enablement and NX-OS feature activation."""
    _profile(profile)
    if not isinstance(line, str) or not isinstance(system, dict):
        _fail("Invalid 802.1X global command input")
    if line == "dot1x system-auth-control":
        settings = system.setdefault("dot1x", {"profile": profile})
        if not isinstance(settings, dict) or settings.get("profile") != profile:
            _fail("802.1X profile mismatch")
        _put(settings, "system-auth-control", True)
        return True
    if line == "feature dot1x":
        if profile != "nxos":
            _fail("The dot1x feature command is NX-OS specific")
        settings = system.setdefault("dot1x", {"profile": profile})
        if not isinstance(settings, dict) or settings.get("profile") != profile:
            _fail("802.1X profile mismatch")
        _put(settings, "feature-enabled", True)
        return True
    if line.startswith(("dot1x ", "feature dot1x", "no dot1x", "no feature dot1x")):
        _fail("Unsupported 802.1X global command")
    return False


def _settings(profile, config):
    settings = config.setdefault("dot1x", {"profile": profile})
    if not isinstance(settings, dict) or settings.get("profile") != profile:
        _fail("802.1X interface profile mismatch")
    return settings


def _check_methods(methods, field):
    if (
        not isinstance(methods, list)
        or not methods
        or any(
            not isinstance(method, str) or method not in {"dot1x", "mab", "webauth"}
            for method in methods
        )
        or len(methods) != len(set(methods))
        or "webauth" in methods[:-1]
    ):
        _fail(f"{field} requires distinct methods with webauth last")
    return methods


def _timer_value(value, field, *, minimum=1, maximum=65535):
    if type(value) is not int or not minimum <= value <= maximum:
        _fail(f"{field} must be an integer from {minimum} through {maximum}")
    return value


def _reauthenticate(profile, value):
    if value == "server":
        return value
    # The larger Catalyst 9300 range was introduced in IOS XE 17.5.1.
    return _timer_value(
        value, "Reauthentication timer", maximum=1073741823 if profile == "iosxe" else 65535
    )


def consume(profile, name, command, config):
    """Consume an interface-child command, preserving its profile and scope."""
    _profile(profile)
    if profile not in INTERFACE_PROFILES:
        if isinstance(command, str) and command.startswith(("dot1x ", "authentication ", "mab")):
            _fail("Managed SD-WAN support is limited to the qualified global command")
        return False
    if not isinstance(name, str) or not _PORTS[profile].fullmatch(name):
        if isinstance(command, str) and command.startswith(("dot1x ", "authentication ", "mab")):
            _fail("802.1X and MAB require a supported physical Ethernet port")
        return False
    if not isinstance(command, str) or not isinstance(config, dict):
        _fail("Invalid 802.1X interface command input")

    if profile in {"ios", "iosxe"}:
        if catalyst_access.voice_command(profile, command, config):
            return True
        if command.startswith(
            (
                "authentication event ",
                "authentication violation ",
                "no authentication event ",
                "no authentication violation",
            )
        ):
            key, value = catalyst_access.event_command(command)
        elif command == "authentication port-control auto":
            key, value = "port-control", "auto"
        elif command == "dot1x pae authenticator":
            key, value = "pae", "authenticator"
        elif command == "mab":
            key, value = "mab", True
        elif match := re.fullmatch(r"authentication order (.+)", command):
            key, value = "method-order", _check_methods(match[1].split(), "Authentication order")
        elif match := re.fullmatch(
            r"authentication host-mode (single-host|multi-host|multi-auth|multi-domain)", command
        ):
            key, value = "host-mode", match[1]
        elif match := re.fullmatch(r"authentication priority (.+)", command):
            key, value = (
                "method-priority",
                _check_methods(match[1].split(), "Authentication priority"),
            )
        elif command == "authentication periodic":
            key, value = "authentication-periodic", True
        elif match := re.fullmatch(
            r"authentication timer reauthenticate (server|[1-9][0-9]{0,9})", command
        ):
            key, value = (
                "reauthenticate",
                _reauthenticate(profile, match[1] if match[1] == "server" else int(match[1])),
            )
        elif match := re.fullmatch(
            r"dot1x timeout (tx-period|quiet-period) ([1-9][0-9]{0,4})", command
        ):
            key, value = match[1], _timer_value(int(match[2]), match[1])
        elif match := re.fullmatch(r"dot1x max-reauth-req ([1-9][0-9]?)", command):
            key, value = "max-reauth-req", int(match[1])
            if not 1 <= value <= 10:
                _fail("max-reauth-req must be an integer from 1 through 10")
        elif command.startswith(("authentication ", "dot1x ", "mab ")):
            _fail("Unsupported IOS/IOS XE 802.1X interface command")
        else:
            return False
    elif profile == "nxos":
        if command == "dot1x port-control auto":
            key, value = "port-control", "auto"
        elif command == "dot1x pae authenticator":
            key, value = "pae", "authenticator"
        elif match := re.fullmatch(
            r"dot1x host-mode (single-host|multi-host|multi-auth|multi-domain)", command
        ):
            key, value = "host-mode", match[1]
        elif command == "dot1x mac-auth-bypass":
            key, value = "mab", True
        elif command == "dot1x authentication order mab":
            key, value = "method-order", ["mab"]
        elif command.startswith(("dot1x ", "authentication ", "mab ")):
            _fail("Unsupported NX-OS 802.1X interface command")
        else:
            return False
    else:
        if command == "dot1x port-control auto":
            key, value = "port-control", "auto"
        elif command == "dot1x pae authenticator":
            key, value = "pae", "authenticator"
        elif command in {"dot1x mac based authentication", "dot1x mac based authentication always"}:
            settings = _settings(profile, config)
            _put(settings, "mab", True)
            if command.endswith(" always"):
                _put(settings, "mab-always", True)
            return True
        elif match := re.fullmatch(
            r"dot1x host-mode (single-host|multi-host|multi-host authenticated)", command
        ):
            key, value = "host-mode", match[1].replace(" ", "-")
        elif command == "dot1x reauthentication":
            key, value = "authentication-periodic", True
        elif match := re.fullmatch(
            r"dot1x timeout reauth-period (server|[1-9][0-9]{0,4})", command
        ):
            key, value = (
                "reauthenticate",
                _reauthenticate(profile, match[1] if match[1] == "server" else int(match[1])),
            )
        elif match := re.fullmatch(
            r"dot1x timeout (quiet-period|tx-period) ([1-9][0-9]{0,4})", command
        ):
            key, value = match[1], _timer_value(int(match[2]), match[1])
        elif match := re.fullmatch(r"dot1x timeout idle-host ([1-9][0-9]{0,4}) seconds", command):
            key, value = "idle-host", _timer_value(int(match[1]), "Idle host timeout", minimum=10)
        elif command.startswith(("dot1x ", "authentication ", "mab ")):
            _fail("Unsupported EOS 802.1X interface command")
        else:
            return False

    settings = _settings(profile, config)
    _put(settings, key, value)
    return True


def validate(system, interfaces):
    """Validate system and per-interface projections as one device candidate."""
    if not isinstance(system, dict) or not isinstance(interfaces, list):
        _fail("Invalid 802.1X validation input")
    global_settings = system.get("dot1x")
    if global_settings is not None:
        if not isinstance(global_settings, dict) or set(global_settings) - {
            "profile",
            "system-auth-control",
            "feature-enabled",
        }:
            _fail("Invalid 802.1X global fields")
        profile = global_settings.get("profile")
        _profile(profile)
        if global_settings.get("system-auth-control") is not True:
            _fail("802.1X system authentication must be explicitly enabled")
        if "feature-enabled" in global_settings and (
            profile != "nxos" or global_settings["feature-enabled"] is not True
        ):
            _fail("Invalid NX-OS dot1x feature state")
    else:
        profile = None

    seen = set()
    has_interface_config = False
    for entry in interfaces:
        if not isinstance(entry, dict):
            _fail("Invalid interface entry for 802.1X validation")
        name = entry.get("name")
        config = entry.get("config", {})
        if not isinstance(config, dict):
            _fail("Invalid interface config for 802.1X validation")
        if catalyst_access.VOICE in config:
            source = catalyst_access.validate_voice(config)
            if not isinstance(name, str) or not _PORTS[source].fullmatch(name):
                _fail("Voice VLAN requires a physical Catalyst Ethernet port")
        settings = config.get("dot1x")
        if settings is None:
            continue
        has_interface_config = True
        if not isinstance(settings, dict):
            _fail("Invalid 802.1X interface configuration")
        if not isinstance(name, str):
            _fail("802.1X configuration requires a physical Ethernet interface")
        iface_profile = settings.get("profile")
        _profile(iface_profile)
        if iface_profile not in INTERFACE_PROFILES:
            _fail("Managed SD-WAN interface 802.1X is outside this supported subset")
        if not _PORTS[iface_profile].fullmatch(name):
            _fail("802.1X configuration requires a physical Ethernet interface for its profile")
        if profile is None or profile != iface_profile:
            _fail("802.1X system and interface profiles must match")
        folded = (iface_profile, name.casefold())
        if folded in seen:
            _fail("Duplicate 802.1X interface configuration")
        seen.add(folded)
        allowed = {
            "profile",
            "port-control",
            "pae",
            "host-mode",
            "mab",
            "method-order",
            "mab-always",
            "idle-host",
            "method-priority",
            "authentication-periodic",
            "reauthenticate",
            "tx-period",
            "quiet-period",
            "max-reauth-req",
            *catalyst_access.EVENTS,
        }
        if set(settings) - allowed:
            _fail("Unknown 802.1X interface fields")
        catalyst_access.validate_events(config, settings)
        port_control = settings.get("port-control")
        pae = settings.get("pae")
        mab = settings.get("mab", False)
        order = settings.get("method-order")
        if port_control != "auto":
            _fail("Only explicitly controlled authenticator ports are supported")
        if pae is not None and pae != "authenticator":
            _fail("Only authenticator PAE mode is supported")
        if "mab" in settings and mab is not True:
            _fail("Only explicit MAB enablement is supported")
        if iface_profile == "eos" and "method-order" in settings:
            _fail("EOS method ordering is outside this supported subset")
        if "host-mode" in settings:
            modes = (
                ("single-host", "multi-host", "multi-host-authenticated")
                if iface_profile == "eos"
                else ("single-host", "multi-host", "multi-auth", "multi-domain")
            )
            if settings["host-mode"] not in modes:
                _fail("Unsupported host mode for source profile")
        if "mab-always" in settings and (
            iface_profile != "eos"
            or settings["mab-always"] is not True
            or not mab
            or pae != "authenticator"
        ):
            _fail("Concurrent EOS MAC authentication requires MAB and an authenticator")
        if "idle-host" in settings:
            if iface_profile != "eos":
                _fail("Idle host timeout requires EOS")
            _timer_value(settings["idle-host"], "Idle host timeout", minimum=10)
        if iface_profile not in {"ios", "iosxe"} and (
            "method-priority" in settings or "max-reauth-req" in settings
        ):
            _fail("Priority and retry controls require IOS or autonomous IOS XE")
        if iface_profile == "nxos" and settings.keys() & {
            "authentication-periodic",
            "reauthenticate",
            "tx-period",
            "quiet-period",
        }:
            _fail("NX-OS authentication timers are outside this profile")
        if "method-order" in settings:
            _check_methods(order, "Authentication order")
            if "mab" in order and not mab:
                _fail("MAB in the authentication order requires explicit MAB enablement")
            if iface_profile == "nxos" and order != ["mab"]:
                _fail("Only the documented NX-OS MAB order is supported")
            if "dot1x" in order and pae != "authenticator":
                _fail("The dot1x authentication method requires authenticator PAE")
            if mab and "mab" not in order:
                _fail("Enabled MAB must appear in the explicit authentication order")
        priority = settings.get("method-priority")
        if "method-priority" in settings:
            _check_methods(priority, "Authentication priority")
            if order is not None and not set(priority).issubset(order):
                _fail("Authentication priority methods must be present in the configured order")
            if "dot1x" in priority and pae != "authenticator":
                _fail("dot1x priority requires authenticator PAE")
            if "mab" in priority and not mab:
                _fail("MAB priority requires explicit MAB enablement")
        if (
            "authentication-periodic" in settings
            and settings["authentication-periodic"] is not True
        ):
            _fail("Periodic reauthentication must be explicitly enabled")
        if "reauthenticate" in settings:
            _reauthenticate(iface_profile, settings["reauthenticate"])
        for field in ("tx-period", "quiet-period"):
            if field in settings:
                _timer_value(settings[field], field)
        if "max-reauth-req" in settings and (
            type(settings["max-reauth-req"]) is not int or not 1 <= settings["max-reauth-req"] <= 10
        ):
            _fail("max-reauth-req must be an integer from 1 through 10")
        if pae is None and not mab:
            _fail("An interface must enable 802.1X or MAB")
        if pae == "authenticator" and port_control != "auto":
            _fail("Authenticator PAE requires auto port control")
    if has_interface_config and global_settings is None:
        _fail("Interface 802.1X configuration requires global system authentication")
    if profile == "nxos" and has_interface_config and "feature-enabled" not in global_settings:
        # NX-OS documentation requires the dot1x feature before configuring ports.
        _fail("NX-OS interface 802.1X requires feature dot1x")
    return True


def global_lines(profile, system):
    _profile(profile)
    settings = system.get("dot1x")
    if settings is None:
        return ""
    validate(system, [])
    if settings["profile"] != profile:
        _fail("802.1X global rendering requires the source profile")
    output = []
    if settings.get("feature-enabled"):
        output.append("feature dot1x")
    output.append("dot1x system-auth-control")
    return "".join(line + "\n" for line in output)


def lines(profile, name, config):
    _profile(profile)
    if not isinstance(name, str) or not _PORTS[profile].fullmatch(name):
        _fail("802.1X rendering requires a supported physical Ethernet port")
    settings = config.get("dot1x") if isinstance(config, dict) else None
    if settings is None:
        return ""
    system = {"dot1x": {"profile": profile, "system-auth-control": True}}
    if profile == "nxos":
        system["dot1x"]["feature-enabled"] = True
    validate(system, [{"name": name, "config": config}])
    if settings["profile"] != profile:
        _fail("802.1X interface rendering requires the source profile")
    output = []
    if profile in {"ios", "iosxe"}:
        if settings.get("host-mode"):
            output.append("authentication host-mode " + settings["host-mode"])
        if settings.get("port-control"):
            output.append("authentication port-control auto")
        if settings.get("pae"):
            output.append("dot1x pae authenticator")
        if settings.get("mab"):
            output.append("mab")
        if settings.get("method-order"):
            output.append("authentication order " + " ".join(settings["method-order"]))
        if settings.get("method-priority"):
            output.append("authentication priority " + " ".join(settings["method-priority"]))
        output.extend(catalyst_access.event_lines(settings))
        if settings.get("authentication-periodic"):
            output.append("authentication periodic")
        if "reauthenticate" in settings:
            output.append("authentication timer reauthenticate " + str(settings["reauthenticate"]))
        for field in ("tx-period", "quiet-period"):
            if field in settings:
                output.append(f"dot1x timeout {field} {settings[field]}")
        if "max-reauth-req" in settings:
            output.append("dot1x max-reauth-req " + str(settings["max-reauth-req"]))
    elif profile == "nxos":
        if settings.get("host-mode"):
            output.append("dot1x host-mode " + settings["host-mode"])
        if settings.get("pae"):
            output.append("dot1x pae authenticator")
        if settings.get("port-control"):
            output.append("dot1x port-control auto")
        if settings.get("mab"):
            output.append("dot1x mac-auth-bypass")
        if settings.get("method-order"):
            output.append("dot1x authentication order " + " ".join(settings["method-order"]))
    else:
        if settings.get("pae"):
            output.append("dot1x pae authenticator")
        if settings.get("port-control"):
            output.append("dot1x port-control auto")
        if settings.get("mab"):
            output.append(
                "dot1x mac based authentication" + (" always" if settings.get("mab-always") else "")
            )
        if "host-mode" in settings:
            mode = settings["host-mode"]
            output.append(
                "dot1x host-mode "
                + ("multi-host authenticated" if mode == "multi-host-authenticated" else mode)
            )
        if settings.get("authentication-periodic"):
            output.append("dot1x reauthentication")
        if "reauthenticate" in settings:
            output.append("dot1x timeout reauth-period " + str(settings["reauthenticate"]))
        for field in ("tx-period", "quiet-period"):
            if field in settings:
                output.append(f"dot1x timeout {field} {settings[field]}")
        if "idle-host" in settings:
            output.append(f"dot1x timeout idle-host {settings['idle-host']} seconds")
    return "".join(" " + line + "\n" for line in output)
