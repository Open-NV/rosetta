"""Strict wired 802.1X authenticator and MAB configuration subset."""

from __future__ import annotations

import re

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


def _order(value):
    methods = value.split()
    if (
        not methods
        or any(method not in {"dot1x", "mab"} for method in methods)
        or len(methods) != len(set(methods))
    ):
        _fail("Only distinct dot1x and MAB authentication order entries are supported")
    return methods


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
        if command == "authentication port-control auto":
            key, value = "port-control", "auto"
        elif command == "dot1x pae authenticator":
            key, value = "pae", "authenticator"
        elif command == "mab":
            key, value = "mab", True
        elif match := re.fullmatch(r"authentication order (.+)", command):
            key, value = "method-order", _order(match[1])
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
        elif command == "dot1x mac based authentication":
            key, value = "mab", True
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
        allowed = {"profile", "port-control", "pae", "host-mode", "mab", "method-order"}
        if set(settings) - allowed:
            _fail("Unknown 802.1X interface fields")
        port_control = settings.get("port-control")
        pae = settings.get("pae")
        mab = settings.get("mab", False)
        order = settings.get("method-order")
        if port_control != "auto":
            _fail("Only explicitly controlled authenticator ports are supported")
        if pae is not None and pae != "authenticator":
            _fail("Only authenticator PAE mode is supported")
        if not isinstance(mab, bool):
            _fail("MAB state must be boolean")
        if iface_profile == "eos" and "method-order" in settings:
            _fail("EOS method ordering is outside this supported subset")
        if iface_profile != "nxos" and "host-mode" in settings:
            _fail("Host mode is supported only for NX-OS in this subset")
        if "host-mode" in settings:
            if iface_profile != "nxos" or settings["host-mode"] not in {
                "single-host",
                "multi-host",
                "multi-auth",
                "multi-domain",
            }:
                _fail("Unsupported host mode for source profile")
        if order is not None:
            if not isinstance(order, list) or order != _order(
                " ".join(order) if all(isinstance(x, str) for x in order) else ""
            ):
                _fail("Invalid authentication method order")
            if "mab" in order and not mab:
                _fail("MAB in the authentication order requires explicit MAB enablement")
            if iface_profile == "nxos" and order != ["mab"]:
                _fail("Only the documented NX-OS MAB order is supported")
            if "dot1x" in order and pae != "authenticator":
                _fail("The dot1x authentication method requires authenticator PAE")
            if mab and "mab" not in order:
                _fail("Enabled MAB must appear in the explicit authentication order")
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
        if settings.get("port-control"):
            output.append("authentication port-control auto")
        if settings.get("pae"):
            output.append("dot1x pae authenticator")
        if settings.get("mab"):
            output.append("mab")
        if settings.get("method-order"):
            output.append("authentication order " + " ".join(settings["method-order"]))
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
            output.append("dot1x mac based authentication")
    return "".join(" " + line + "\n" for line in output)
