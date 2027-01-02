"""Explicit first-hop redundancy profiles. No implicit election or failover state."""

from __future__ import annotations

import re
from ipaddress import ip_address, ip_interface

from .model import ConfigError, ip
from .policy import decimal

IOS = {"ios", "iosxe"}
TRACK = IOS | {"nxos", "iosxe_sdwan"}
AF = {"iosxe", "iosxe_sdwan", "nxos"}


def put(row, field, value):
    if field in row:
        raise ConfigError("Duplicate gateway setting")
    row[field] = value


def add(row, field, value):
    items = row.setdefault(field, [])
    if value in items:
        raise ConfigError("Repeated gateway value")
    items.append(value)


def global_command(platform, system, line):
    if platform == "iosxe" and line == "fhrp version vrrp v3":
        put(system, "vrrp-version-3", True)
    else:
        return False
    return True


def group(cfg, platform, protocol, number, family, af=False):
    selector = {"protocol": protocol, "group-id": decimal(number, 4095), "family": family}
    rows = cfg.setdefault("gateway-group", [])
    for row in rows:
        if all(row[k] == v for k, v in selector.items()):
            if row.get("address-family-mode", False) != af:
                raise ConfigError("Conflicting VRRP configuration modes")
            return row
    row = {**selector, "profile": platform}
    if af:
        row["address-family-mode"] = True
    rows.append(row)
    return row


def nested(platform, cfg, header):
    if platform == "nxos" and (m := re.fullmatch(r"glbp ([0-9]+)", header)):
        return group(cfg, platform, "glbp", m[1], "ipv4")
    if platform == "nxos" and (m := re.fullmatch(r"hsrp ([0-9]+)( ipv6)?", header)):
        return group(cfg, platform, "hsrp", m[1], "ipv6" if m[2] else "ipv4")
    if platform == "nxos" and (m := re.fullmatch(r"vrrp ([0-9]+)", header)):
        return group(cfg, platform, "vrrp", m[1], "ipv4")
    command = "vrrpv3" if platform == "nxos" else "vrrp"
    if platform in AF and (
        m := re.fullmatch(command + r" ([0-9]+) address-family (ipv4|ipv6)", header)
    ):
        return group(cfg, platform, "vrrp", m[1], m[2], True)
    return None


