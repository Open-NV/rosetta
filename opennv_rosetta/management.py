"""Management-plane configuration fragments. No service operations."""

import re
import shlex

from . import lldp, nexus_mgmt_vrf, sonic_resolver, vyos_lldp
from .model import ConfigError, ip, text_value
from .policy import decimal, store
from .switching import expand

IOS = {"ios", "iosxe", "iosxe_sdwan"}
CDP = IOS | {"nxos", "iosxr"}
CDP_GLOBAL = {"nxos": "cdp enable", "iosxr": "cdp"}
CDP_TIMERS = {"ios", "iosxe", "nxos", "iosxr"}
_NX_SOURCE = re.compile(
    r"mgmt0|[Ll]oopback(?:0|[1-9][0-9]{0,3})|"
    r"[Ee]thernet[1-9][0-9]{0,2}/[1-9][0-9]{0,2}(?:/[1-9][0-9]{0,2})?|"
    r"port-channel[1-9][0-9]{0,3}|[Vv]lan[1-9][0-9]{0,3}"
)
CAMPUS = {"ios", "iosxe", "nxos"}
NAMES = {"iosxr": "domain name", "eos": "ip domain-name", "nxos": "ip domain-name"}
SEARCH = {
    "ios": "ip domain list",
    "iosxe": "ip domain list",
    "iosxr": "domain list",
    "nxos": "ip domain-list",
    "eos": "ip domain-list",
    "vyos": "set system domain-search",
}
SSH = {
    "ios": "ip ssh version 2",
    "iosxe": "ip ssh version 2",
    "iosxe_sdwan": "ip ssh version 2",
    "iosxr": "ssh server v2",
}
ROUTING_PLATFORMS = {"ios", "iosxe", "eos"}
ROUTING_FLAGS = {"ip routing": "ipv4-routing", "ipv6 unicast-routing": "ipv6-unicast-routing"}
TOGGLES = {
    "netconf-yang": "netconf",
    "restconf": "restconf",
    "ip http secure-server": "https-server",
}
SEVERITIES = (
    "emergencies",
    "alerts",
    "critical",
    "errors",
    "warnings",
    "notifications",
    "informational",
    "debugging",
)
NXOS_FACILITIES = {
    "auth",
    "authpriv",
    "cron",
    "daemon",
    "ftp",
    "kernel",
    *(f"local{index}" for index in range(8)),
    "lpr",
    "mail",
    "news",
    "syslog",
    "user",
    "uucp",
}


def append_unique(cfg, field, value):
    rows = cfg.setdefault(field, [])
    if value in rows:
        raise ConfigError("Duplicate management setting")
    rows.append(value)


def cdp_interface_command(platform, name):
    if platform == "iosxr":
        from .xr_interfaces import ETHERNET

        if not re.fullmatch(ETHERNET, name):
            raise ConfigError("IOS XR CDP requires a physical Ethernet port in this profile")
        return "cdp"
    if platform in CDP:
        return "cdp enable"
    raise ConfigError("No interface CDP mapping on this profile")


def _ssh_source(name):
    if not _NX_SOURCE.fullmatch(name):
        raise ConfigError("Unsupported NX-OS SSH source interface")
    if name.lower().startswith("vlan") and int(name[4:]) > 4094:
        raise ConfigError("Invalid NX-OS SSH source VLAN")
    if name.lower().startswith("loopback") and int(name[8:]) > 1023:
        raise ConfigError("Invalid NX-OS SSH source loopback")


EOS_BANNERS = {"eos-login-text", "eos-motd-text"}


def eos_banner_leaf(kind, value):
    """Keep ordinary single-line banners portable. Scope editor text to EOS."""
    if not isinstance(value, str) or not value.strip() or len(value) > 2048:
        raise ConfigError("Expected a nonempty EOS banner of at most 2048 characters")
    for line in value.split("\n"):
        if line.strip().upper() == "EOF" or (line and not line.isprintable()):
            raise ConfigError("Invalid EOS banner line or editor terminator")
    try:
        text_value(value)
    except ConfigError:
        return f"eos-{kind}-text"
    return f"{kind}-banner"


