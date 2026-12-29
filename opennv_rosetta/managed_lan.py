"""Narrow managed cEdge LAN IP service subset, kept separate from autonomous XE."""

import ipaddress
import re

from .model import ConfigError
from .sdwan import is_service_vpn

PROFILE = "iosxe_sdwan"
KEY = "iosxe-sdwan-lan-ip"
IFKEY = "iosxe-sdwan-lan-ip-interface"
PORT = r"(?:GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|FortyGigabitEthernet|HundredGigE)[0-9]+(?:/[0-9]+){0,3}"


def global_command(profile, line, state):
    if profile != PROFILE:
        return False
    if line in {"ipv6 unicast-routing", "no ipv6 unicast-routing"}:
        if "ipv6-routing" in state:
            raise ConfigError("Repeated managed IPv6 routing")
        state.update(profile=PROFILE, **{"ipv6-routing": not line.startswith("no ")})
        return True
    if line in {"ip dns server", "no ip dns server", "ip domain proxy", "no ip domain proxy"}:
        key = "dns-server" if "dns server" in line else "dns-proxy"
        if key in state:
            raise ConfigError("Repeated managed DNS setting")
        state.update(profile=PROFILE, **{key: not line.startswith("no ")})
        return True
    m = re.fullmatch(
        r"ip pim vrf ([0-9]{1,5}) rp-candidate ("
        + PORT
        + r")(?: interval ([0-9]{1,5}))?(?: priority ([0-9]{1,3}))?",
        line,
    )
    if m:
        row = {"vrf": m[1], "interface": m[2]}
        if m[3] is not None:
            row["interval"] = int(m[3])
        if m[4] is not None:
            row["priority"] = int(m[4])
        state.setdefault("profile", PROFILE)
        state.setdefault("rp-candidate", []).append(row)
        return True
    return False


def system_command(profile, line, state):
    if profile != PROFILE or line not in {
        "alarms alarm bfd-state-change syslog",
        "no alarms alarm bfd-state-change syslog",
    }:
        return False
    if "bfd-syslog" in state:
        raise ConfigError("Repeated managed BFD alarm setting")
    state.update(profile=PROFILE, **{"bfd-syslog": not line.startswith("no ")})
    return True


def interface_command(profile, line, cfg):
    if profile != PROFILE:
        return False
    if m := re.fullmatch(r"(no )?ipv6 nd (managed-config-flag|other-config-flag)", line):
        key = "managed-address" if m[2] == "managed-config-flag" else "other-configuration"
        data = cfg.setdefault(IFKEY, {"profile": PROFILE})
        if key in data:
            raise ConfigError("Repeated managed IPv6 ND flag")
        data[key] = not bool(m[1])
        return True
    if m := re.fullmatch(r"ipv6 nd prefix ([0-9A-Fa-f:]+/[0-9]+)( no-advertise)?", line):
        try:
            prefix = str(ipaddress.IPv6Network(m[1], strict=True))
        except ValueError as e:
            raise ConfigError("Invalid managed IPv6 ND prefix") from e
        row = {"prefix": prefix, "advertise": not bool(m[2])}
        rows = cfg.setdefault(IFKEY, {"profile": PROFILE}).setdefault("prefix", [])
        if any(x["prefix"] == prefix for x in rows):
            raise ConfigError("Repeated IPv6 ND prefix")
        rows.append(row)
        return True
    return False


def validate(state):
    if not state:
        return
    if state.get("profile") != PROFILE:
        raise ConfigError("Managed LAN IP profile mismatch")
    if set(state) - {
        "profile",
        "ipv6-routing",
        "dns-server",
        "dns-proxy",
        "bfd-syslog",
        "rp-candidate",
    }:
        raise ConfigError("Unsupported managed LAN IP field")
    if "ipv6-routing" in state and type(state["ipv6-routing"]) is not bool:
        raise ConfigError("Invalid managed routing setting")
    for row in state.get("rp-candidate", []):
        if (
            set(row) - {"vrf", "interface", "interval", "priority"}
            or not is_service_vpn(row["vrf"])
            or not re.fullmatch(PORT, row["interface"])
            or not 1 <= row.get("interval", 1) <= 16383
            or not 0 <= row.get("priority", 0) <= 255
        ):
            raise ConfigError("Invalid managed PIM RP candidate")


def validate_interfaces(rows):
    for row in rows:
        cfg = row["config"]
        data = cfg.get(IFKEY)
        if not data:
            continue
        if (
            data.get("profile") != PROFILE
            or set(data) - {"profile", "prefix", "managed-address", "other-configuration"}
            or not re.fullmatch(PORT, row["name"])
        ):
            raise ConfigError("Invalid managed LAN IP interface")
        for p in data.get("prefix", []):
            try:
                canonical = str(ipaddress.IPv6Network(p["prefix"], strict=True))
            except ValueError as exc:
                raise ConfigError("Invalid ND prefix model") from exc
            if (
                set(p) != {"prefix", "advertise"}
                or canonical != p["prefix"]
                or type(p["advertise"]) is not bool
            ):
                raise ConfigError("Invalid ND prefix model")


def global_lines(state):
    if "ipv6-routing" in state:
        yield ("" if state["ipv6-routing"] else "no ") + "ipv6 unicast-routing"
    for k, cmd in (("dns-server", "ip dns server"), ("dns-proxy", "ip domain proxy")):
        if k in state:
            yield ("" if state[k] else "no ") + cmd
    for r in state.get("rp-candidate", []):
        line = f"ip pim vrf {r['vrf']} rp-candidate {r['interface']}"
        for option in ("interval", "priority"):
            if option in r:
                line += f" {option} {r[option]}"
        yield line


def system_lines(state):
    if "bfd-syslog" in state:
        yield (
            " alarms alarm bfd-state-change syslog"
            if state["bfd-syslog"]
            else " no alarms alarm bfd-state-change syslog"
        )


def interface_lines(cfg):
    data = cfg.get(IFKEY, {})
    for p in data.get("prefix", []):
        yield " ipv6 nd prefix " + p["prefix"] + ("" if p["advertise"] else " no-advertise")
    for key, cmd in (
        ("managed-address", "managed-config-flag"),
        ("other-configuration", "other-config-flag"),
    ):
        if key in data:
            yield (" " if data[key] else " no ") + "ipv6 nd " + cmd