def command(platform, interfaces, s):
    if not s.parents or len(s.parents) > 2 or not s.parents[0].startswith("interface "):
        return False
    cfg = interfaces.get(s.parents[0][10:])
    if cfg is None:
        return False
    line = s.command
    # EOS expresses preemption-off as an unqualified negative command rather
    # than a positive setting inside the VRRP group.
    if (
        platform == "eos"
        and len(s.parents) == 1
        and (m := re.fullmatch(r"no vrrp ([0-9]+) preempt", line))
    ):
        row = group(cfg, platform, "vrrp", m[1], "shared")
        put(row, "no-preempt", True)
        return True
    if len(s.parents) == 2:
        row = nested(platform, cfg, s.parents[1])
        if row is None:
            return False
    elif platform in TRACK and (
        m := re.fullmatch(("hsrp" if platform == "nxos" else "standby") + r" version ([12])", line)
    ):
        put(cfg, "hsrp-version", int(m[1]))
        return True
    elif nested(platform, cfg, line) is not None:
        return True
    elif (platform in IOS or platform == "iosxe_sdwan" and line.startswith("standby ")) and (
        m := re.fullmatch(r"(standby|glbp|vrrp) ([0-9]+) (.+)", line)
    ):
        row = group(cfg, platform, "hsrp" if m[1] == "standby" else m[1], m[2], "ipv4")
        line = m[3]
    elif platform == "eos" and (m := re.fullmatch(r"vrrp ([0-9]+) (.+)", line)):
        row = group(cfg, platform, "vrrp", m[1], "shared")
        line = m[2]
    else:
        return False
    proto = row["protocol"]
    family = row["family"]
    af = row.get("address-family-mode", False)
    eos = platform == "eos"
    classic_nx = platform == "nxos" and proto == "vrrp" and not af
    if m := re.fullmatch(("priority(?:-level)?" if eos else "priority") + r" ([0-9]+)", line):
        put(row, "priority", decimal(m[1], 255))
    elif m := re.fullmatch(r"preempt(?: delay minimum ([0-9]+))?", line):
        put(row, "preempt", True)
        if m[1]:
            put(row, "preempt-delay", decimal(m[1], 3600))
    elif proto in {"hsrp", "glbp"} and (m := re.fullmatch(r"timers ([0-9]+) ([0-9]+)", line)):
        put(row, "hello", decimal(m[1], 255))
        put(row, "hold", decimal(m[2], 255))
    elif proto == "vrrp" and not eos and (m := re.fullmatch(r"timers advertise ([0-9]+)", line)):
        put(
            row,
            "advertisement-ms" if af else "advertisement-seconds",
            decimal(m[1], 40950 if af else 255),
        )
    elif proto == "glbp" and (
        m := re.fullmatch(r"load-balancing (host-dependent|weighted|round-robin)", line)
    ):
        put(row, "load-balancing", m[1])
    elif proto == "glbp" and (m := re.fullmatch(r"forwarder preempt delay minimum ([0-9]+)", line)):
        put(row, "forwarder-preempt-delay", decimal(m[1], 3600))
    elif proto == "glbp" and (
        m := re.fullmatch(r"weighting ([0-9]+) lower ([0-9]+) upper ([0-9]+)", line)
    ):
        put(
            row,
            "weighting",
            {
                k: decimal(v, 254)
                for k, v in zip(("maximum", "lower", "upper"), m.groups(), strict=True)
            },
        )
    elif eos and line == "disabled":
        put(row, "disabled", True)
    elif eos and (m := re.fullmatch(r"ipv4 version ([23])", line)):
        put(row, "ipv4-version", int(m[1]))
    elif platform == "iosxe_sdwan" and af and family == "ipv4" and line == "vrrpv2":
        put(row, "vrrp-v2-compatibility", True)
    elif eos and (m := re.fullmatch(r"ipv([46]) (\S+)", line)):
        put(row, "ipv" + m[1] + "-address", ip(m[2], family=int(m[1])))
    elif eos and (m := re.fullmatch(r"ipv4 (\S+) secondary", line)):
        add(row, "ipv4-secondary-address", ip(m[1], family=4))
    elif eos and (m := re.fullmatch(r"advertisement interval ([0-9]+)", line)):
        put(row, "advertisement-seconds", decimal(m[1], 255))
    elif classic_nx and line in {"shutdown", "no shutdown"}:
        put(row, "enabled", line == "no shutdown")
    elif classic_nx and (m := re.fullmatch(r"address (\S+)", line)):
        put(row, "ipv4-address", ip(m[1], family=4))
    elif af and (m := re.fullmatch(r"address (\S+) primary", line)):
        put(row, family + "-address", ip(m[1], family=int(family[-1])))
    elif (
        af
        and family == "ipv6"
        and platform in {"iosxe", "iosxe_sdwan"}
        and (m := re.fullmatch(r"address (\S+/[0-9]+)", line))
    ):
        add(row, "additional-address", ip(m[1], "interface", 6))
    elif not (af or eos or classic_nx) and (m := re.fullmatch(r"ip (\S+)", line)):
        put(row, family + "-address", ip(m[1], family=int(family[-1])))
    elif (
        af
        and platform == "iosxe_sdwan"
        and (m := re.fullmatch(r"tloc-change increase-preference ([0-9]+)", line))
    ):
        put(row, "tloc-preference-increase", decimal(m[1], 4294967295))
    elif (
        af
        and platform in {"iosxe", "iosxe_sdwan"}
        and (m := re.fullmatch(r"track ([1-9][0-9]{0,2}|1000)( shutdown)?", line))
    ):
        add(row, "shutdown-track" if m[2] else "priority-track", {"object": m[1]})
    elif eos and (m := re.fullmatch(r"tracked-object (\S+) shutdown", line)):
        add(row, "shutdown-track", {"object": m[1]})
    elif m := re.fullmatch(tracking_label(row) + r" (\S+) decrement ([0-9]+)", line):
        if not eos:
            decimal(m[1], 1000)
        add(row, "priority-track", {"object": m[1], "decrement": decimal(m[2], 255)})
    else:
        return False
    return True


def tracking_label(row):
    if row["protocol"] == "glbp":
        return "weighting track"
    if row["profile"] == "eos":
        return "tracked-object"
    if row["profile"] == "nxos" and row["protocol"] == "vrrp":
        return "object-track"
    return "track"