def validate(cfg):
    for key in ("lldp-system-name", "lldp-system-description"):
        if key in cfg:
            sonic_lldp_text(cfg[key])
    if "eos-log-buffer" in cfg:
        buf = cfg["eos-log-buffer"]
        if "log-buffer" in cfg or ("severity" in buf and buf["severity"] not in SEVERITIES):
            raise ConfigError("Incompatible EOS logging buffer settings")

    if "nxos-ssh-source-interface" in cfg:
        _ssh_source(cfg["nxos-ssh-source-interface"])
    for row in cfg.get("nxos-ssh-vrf-source", []):
        _ssh_source(row["source-interface"])
        if (
            not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}", row["vrf"])
            or row["vrf"].lower() == "all"
        ):
            raise ConfigError("Invalid NX-OS SSH source VRF")
    if "cdp-timer" in cfg and "cdp-holdtime" in cfg and cfg["cdp-timer"] >= cfg["cdp-holdtime"]:
        raise ConfigError("CDP holdtime must exceed the advertisement interval")
    if "eos-spanning-tree" in cfg:
        stp = cfg["eos-spanning-tree"]
        if {"spanning-tree-mode", "vlan-priority"} & cfg.keys():
            raise ConfigError("Conflicting spanning tree profiles")
        if stp.get("mst-priority") and stp.get("mode", "mstp") != "mstp":
            raise ConfigError("MST priorities need the MSTP mode")
    if cfg.get("spanning-tree-mode") == "mst" and cfg.get("vlan-priority"):
        raise ConfigError("MST instances and per-VLAN priorities must be reviewed separately")
    if "ios-netconf" in cfg and (
        cfg.keys() & {"netconf", "nxos-feature", "restconf", "https-server"}
    ):
        raise ConfigError("Cannot combine classic NETCONF with NX-OS or IOS XE management settings")
    if "ntp-source-interface" in cfg and "ntp-source-interfaces" in cfg:
        raise ConfigError("Ambiguous NTP source formats")
    for row in cfg.get("scoped-resolver", []):
        if ip(row["address"]) != row["address"]:
            raise ConfigError("Noncanonical scoped resolver")
    search = list(cfg.get("domain-search", []))
    for row in cfg.get("ios-vrf-search", []):
        if (
            not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}", row["vrf"])
            or row["vrf"].lower() == "all"
        ):
            raise ConfigError("Invalid IOS DNS search VRF")
        search.extend(row["suffix"])
    for domain in ([cfg["domain-name"]] if "domain-name" in cfg else []) + search:
        if len(domain) > 253 or any(
            not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
            for label in domain.split(".")
        ):
            raise ConfigError("Invalid domain name")
    for host in cfg.get("name-server", []):
        if ip(host) != host:
            raise ConfigError("Noncanonical DNS resolver")
    for key in (
        "snmp-contact",
        "snmp-location",
        "login-banner",
        "motd-banner",
        "pre-login-banner",
        "post-login-banner",
    ):
        if key in cfg:
            text_value(cfg[key])
    for kind in ("login", "motd"):
        key = f"eos-{kind}-text"
        if key in cfg and (kind + "-banner" in cfg or eos_banner_leaf(kind, cfg[key]) != key):
            raise ConfigError("Ambiguous EOS banner representation")
    for row in cfg.get("log-server", []):
        if ip(row["address"]) != row["address"]:
            raise ConfigError("Noncanonical log target")
        if "vrf" in row and (
            not isinstance(row["vrf"], str)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}", row["vrf"])
            or row["vrf"].lower() == "all"
        ):
            raise ConfigError("Invalid syslog VRF")
        if "severity" in row and (
            type(row["severity"]) is not int or not 0 <= row["severity"] <= 7
        ):
            raise ConfigError("Invalid syslog severity")
        if ("transport" in row) != ("port" in row):
            raise ConfigError("Syslog port and transport must be supplied together")
        if "severity" in row and row.keys() - {"address", "severity", "facility", "vrf"}:
            raise ConfigError("Unexpected syslog fields with severity")
        if "facility" in row and (
            "severity" not in row
            or not isinstance(row["facility"], str)
            or row["facility"] not in NXOS_FACILITIES
        ):
            raise ConfigError("Invalid NX-OS syslog facility")
    nexus_mgmt_vrf.validate(cfg)
    _validate_vyos_recovery(cfg)


def _validate_vyos_recovery(cfg):
    action = cfg.get("vyos-commit-confirm-action")
    if "vyos-commit-confirm-action" in cfg and action not in ("reload", "reboot"):
        raise ConfigError("Invalid VyOS commit-confirm action")
    revisions = cfg.get("vyos-commit-revisions")
    if revisions is not None and (type(revisions) is not int or not 1 <= revisions <= 65535):
        raise ConfigError("Invalid VyOS commit revision count")
    watchdog = cfg.get("vyos-watchdog")
    if watchdog is None:
        return
    if (
        not isinstance(watchdog, dict)
        or not watchdog
        or watchdog.keys()
        - {
            "module",
            "timeout",
            "shutdown-timeout",
            "reboot-timeout",
        }
    ):
        raise ConfigError("Invalid VyOS watchdog settings")
    if "module" in watchdog and (
        not isinstance(watchdog["module"], str)
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", watchdog["module"])
    ):
        raise ConfigError("Invalid VyOS watchdog module")
    for field, low in (("timeout", 1), ("shutdown-timeout", 60), ("reboot-timeout", 60)):
        if field in watchdog and (
            type(watchdog[field]) is not int or not low <= watchdog[field] <= 65535
        ):
            raise ConfigError("Invalid VyOS watchdog timeout")


def log_target(cfg, host, **attrs):
    address = ip(host)
    if any(row["address"] == address for row in cfg.get("log-server", [])):
        raise ConfigError("Duplicate logging server")
    append_unique(cfg, "log-server", {"address": address, **attrs})