def vyos(system, parts):
    if len(parts) < 6 or tuple(parts[:4]) != ("set", "high-availability", "vrrp", "group"):
        return False
    name = parts[4]
    rows = system.setdefault("vrrp-group", [])
    row = next((r for r in rows if r["name"] == name), None)
    if row is None:
        row = {"name": name}
        rows.append(row)
    match tuple(parts[5:]):
        case ("interface", device):
            put(row, "interface", device)
        case ("vrid" | "priority" | "preempt-delay") as key, value:
            put(row, key, decimal(value, 65535))
        case ("disable",):
            put(row, "disabled", True)
        case ("no-preempt",):
            put(row, "no-preempt", True)
        case ("track", "interface", device):
            add(row, "track-interface", device)
        case ("hello-source-address", addr):
            put(row, "hello-source-address", ip(addr))
        case ("peer-address", addr):
            add(row, "peer-address", ip(addr))
        case ("address", addr):
            add(row, "address", ip(addr, "interface"))
        case _:
            return False
    return True


def unicast(value, version, prefix=False):
    if ip(value, "interface" if prefix else "host", version) != value:
        raise ConfigError("Noncanonical gateway address")
    addr = ip_interface(value).ip if prefix else ip_address(value)
    if (
        addr.is_multicast
        or addr.is_unspecified
        or addr.is_loopback
        or str(addr) == "255.255.255.255"
    ):
        raise ConfigError("Expected a unicast virtual address")


def validate_system(system, interfaces):
    # The NX-OS feature is device-wide. A v3 group on a different interface
    # still conflicts with a classic v2 group or a v2 feature declaration.
    modes = {"vrrp", "vrrpv3"}.intersection(system.get("nxos-feature", []))
    for interface in interfaces:
        for group in interface.get("config", {}).get("gateway-group", ()):
            if group["profile"] == "nxos" and group["protocol"] == "vrrp":
                modes.add("vrrpv3" if group.get("address-family-mode") else "vrrp")
    if len(modes) > 1:
        raise ConfigError("Conflicting NX-OS VRRP features")
    seen = set()
    if system.get("vrrp-version-3") is False:
        raise ConfigError("VRRP global disable is outside the profile")
    for row in system.get("vrrp-group", []):
        key = (row["interface"], row["vrid"])
        if (
            key in seen
            or row.get("disabled") is False
            or row.get("no-preempt") is False
            or ("no-preempt" in row and "preempt-delay" in row)
        ):
            raise ConfigError("Duplicate VRID or conflicting preemption")
        seen.add(key)
        family = ip_interface(ip(row["address"][0], "interface")).version
        for addr in row["address"]:
            unicast(addr, family, True)
        for addr in row.get("peer-address", []):
            unicast(addr, family)
        if "hello-source-address" in row:
            unicast(row["hello-source-address"], family)
            if row["hello-source-address"] in row.get("peer-address", []):
                raise ConfigError("VRRP peer equals source")