def cli(platform, cfg, line):
    global_cdp = CDP_GLOBAL.get(platform, "cdp run")
    if _read_stp_default(platform, cfg, line):
        return True
    if platform == "nxos" and nexus_mgmt_vrf.consume(cfg, line):
        pass
    elif platform in CDP and line in (global_cdp, "no " + global_cdp):
        store(cfg, "cdp-enabled", not line.startswith("no "))
    elif platform in CDP_TIMERS and (
        m := re.fullmatch(r"cdp (timer|holdtime) (0|[1-9][0-9]*)", line)
    ):
        store(cfg, "cdp-" + m[1], decimal(m[2], 255))
    elif platform in {"ios", "iosxe"} and line in ("cdp advertise-v2", "no cdp advertise-v2"):
        store(cfg, "cdp-version", 1 if line.startswith("no ") else 2)
    elif platform == "nxos" and (m := re.fullmatch(r"cdp advertise v([12])", line)):
        store(cfg, "cdp-version", int(m[1]))
    elif platform == "eos" and (
        m := re.fullmatch(r"spanning-tree mode (mstp|rstp|rapid-pvst|none)", line)
    ):
        store(cfg.setdefault("eos-spanning-tree", {}), "mode", m[1])
    elif platform == "eos" and (
        m := re.fullmatch(
            r"spanning-tree mst (0|[1-9][0-9]{0,3}) priority (0|[1-9][0-9]{0,4})", line
        )
    ):
        rows = cfg.setdefault("eos-spanning-tree", {}).setdefault("mst-priority", [])
        instance = decimal(m[1], 4094)
        if any(r["instance"] == instance for r in rows):
            raise ConfigError("Repeated MST priority")
        rows.append({"instance": instance, "priority": decimal(m[2], 61440)})
    elif platform in CAMPUS and (m := re.fullmatch(r"spanning-tree mode (rapid-pvst|mst)", line)):
        store(cfg, "spanning-tree-mode", m[1])
    elif platform in CAMPUS and (
        m := re.fullmatch(r"spanning-tree vlan ([0-9,-]+) priority (0|[1-9][0-9]{0,4})", line)
    ):
        priorities = cfg.setdefault("vlan-priority", [])
        ids = expand(m[1])
        if not ids.isdisjoint(row["vlan-id"] for row in priorities):
            raise ConfigError("Repeated spanning-tree VLAN priority")
        priorities.extend({"vlan-id": vlan, "priority": int(m[2])} for vlan in sorted(ids))
    elif platform == "eos" and (
        m := re.fullmatch(r"ip name-server vrf (\S+) (\S+) priority ([0-9]+)", line)
    ):
        append_unique(
            cfg,
            "scoped-resolver",
            {"vrf": m[1], "address": ip(m[2]), "priority": decimal(m[3], 255)},
        )
    elif platform == "eos" and (m := re.fullmatch(r"logging host (\S+)", line)):
        log_target(cfg, m[1])
    elif platform == "eos" and (m := re.fullmatch(r"logging buffered (\S+)(?: (\S+))?", line)):
        # The manual also gives a severity-first spelling. cEOS 4.35.8M
        # accepts the size first and stores both values on a single line.
        buf = cfg.setdefault("eos-log-buffer", {})
        for token in m.groups():
            if token is None:
                continue
            if token in SEVERITIES:
                store(buf, "severity", token)
            else:
                store(buf, "messages", decimal(token, 214748364))
    elif platform == "eos" and (m := re.fullmatch(r"logging level all (\S+)", line)):
        if m[1] not in SEVERITIES:
            return False
        store(cfg, "log-all-level", m[1])
    elif platform in {"ios", "iosxe"} and (
        m := re.fullmatch(r"ip domain[- ]list vrf (\S+) (\S+)", line)
    ):
        rows = cfg.setdefault("ios-vrf-search", [])
        row = next((item for item in rows if item["vrf"] == m[1]), None)
        if row is None:
            row = {"vrf": m[1]}
            rows.append(row)
        append_unique(row, "suffix", m[2])
    elif m := re.fullmatch(r"(ip domain[- ]list|domain list) (\S+)", line):
        if m[1] != SEARCH.get(platform) and not (
            platform in {"ios", "iosxe"} and m[1] == "ip domain-list"
        ):
            return False
        append_unique(cfg, "domain-search", m[2])
    elif m := re.fullmatch(r"(ip domain[- ]name|domain name) (\S+)", line):
        if m[1] != NAMES.get(platform, "ip domain name") and not (
            platform in IOS and m[1] == "ip domain-name"
        ):
            return False
        store(cfg, "domain-name", m[2])
    elif m := re.fullmatch(r"(ip|domain) name-server (.+)", line):
        if (platform == "iosxr") != (m[1] == "domain"):
            return False
        for server in m[2].split():
            append_unique(cfg, "name-server", ip(server))
    elif m := re.fullmatch(r"snmp-server (contact|location) (.+)", line):
        store(cfg, "snmp-" + m[1], text_value(m[2]))
    elif platform == "nxos" and (
        m := re.fullmatch(r"ip ssh source-interface (\S+)(?: vrf (\S+))?", line)
    ):
        if m[2]:
            append_unique(cfg, "nxos-ssh-vrf-source", {"vrf": m[2], "source-interface": m[1]})
        else:
            store(cfg, "nxos-ssh-source-interface", m[1])
    elif line == SSH.get(platform):
        store(cfg, "ssh-version", 2)
    elif platform == "iosxe" and (m := re.fullmatch(r"ip ssh time-out ([1-9][0-9]{0,2})", line)):
        store(cfg, "iosxe-ssh-timeout-seconds", decimal(m[1], 120))
    elif platform == "iosxe_sdwan" and (
        m := re.fullmatch(r"memory free low-watermark processor ([0-9]+)", line)
    ):
        store(cfg, "sdwan-low-watermark", decimal(m[1], 4294967295))
    elif platform in ROUTING_PLATFORMS and line.removeprefix("no ") in ROUTING_FLAGS:
        store(cfg, ROUTING_FLAGS[line.removeprefix("no ")], not line.startswith("no "))
    elif platform == "ios" and (m := re.fullmatch(r"netconf ssh(?: acl ([0-9]+))?", line)):
        service = {"access-list": decimal(m[1], 99)} if m[1] else {}
        store(cfg, "ios-netconf", service)
    elif platform == "ios" and (
        m := re.fullmatch(r"netconf (lock-time|max-sessions|max-message) ([0-9]+)", line)
    ):
        if "ios-netconf" not in cfg:
            raise ConfigError("Expected the legacy NETCONF SSH service before limits")
        store(cfg["ios-netconf"], m[1], decimal(m[2], 2147483))
    elif line in TOGGLES and platform == "iosxe":
        store(cfg, TOGGLES[line], True)
    elif lldp.global_command(platform, cfg, line):
        return True
    elif m := re.fullmatch(r"clock timezone (\S+)(?: (-?[0-9]+)(?: ([0-9]+))?)?", line):
        if (m[2] is None) != (platform == "eos"):
            return False
        zone = {"name": m[1]}
        if m[2] is not None:
            if len(m[2]) > 3 or m[2] == "-0":
                return False
            zone["hours"] = int(m[2])
        if m[3] is not None:
            zone["minutes"] = decimal(m[3], 59)
        store(cfg, "time-zone", zone)
    elif platform in IOS and (
        m := re.fullmatch(r"logging host (\S+)(?: transport (tcp|udp) port ([0-9]+))?", line)
    ):
        extra = {"transport": m[2], "port": decimal(m[3], 65535)} if m[2] else {}
        log_target(cfg, m[1], **extra)
    elif platform in IOS | {"eos"} and (m := re.fullmatch(r"logging trap (\S+)", line)):
        value = m[1]
        if re.fullmatch("[0-7]", value):
            value = SEVERITIES[int(value)]
        if value not in SEVERITIES:
            return False
        store(cfg, "log-trap-level", value)
    elif platform in IOS and (m := re.fullmatch(r"logging source-interface (\S+)", line)):
        store(cfg, "log-source-interface", m[1])
    elif platform in IOS and (m := re.fullmatch(r"logging buffered ([0-9]+) (\S+)", line)):
        if m[2] not in SEVERITIES:
            return False
        store(cfg, "log-buffer", {"size": decimal(m[1], 4294967295), "severity": m[2]})
    elif platform == "iosxr" and (m := re.fullmatch(r"logging (?:host )?(\S+) vrf (\S+)", line)):
        log_target(cfg, m[1], vrf=m[2])
    elif platform == "nxos" and line.startswith("logging server "):
        if len(cfg.get("log-server", [])) >= 8:
            raise ConfigError("NX-OS supports up to eight logging servers")
        words = line.split()
        if len(words) == 3:
            log_target(cfg, words[2])
            return True
        if len(words) < 4 or not re.fullmatch(r"[0-7]", words[3]):
            return False
        attrs = {"severity": int(words[3])}
        index = 4
        while index < len(words):
            if words[index] == "use-vrf" and index + 1 < len(words) and "vrf" not in attrs:
                attrs["vrf"] = words[index + 1]
                index += 2
            elif (
                words[index] == "facility"
                and index + 1 < len(words)
                and "facility" not in attrs
                and words[index + 1] in NXOS_FACILITIES
            ):
                attrs["facility"] = words[index + 1]
                index += 2
            else:
                return False
        log_target(cfg, words[2], **attrs)
    elif platform == "nxos" and line == "logging origin-id hostname":
        store(cfg, "log-origin-hostname", True)
    elif platform == "iosxe_sdwan" and (m := re.fullmatch(r"banner (motd|login) (.+)", line)):
        store(cfg, m[1] + "-banner", text_value(m[2]))
    elif platform in {"ios", "iosxe", "iosxr", "nxos"} and (
        m := re.fullmatch(r"banner (motd|login) (\^C|[#@%])(.+)\2", line)
    ):
        if m[2] in m[3]:
            return False
        store(cfg, m[1] + "-banner", text_value(m[3]))
    else:
        return False
    return True


_PORTFAST_ROLES = {
    "portfast": "portfast",
    **{v: f"portfast {v}" for v in ("edge", "network", "normal")},
}
_PORT_ROLES = {
    "ios": _PORTFAST_ROLES,
    "iosxe": _PORTFAST_ROLES,
    "nxos": {v: f"port type {v}" for v in ("edge", "network")},
}
_GUARD_SCOPES = {
    "ios": ("portfast", "portfast edge"),
    "iosxe": ("portfast", "portfast edge"),
    "nxos": ("port type edge",),
    "eos": ("edge-port",),
}
_PROTECTIONS = {"bpduguard": "bpdu-guard", "bpdufilter": "bpdu-filter"}


def _read_stp_default(platform, cfg, line):
    """A port role and the BPDU policy for a role are independent global settings."""
    if platform not in _GUARD_SCOPES or not line.endswith(" default"):
        return False
    match = re.fullmatch(r"(no )?spanning-tree (.+) default", line)
    if not match:
        return False
    enabled = match[1] is None
    body = match[2]
    prefix, _, kind = body.rpartition(" ")
    option = {}
    if kind in _PROTECTIONS and prefix in _GUARD_SCOPES[platform]:
        field = _PROTECTIONS[kind]
        value = enabled
        if platform in {"ios", "iosxe"}:
            option[field + "-portfast-edge"] = prefix == "portfast edge"
    elif body in _PORT_ROLES.get(platform, {}).values():
        mode = next(k for k, v in _PORT_ROLES[platform].items() if v == body)
        field = "port-role"
        value = {"mode": mode, "enabled": enabled}
    else:
        return False
    stp = cfg.setdefault("stp-edge-defaults", {"profile": platform})
    if stp["profile"] != platform or field in stp:
        raise ConfigError("Repeated or conflicting global STP default")
    stp[field] = value
    stp.update(option)
    return True