def validate_interface(cfg):
    if "gateway-group" in cfg and (
        cfg.get("routed") is False
        or cfg.keys() & {"mode", "access-vlan", "trunk-allowed", "native-vlan"}
    ):
        raise ConfigError("Expected a routed gateway interface")
    for row in cfg.get("gateway-group", []):
        p, proto, n, family = row["profile"], row["protocol"], row["group-id"], row["family"]
        af = row.get("address-family-mode", False)
        if row.get("address-family-mode") is False or row.get("preempt") is False:
            raise ConfigError("Unsupported explicit disable")
        if "disabled" in row and (p != "eos" or proto != "vrrp" or row["disabled"] is not True):
            raise ConfigError("Disabled state requires an EOS VRRP group")
        if (p == "eos") != (family == "shared"):
            raise ConfigError("Invalid gateway family")
        if proto == "hsrp":
            if p not in TRACK or af or n > 255 and cfg.get("hsrp-version") != 2:
                raise ConfigError("High HSRP group requires explicit version 2")
            if family == "ipv6" and (p != "nxos" or cfg.get("hsrp-version") != 2):
                raise ConfigError("Expected NX-OS HSRPv2")
        elif proto == "glbp":
            if (
                p not in IOS | {"nxos"}
                or n > (1024 if p == "nxos" else 1023)
                or af
                or family != "ipv4"
            ):
                raise ConfigError("Invalid GLBP profile")
        else:
            if not 1 <= n <= 255 or not 1 <= row.get("priority", 100) <= 254:
                raise ConfigError("Invalid VRID or VRRP priority")
            if (af and p not in AF) or (not af and (p == "iosxe_sdwan" or family == "ipv6")):
                raise ConfigError("VRRP family syntax does not match profile")
        if "preempt-delay" in row and not row.get("preempt"):
            raise ConfigError("Preempt delay without preemption")
        if "no-preempt" in row and (
            p != "eos"
            or row["no-preempt"] is not True
            or row.get("preempt")
            or "preempt-delay" in row
        ):
            raise ConfigError("Invalid explicit VRRP preemption disable")
        if ("hello" in row) != ("hold" in row) or "hold" in row and row["hold"] <= row["hello"]:
            raise ConfigError("Invalid first-hop hello and hold timers")
        if proto == "vrrp" and "hello" in row:
            raise ConfigError("VRRP uses an advertisement interval")
        if "advertisement-ms" in row and (not af or row["advertisement-ms"] < 100):
            raise ConfigError("Invalid VRRP advertisement interval in milliseconds")
        if "advertisement-seconds" in row and (
            af or proto != "vrrp" or (p == "eos" and not 1 <= row["advertisement-seconds"] <= 255)
        ):
            raise ConfigError("Invalid VRRP advertisement interval in seconds")
        if "advertisement-seconds" in row and p not in {"eos", "ios", "iosxe"}:
            raise ConfigError("VRRP advertisement interval is outside the profile")
        if proto != "glbp" and row.keys() & {
            "weighting",
            "forwarder-preempt-delay",
            "load-balancing",
        }:
            raise ConfigError("GLBP-specific setting")
        if w := row.get("weighting"):
            if not w["lower"] < w["upper"] <= w["maximum"]:
                raise ConfigError("Inconsistent GLBP weighting thresholds")
        if "ipv4-version" in row and p != "eos":
            raise ConfigError("Unexpected IPv4 VRRP version selector")
        if "vrrp-v2-compatibility" in row and not (
            p == "iosxe_sdwan"
            and proto == "vrrp"
            and af
            and family == "ipv4"
            and row["vrrp-v2-compatibility"] is True
        ):
            raise ConfigError("Expected managed XE IPv4 VRRP compatibility mode")
        if "enabled" in row and (p != "nxos" or proto != "vrrp" or af):
            raise ConfigError("Enabled state requires classic NX-OS IPv4 VRRP")
        if "ipv4-secondary-address" in row and (p != "eos" or "ipv4-address" not in row):
            raise ConfigError("IPv4 secondary VRRP addresses require EOS")
        for addr in row.get("ipv4-secondary-address", []):
            unicast(addr, 4)
            if addr == row.get("ipv4-address"):
                raise ConfigError("Duplicate primary and secondary VRRP address")
        for version in (4, 6):
            key = f"ipv{version}-address"
            if key in row:
                if family not in (f"ipv{version}", "shared"):
                    raise ConfigError("Wrong virtual address family")
                unicast(row[key], version)
        if not row.keys() & {"ipv4-address", "ipv6-address"}:
            raise ConfigError("Gateway group has no explicit virtual address")
        if p == "nxos" and proto == "vrrp" and not af:
            matching = [
                ip_interface(value)
                for value in cfg.get("address", [])
                if ip_interface(value).version == 4
            ]
            if not any(
                ip_address(row["ipv4-address"]) in interface.network for interface in matching
            ):
                raise ConfigError(
                    "Classic NX-OS VRRP virtual address must share the interface subnet"
                )
        for addr in row.get("additional-address", []):
            if not af or family != "ipv6" or p == "nxos":
                raise ConfigError("Unexpected additional virtual address")
            unicast(addr, 6, True)
        xe_vrrp = af and p in {"iosxe", "iosxe_sdwan"} and proto == "vrrp"
        for track in row.get("priority-track", []):
            if "decrement" not in track and not xe_vrrp:
                raise ConfigError("An explicit decrement is required for this gateway")
        if "shutdown-track" in row and p != "eos" and not xe_vrrp:
            raise ConfigError("Unsupported tracked shutdown")
        if p != "eos":
            seen = set()
            for track in row.get("priority-track", []) + row.get("shutdown-track", []):
                number = decimal(track["object"], 1000)
                if not number or number in seen:
                    raise ConfigError("Invalid or conflicting tracking reference")
                seen.add(number)