def _stp_default_lines(platform, stp):
    if platform != stp["profile"] or platform not in _GUARD_SCOPES:
        raise ConfigError("Global STP defaults require their source switching profile")
    if role := stp.get("port-role"):
        kind = _PORT_ROLES[platform][role["mode"]]
        yield ("" if role["enabled"] else "no ") + f"spanning-tree {kind} default"
    for kind, field in _PROTECTIONS.items():
        if field in stp:
            prefix = _GUARD_SCOPES[platform][int(stp.get(field + "-portfast-edge", False))]
            yield ("" if stp[field] else "no ") + f"spanning-tree {prefix} {kind} default"


def vyos(cfg, fields):
    if fields[:3] == ("set", "service", "lldp") and vyos_lldp.consume(cfg, fields):
        return True
    match fields:
        case ("set", "system", "domain-search", value):
            append_unique(cfg, "domain-search", value)
        case ("set", "system", "domain-name", value):
            store(cfg, "domain-name", value)
        case ("set", "system", "name-server", value):
            append_unique(cfg, "name-server", ip(value))
        case ("set", "system", "time-zone", value):
            store(cfg, "time-zone", {"name": value})
        case ("set", "system", "config-management", "commit-revisions", value):
            store(cfg, "vyos-commit-revisions", decimal(value, 65535))
            if cfg["vyos-commit-revisions"] < 1:
                raise ConfigError("Invalid VyOS commit revision count")
        case ("set", "system", "config-management", "commit-confirm", "action", value):
            if value not in {"reload", "reboot"}:
                return False
            store(cfg, "vyos-commit-confirm-action", value)
        case ("set", "system", "watchdog", "module", value):
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", value):
                return False
            store(cfg.setdefault("vyos-watchdog", {}), "module", value)
        case ("set", "system", "watchdog", field, value) if field in {
            "timeout",
            "shutdown-timeout",
            "reboot-timeout",
        }:
            low = 1 if field == "timeout" else 60
            number = decimal(value, 65535)
            if number < low:
                raise ConfigError("Invalid VyOS watchdog timeout")
            store(cfg.setdefault("vyos-watchdog", {}), field, number)
        case ("set", "service", "snmp", ("contact" | "location") as key, value):
            store(cfg, "snmp-" + key, text_value(value))
        case ("set", "service", "ssh", "port", value):
            store(cfg, "ssh-port", decimal(value, 65535))
        case ("set", "service", "lldp"):
            store(cfg, "vyos-lldp-service", True)
        case ("set", "service", "lldp", "legacy-protocols"):
            store(cfg, "vyos-lldp-legacy-parent", True)
        case ("set", "service", "lldp", "legacy-protocols", "cdp"):
            store(cfg, "vyos-lldp-cdp", True)
        case ("set", "service", "lldp", "interface", value, "mode", mode):
            append_unique(cfg, "vyos-lldp-mode", {"name": value, "mode": mode})
        case ("set", "service", "lldp", "interface", value):
            append_unique(cfg, "lldp-interface", value)
        case ("set", "system", "login", "banner", "pre-login", value):
            store(cfg, "pre-login-banner", text_value(value))
        case ("set", "system", "login", "banner", "post-login", value):
            store(cfg, "post-login-banner", text_value(value))
        case ("set", "system", "syslog", "remote", host, "facility", "all", "level", level):
            if level not in {"emerg", "alert", "crit", "err", "warning", "notice", "info", "debug"}:
                return False
            log_target(cfg, host, **{"all-facilities-level": level})
        case _:
            return False
    return True


def lines(platform, cfg):
    out = []
    vy = platform == "vyos"
    if "stp-edge-defaults" in cfg:
        out.extend(_stp_default_lines(platform, cfg["stp-edge-defaults"]))
    if cfg.keys() & nexus_mgmt_vrf.NXOS_KEYS and platform != "nxos":
        raise ConfigError("NX-OS scoped DNS name servers require NX-OS")
    _validate_vyos_recovery(cfg)
    recovery_fields = {"vyos-commit-confirm-action", "vyos-commit-revisions", "vyos-watchdog"}
    if not vy and cfg.keys() & recovery_fields:
        raise ConfigError("VyOS recovery settings require the VyOS profile")
    if "cdp-enabled" in cfg:
        if platform not in CDP:
            raise ConfigError("No CDP mapping on this profile")
        command = CDP_GLOBAL.get(platform, "cdp run")
        out.append(("" if cfg["cdp-enabled"] else "no ") + command)
    if platform not in CAMPUS and any(
        field in cfg
        for field in (
            "cdp-version",
            "spanning-tree-mode",
            "vlan-priority",
        )
    ):
        raise ConfigError("No CDP advertisement or spanning-tree mapping for this profile")
    if version := cfg.get("cdp-version"):
        if platform == "nxos":
            out.append(f"cdp advertise v{version}")
        else:
            out.append(("" if version == 2 else "no ") + "cdp advertise-v2")
    for key in ("timer", "holdtime"):
        if "cdp-" + key in cfg:
            if platform not in CDP_TIMERS:
                raise ConfigError("No CDP timer mapping for this profile")
            out.append(f"cdp {key} {cfg['cdp-' + key]}")
    if stp := cfg.get("eos-spanning-tree"):
        if platform != "eos":
            raise ConfigError("EOS spanning tree settings require EOS")
        if "mode" in stp:
            out.append("spanning-tree mode " + stp["mode"])
        for item in stp.get("mst-priority", []):
            out.append(f"spanning-tree mst {item['instance']} priority {item['priority']}")
    if mode := cfg.get("spanning-tree-mode"):
        out.append("spanning-tree mode " + mode)
    for item in cfg.get("vlan-priority", []):
        out.append(f"spanning-tree vlan {item['vlan-id']} priority {item['priority']}")
    if "ios-vrf-search" in cfg:
        if platform not in {"ios", "iosxe"}:
            raise ConfigError("IOS scoped domain search requires IOS or autonomous IOS XE")
        for row in cfg["ios-vrf-search"]:
            out.extend(f"ip domain list vrf {row['vrf']} {d}" for d in row["suffix"])
    if "domain-search" in cfg and platform != "nxos":
        if platform not in SEARCH:
            raise ConfigError("Unsupported DNS search list for target")
        out.extend(SEARCH[platform] + " " + d for d in cfg["domain-search"])
    for row in cfg.get("scoped-resolver", []):
        if platform != "eos":
            raise ConfigError("No scoped resolver mapping")
        out.append(f"ip name-server vrf {row['vrf']} {row['address']} priority {row['priority']}")
    if platform != "nxos" and (name := cfg.get("domain-name")):
        out.append(
            ("set system domain-name" if vy else NAMES.get(platform, "ip domain name")) + " " + name
        )
    if platform == "nxos":
        out.extend(nexus_mgmt_vrf.client_lines(cfg))
    else:
        for addr in cfg.get("name-server", []):
            start = "set system" if vy else "domain" if platform == "iosxr" else "ip"
            out.append(f"{start} name-server {addr}")
    for key in ("contact", "location"):
        if value := cfg.get("snmp-" + key):
            out.append(
                f"set service snmp {key} {shlex.quote(value)}"
                if vy
                else f"snmp-server {key} {value}"
            )
    if zone := cfg.get("time-zone"):
        body = " ".join(str(zone[k]) for k in ("name", "hours", "minutes") if k in zone)
        out.append(("set system time-zone " if vy else "clock timezone ") + body)
    if cfg.keys() & {"nxos-ssh-source-interface", "nxos-ssh-vrf-source"}:
        if platform != "nxos":
            raise ConfigError("Explicit SSH client source requires NX-OS")
        if source := cfg.get("nxos-ssh-source-interface"):
            out.append("ip ssh source-interface " + source)
        for row in cfg.get("nxos-ssh-vrf-source", []):
            out.append(f"ip ssh source-interface {row['source-interface']} vrf {row['vrf']}")
    if "ssh-version" in cfg:
        if platform not in SSH:
            raise ConfigError("No SSH version mapping")
        out.append(SSH[platform])
    if "iosxe-ssh-timeout-seconds" in cfg:
        if platform != "iosxe":
            raise ConfigError("SSH authentication timeout requires autonomous IOS XE")
        out.append(f"ip ssh time-out {cfg['iosxe-ssh-timeout-seconds']}")
    if "ssh-port" in cfg and vy:
        out.append(f"set service ssh port {cfg['ssh-port']}")
    if "sdwan-low-watermark" in cfg:
        out.append(f"memory free low-watermark processor {cfg['sdwan-low-watermark']}")
    for command, key in ROUTING_FLAGS.items():
        if key in cfg:
            if platform not in ROUTING_PLATFORMS:
                raise ConfigError("No global routing switch for this profile")
            out.append(("" if cfg[key] else "no ") + command)
    for command, key in TOGGLES.items():
        if cfg.get(key):
            if platform != "iosxe":
                raise ConfigError("Management service requires autonomous IOS XE")
            out.append(command)
    out.extend(lldp.global_lines(platform, cfg))
    if vy:
        if "vyos-commit-revisions" in cfg:
            out.append(
                f"set system config-management commit-revisions {cfg['vyos-commit-revisions']}"
            )
        if "vyos-commit-confirm-action" in cfg:
            out.append(
                "set system config-management commit-confirm action "
                + cfg["vyos-commit-confirm-action"]
            )
        watchdog = cfg.get("vyos-watchdog", {})
        for field in ("module", "timeout", "shutdown-timeout", "reboot-timeout"):
            if field in watchdog:
                out.append(f"set system watchdog {field} {watchdog[field]}")
        if cfg.get("vyos-lldp-service"):
            out.append("set service lldp")
        if cfg.get("vyos-lldp-legacy-parent"):
            out.append("set service lldp legacy-protocols")
        if cfg.get("vyos-lldp-cdp"):
            out.append("set service lldp legacy-protocols cdp")
        out.extend("set service lldp interface " + name for name in cfg.get("lldp-interface", []))
        for row in cfg.get("vyos-lldp-mode", []):
            out.append(f"set service lldp interface {row['name']} mode {row['mode']}")
        out.extend(vyos_lldp.lines(cfg))
        if value := cfg.get("pre-login-banner"):
            out.append("set system login banner pre-login " + shlex.quote(value))
        if value := cfg.get("post-login-banner"):
            out.append("set system login banner post-login " + shlex.quote(value))
    for kind in ("motd", "login"):
        if value := cfg.get(f"eos-{kind}-text"):
            if platform != "eos":
                raise ConfigError("EOS editor text requires an EOS target")
            out.extend([f"banner {kind}", *value.split("\n"), "EOF"])
        elif value := cfg.get(kind + "-banner"):
            if platform == "iosxe_sdwan":
                out.append(f"banner {kind} {value}")
            elif platform == "eos":
                if value.upper() == "EOF":
                    raise ConfigError("EOS terminator in banner")
                out.extend([f"banner {kind}", value, "EOF"])
            elif platform in {"ios", "iosxe", "iosxr", "nxos"}:
                marker = next((x for x in ("#", "@", "%") if x not in value), None)
                if not marker:
                    raise ConfigError("No safe banner delimiter")
                out.append(f"banner {kind} {marker}{value}{marker}")
            else:
                raise ConfigError("No equivalent banner stage")
    if platform == "nxos" and len(cfg.get("log-server", [])) > 8:
        raise ConfigError("NX-OS supports up to eight logging servers")
    for row in cfg.get("log-server", []):
        host = row["address"]
        if platform == "nxos" and row.keys() - {"address", "severity", "vrf", "facility"}:
            raise ConfigError("Unsupported NX-OS syslog fields")
        if platform != "nxos" and "facility" in row:
            raise ConfigError("NX-OS syslog facility requires NX-OS")
        if platform in IOS and row.keys() & {"severity", "vrf"}:
            raise ConfigError("NX-OS syslog fields cannot render on IOS")
        if platform in IOS:
            suffix = (
                f" transport {row['transport']} port {row['port']}" if "transport" in row else ""
            )
            out.append(f"logging host {host}{suffix}")
        elif platform == "eos" and set(row) == {"address"}:
            out.append(f"logging host {host}")
        elif platform == "iosxr" and "vrf" in row:
            out.append(f"logging {host} vrf {row['vrf']}")
        elif platform == "nxos" and set(row) == {"address"}:
            out.append(f"logging server {host}")
        elif platform == "nxos" and "severity" in row:
            option = f"logging server {host} {row['severity']}"
            if "facility" in row:
                option += f" facility {row['facility']}"
            if "vrf" in row:
                option += f" use-vrf {row['vrf']}"
            out.append(option)
        elif vy and "all-facilities-level" in row:
            out.append(
                f"set system syslog remote {host} facility all level {row['all-facilities-level']}"
            )
        else:
            raise ConfigError("No equivalent log target")
    if buf := cfg.get("eos-log-buffer"):
        if platform != "eos":
            raise ConfigError("EOS logging buffers are measured in messages")
        values = [str(buf[key]) for key in ("messages", "severity") if key in buf]
        out.append("logging buffered " + " ".join(values))
    if buf := cfg.get("log-buffer"):
        if platform not in IOS:
            raise ConfigError("No equivalent IOS logging buffer")
        out.append(f"logging buffered {buf['size']} {buf['severity']}")
    if level := cfg.get("log-all-level"):
        out.append("logging level all " + level)
    if level := cfg.get("log-trap-level"):
        out.append("logging trap " + level)
    if name := cfg.get("log-source-interface"):
        out.append("logging source-interface " + name)
    if cfg.get("log-origin-hostname"):
        out.append("logging origin-id hostname")
    return out