def global_lines(platform, system):
    output = []
    if system.get("vrrp-version-3"):
        if platform != "iosxe":
            raise ConfigError("Global VRRPv3 requires autonomous XE")
        output.append("fhrp version vrrp v3")
    for row in system.get("vrrp-group", []):
        if platform != "vyos":
            raise ConfigError("Named VRRP groups require VyOS")
        base = "set high-availability vrrp group " + row["name"] + " "
        for field in ("interface", "vrid", "priority", "preempt-delay", "hello-source-address"):
            if field in row:
                output.append(base + field + " " + str(row[field]))
        if row.get("disabled"):
            output.append(base + "disable")
        if row.get("no-preempt"):
            output.append(base + "no-preempt")
        for key in ("address", "peer-address", "track-interface"):
            for item in row.get(key, []):
                output.append(base + key.replace("track-interface", "track interface") + " " + item)
    return output


def interface_lines(platform, cfg):
    out = []
    if "hsrp-version" in cfg:
        if platform not in TRACK:
            raise ConfigError("Unsupported HSRP version selection")
        keyword = "hsrp" if platform == "nxos" else "standby"
        out.append(f" {keyword} version {cfg['hsrp-version']}")
    for row in cfg.get("gateway-group", []):
        if platform != row["profile"]:
            raise ConfigError("First-hop gateway requires its original platform")
        proto = row["protocol"]
        family = row["family"]
        n = row["group-id"]
        af = row.get("address-family-mode")
        if af:
            start = "vrrpv3" if platform == "nxos" else "vrrp"
            out.append(f" {start} {n} address-family {family}")
            lead = "  "
        elif platform == "nxos":
            out.append(f" {proto} {n}" + (" ipv6" if family == "ipv6" else ""))
            lead = "  "
        else:
            lead = f" {'standby' if proto == 'hsrp' else proto} {n} "
        if row.get("disabled"):
            out.append(lead + "disabled")
        if "ipv4-version" in row:
            out.append(lead + f"ipv4 version {row['ipv4-version']}")
        if row.get("vrrp-v2-compatibility"):
            out.append(lead + "vrrpv2")
        if "priority" in row:
            out.append(
                lead
                + ("priority-level " if platform == "eos" else "priority ")
                + str(row["priority"])
            )
        if row.get("preempt"):
            delay = f" delay minimum {row['preempt-delay']}" if "preempt-delay" in row else ""
            out.append(lead + "preempt" + delay)
        if row.get("no-preempt"):
            out.append(f" no vrrp {n} preempt")
        if "advertisement-seconds" in row and platform == "eos":
            out.append(lead + f"advertisement interval {row['advertisement-seconds']}")
        if "hello" in row:
            out.append(lead + f"timers {row['hello']} {row['hold']}")
        for key in ("advertisement-ms", "advertisement-seconds"):
            if key == "advertisement-seconds" and platform == "eos":
                continue
            if key in row:
                out.append(lead + "timers advertise " + str(row[key]))
        if "load-balancing" in row:
            out.append(lead + "load-balancing " + row["load-balancing"])
        if "forwarder-preempt-delay" in row:
            out.append(
                lead + "forwarder preempt delay minimum " + str(row["forwarder-preempt-delay"])
            )
        if w := row.get("weighting"):
            out.append(lead + f"weighting {w['maximum']} lower {w['lower']} upper {w['upper']}")
        for track in row.get("priority-track", []):
            suffix = f" decrement {track['decrement']}" if "decrement" in track else ""
            out.append(lead + f"{tracking_label(row)} {track['object']}" + suffix)
        for track in row.get("shutdown-track", []):
            out.append(lead + f"{tracking_label(row)} {track['object']} shutdown")
        if "tloc-preference-increase" in row:
            out.append(lead + f"tloc-change increase-preference {row['tloc-preference-increase']}")
        for fam in ("ipv4", "ipv6"):
            if value := row.get(fam + "-address"):
                if af:
                    out.append(lead + f"address {value} primary")
                elif platform == "nxos" and proto == "vrrp":
                    out.append(lead + "address " + value)
                elif platform == "eos":
                    out.append(lead + f"{fam} {value}")
                else:
                    out.append(lead + "ip " + value)
        if "enabled" in row:
            out.append(lead + ("no shutdown" if row["enabled"] else "shutdown"))
        for addr in row.get("additional-address", []):
            out.append(lead + "address " + addr)
        for addr in row.get("ipv4-secondary-address", []):
            out.append(lead + f"ipv4 {addr} secondary")
    return out