def lldp_boolean(value):
    if value in ("true", "false"):
        return value == "true"
    return sonic_boolean(value)


def sonic_boolean(value):
    if type(value) is bool:
        return value
    if value == "True":
        return True
    if value == "False":
        return False
    raise ConfigError("Invalid SONiC boolean representation")


def sonic_uint(value, low, high):
    if type(value) is int:
        parsed = value
    elif (
        isinstance(value, str)
        and len(value) <= len(str(high))
        and re.fullmatch(r"0|[1-9][0-9]*", value)
    ):
        parsed = int(value)
    else:
        raise ConfigError("Invalid SONiC integer representation")
    if not low <= parsed <= high:
        raise ConfigError("SONiC integer outside supported range")
    return parsed


def sonic_lldp_text(value):
    if not isinstance(value, str) or not value.isprintable():
        raise ConfigError("Invalid SONiC LLDP text value")
    return value


def sonic(cfg, table, key, fields):
    if table == "DNS_NAMESERVER" and not fields:
        append_unique(cfg, "name-server", ip(key))
    elif sonic_resolver.consume(cfg, table, key, fields):
        return True
    elif (
        table == "BANNER_MESSAGE"
        and key == "global"
        and fields
        and not fields.keys() - {"motd", "login", "state"}
    ):
        for field, val in fields.items():
            store(cfg, "banner-state" if field == "state" else field + "-banner", val)
    elif table == "SNMP" and key in {"LOCATION", "CONTACT"} and set(fields) == {key.title()}:
        store(cfg, "snmp-" + key.lower(), fields[key.title()])
    elif table == "SYSLOG_SERVER" and not fields.keys() - {"port", "protocol", "vrf", "severity"}:
        rename = {"protocol": "transport", "severity": "sonic-severity"}
        attrs = {rename.get(k, k): v for k, v in fields.items()}
        if "port" in attrs:
            attrs["port"] = sonic_uint(attrs["port"], 1, 65535)
        log_target(cfg, key, **attrs)
    elif (
        table == "LLDP"
        and key == "GLOBAL"
        and fields
        and not fields.keys()
        - {
            "enabled",
            "hello_time",
            "multiplier",
            "mode",
            "system_name",
            "system_description",
            "supp_mgmt_address_tlv",
            "supp_system_capabilities_tlv",
        }
    ):
        for k, v in fields.items():
            if k in {"enabled", "supp_mgmt_address_tlv", "supp_system_capabilities_tlv"}:
                v = lldp_boolean(v)
            elif k == "hello_time":
                v = sonic_uint(v, 5, 254)
            elif k == "multiplier":
                v = sonic_uint(v, 1, 10)
            elif k in {"system_name", "system_description"}:
                v = sonic_lldp_text(v)
            internal = {
                "hello_time": "lldp-timer",
                "system_name": "lldp-system-name",
                "system_description": "lldp-system-description",
                "supp_mgmt_address_tlv": "lldp-suppress-mgmt-address-tlv",
                "supp_system_capabilities_tlv": "lldp-suppress-system-capabilities-tlv",
            }.get(k, "lldp-" + k)
            store(cfg, internal, v)
    elif table == "LLDP_PORT" and fields and set(fields) <= {"enabled", "mode"}:
        port = {"name": key, **fields}
        if "enabled" in port:
            port["enabled"] = lldp_boolean(port["enabled"])
        append_unique(cfg, "lldp-port", port)
    elif (
        table == "NTP"
        and key == "global"
        and fields
        and not fields.keys() - {"admin_state", "src_intf"}
    ):
        if "admin_state" in fields:
            store(cfg, "ntp-admin-state", fields["admin_state"])
        if "src_intf" in fields:
            store(
                cfg,
                "ntp-source-interfaces"
                if isinstance(fields["src_intf"], list)
                else "ntp-source-interface",
                fields["src_intf"],
            )
    else:
        return False
    return True


def sonic_db(cfg, db):
    if servers := cfg.get("name-server"):
        db["DNS_NAMESERVER"] = {s: {} for s in servers}
    if domains := cfg.get("domain-search"):
        db["DNS_OPTIONS"] = {"GLOBAL": {"search": domains}}
    sonic_resolver.write(cfg, db)
    for kind in ("contact", "location"):
        if value := cfg.get("snmp-" + kind):
            db.setdefault("SNMP", {})[kind.upper()] = {kind.title(): value}
    for key, native in (
        ("motd-banner", "motd"),
        ("login-banner", "login"),
        ("banner-state", "state"),
    ):
        if key in cfg:
            db.setdefault("BANNER_MESSAGE", {}).setdefault("global", {})[native] = cfg[key]
    for key, native in (
        ("lldp-enabled", "enabled"),
        ("lldp-mode", "mode"),
        ("lldp-timer", "hello_time"),
        ("lldp-multiplier", "multiplier"),
        ("lldp-system-name", "system_name"),
        ("lldp-system-description", "system_description"),
        ("lldp-suppress-mgmt-address-tlv", "supp_mgmt_address_tlv"),
        ("lldp-suppress-system-capabilities-tlv", "supp_system_capabilities_tlv"),
    ):
        if key in cfg:
            db.setdefault("LLDP", {}).setdefault("GLOBAL", {})[native] = cfg[key]
    for row in cfg.get("lldp-port", []):
        db.setdefault("LLDP_PORT", {})[row["name"]] = {k: v for k, v in row.items() if k != "name"}
    for target in cfg.get("log-server", []):
        fields = {
            native: target[key]
            for key, native in (
                ("port", "port"),
                ("transport", "protocol"),
                ("vrf", "vrf"),
                ("sonic-severity", "severity"),
            )
            if key in target
        }
        db.setdefault("SYSLOG_SERVER", {})[target["address"]] = fields
    for key, native in (
        ("ntp-admin-state", "admin_state"),
        ("ntp-source-interfaces", "src_intf"),
        ("ntp-source-interface", "src_intf"),
    ):
        if key in cfg:
            db.setdefault("NTP", {}).setdefault("global", {})[native] = cfg[key]


def classic_netconf_lines(platform, cfg):
    """Render after ACL definitions. Do not enable the YANG service by inference."""
    if "ios-netconf" not in cfg:
        return []
    if platform != "ios":
        raise ConfigError("Classic NETCONF requires the IOS profile")
    service = cfg["ios-netconf"]
    suffix = f" acl {service['access-list']}" if "access-list" in service else ""
    return ["netconf ssh" + suffix] + [
        f"netconf {name} {service[name]}"
        for name in ("lock-time", "max-sessions", "max-message")
        if name in service
    ]
