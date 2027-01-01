"""Selected OSPFv2 process, participation, network and area settings."""

import re
from ipaddress import IPv4Address, IPv4Network

from . import redistribution
from .model import ConfigError, ip

IOS = {"ios", "iosxe", "iosxe_sdwan"}


# Native spellings and documented profile ceilings. The platform can impose a lower limit.
PATH_LIMITS = {
    "ios": ("maximum-paths", 16),
    "iosxe": ("maximum paths", 32),
    "iosxr": ("maximum paths", 64),
    "nxos": ("maximum-paths", 16),
    "eos": ("maximum-paths", 128),
    "vyos": ("maximum-paths", 64),
}


def path_limit(platform, process, words):
    """Keep nested Nexus/XR VRFs independent of their parent and sibling limits."""
    if platform not in PATH_LIMITS:
        return False
    command, maximum = PATH_LIMITS[platform]
    vrf = None
    if platform in {"nxos", "iosxr"} and (match := re.fullmatch(r"vrf (\S+)", words[0])):
        vrf = match[1]
        if len(words) == 1:
            process.setdefault("ospf-path-vrf", []).append({"name": vrf})
            return True
        words = words[1:]
    if len(words) != 1:
        return False
    row = process
    if vrf is not None:
        row = next((item for item in process.get("ospf-path-vrf", []) if item["name"] == vrf), None)
        if row is None:
            raise ConfigError("Missing OSPF VRF context")
        if match := re.fullmatch(r"router-id (\S+)", words[0]):
            insert(row, "router-id", ip(match[1], family=4))
            return True
    if not (match := re.fullmatch(command + r" ([1-9][0-9]{0,2})", words[0])):
        return False
    value = int(match[1])
    if value > maximum:
        raise ConfigError("OSPF maximum paths exceeds the documented profile range")
    insert(row, "path-limit", {"profile": platform, "maximum-paths": value})
    return True


def path_line(platform, row):
    limit = row["path-limit"]
    if platform != limit["profile"] or platform not in PATH_LIMITS:
        raise ConfigError("OSPF path limits require the source platform and its path capacity")
    keyword, maximum = PATH_LIMITS[platform]
    if not 1 <= limit["maximum-paths"] <= maximum:
        raise ConfigError("Invalid OSPF path limit")
    prefix = "set protocols ospf " if platform == "vyos" else " "
    return f"{prefix}{keyword} {limit['maximum-paths']}"


def area(text):
    if "." in text:
        return int(IPv4Address(ip(text, family=4)))
    if re.fullmatch(r"[0-9]{1,10}", text) and int(text) < 2**32:
        return int(text)
    raise ConfigError("Invalid OSPF area")


def process_name(platform, value):
    if platform in IOS | {"eos"} and not (
        re.fullmatch(r"[1-9][0-9]{0,4}", value) and int(value) <= 65535
    ):
        raise ConfigError("Invalid numeric OSPF process ID")
    return value


_LSA_KEYS = ("maximum-lsa", "warning-percent", "ignore-time", "ignore-count", "reset-time")


def eos_max_lsa(process, line):
    """Preserve explicit options. The model validates the range of each field."""
    match = re.fullmatch(
        r"max-lsa (0|[1-9][0-9]{0,5})(?: ([1-9][0-9]?))?"
        r"(?: ignore-time ([1-9][0-9]?))?"
        r"(?: ignore-count ([1-9][0-9]?))?"
        r"(?: reset-time ([1-9][0-9]?))?",
        line,
    )
    if not match:
        raise ConfigError("Invalid EOS OSPF max-lsa command")
    settings = {k: int(v) for k, v in zip(_LSA_KEYS, match.groups(), strict=True) if v is not None}
    insert(process, "eos-max-lsa", settings)


def eos_max_lsa_line(platform, process):
    if platform != "eos":
        raise ConfigError("OSPF max-lsa protection requires EOS")
    settings = process["eos-max-lsa"]
    parts = [" max-lsa", str(settings["maximum-lsa"])]
    if "warning-percent" in settings:
        parts.append(str(settings["warning-percent"]))
    for name in _LSA_KEYS[2:]:
        if name in settings:
            parts.extend([name, str(settings[name])])
    return " ".join(parts)


def insert(row, key, value):
    if key in row:
        raise ConfigError("Duplicate OSPF setting")
    row[key] = value


def network(process, prefix, area_id):
    process.setdefault("network-match", []).append(
        {"prefix": ip(prefix, "network", 4), "area": area(area_id)}
    )


def wildcard_prefix(address, wildcard):
    value = int(IPv4Address(ip(wildcard, family=4)))
    if value & (value + 1):
        raise ConfigError("Unrepresentable non-contiguous OSPF wildcard")
    length = 32 - value.bit_length()
    return ip(f"{address}/{length}", "network", 4)


def passive(process, name, enabled):
    if name == "default":
        insert(process, "passive-default", enabled)
    else:
        process.setdefault("passive-interface", []).append({"name": name, "passive": enabled})


def lfa_command(process, line):
    match = re.fullmatch(
        r"fast-reroute per-prefix (enable|remote-lfa)(?: area (\S+))? (prefix-priority (high|low)|tunnel mpls-ldp)",
        line,
    )
    if not match or (match[1] == "enable") != (match[4] is not None):
        return False
    row = process.setdefault("ios-lfa", {})
    if match[2]:
        number = area(match[2])
        areas = row.setdefault("ios-lfa-area", [])
        row = next((r for r in areas if r["area-id"] == number), None)
        if row is None:
            row = {"area-id": number}
            areas.append(row)
    if match[4]:
        insert(row, "prefix-priority", match[4])
    else:
        insert(row, "remote-tunnel", "mpls-ldp")
    return True


def lfa_lines(platform, cfg):
    if platform not in {"ios", "iosxe"}:
        raise ConfigError("OSPF LFA requires IOS or autonomous IOS XE")
    for row in [cfg, *cfg.get("ios-lfa-area", [])]:
        scope = f" area {row['area-id']}" if "area-id" in row else ""
        if "prefix-priority" in row:
            yield f" fast-reroute per-prefix enable{scope} prefix-priority {row['prefix-priority']}"
        if "remote-tunnel" in row:
            yield f" fast-reroute per-prefix remote-lfa{scope} tunnel {row['remote-tunnel']}"


def interface_option(platform, cfg, line):
    platforms = IOS | {"nxos", "eos"}
    if platform not in platforms:
        return False
    if platform == "nxos" and line in {"ip ospf passive-interface", "no ip ospf passive-interface"}:
        insert(cfg, "nxos-ospf-passive", not line.startswith("no "))
        return True
    if platform == "nxos":
        match = re.fullmatch(r"ip ospf (hello-interval|dead-interval) ([1-9][0-9]{0,4})", line)
        if match:
            insert(cfg.setdefault("nxos-ospf-timers", {}), match[1], int(match[2]))
            return True
    match = re.fullmatch(r"ip ospf cost ([1-9][0-9]{0,4})", line)
    if match:
        cost = int(match[1])
        if cost > 65535:
            raise ConfigError("OSPF interface cost must be between 1 and 65535")
        insert(cfg.setdefault("ospfv2-controls", {}), "cost", cost)
        return True
    if line == "ip ospf network point-to-point":
        insert(cfg.setdefault("ospfv2-controls", {}), "point-to-point", True)
        return True
    return False


def interface_control_lines(platform, cfg):
    controls = cfg.get("ospfv2-controls", {})
    if not controls:
        return []
    if platform not in IOS | {"nxos", "eos"}:
        raise ConfigError("OSPFv2 interface controls require IOS, IOS XE, NX-OS, or EOS")
    if set(controls) - {"cost", "point-to-point"}:
        raise ConfigError("Unknown OSPFv2 interface control")
    lines = []
    if "cost" in controls:
        cost = controls["cost"]
        if type(cost) is not int or not 1 <= cost <= 65535:
            raise ConfigError("OSPF interface cost must be between 1 and 65535")
        lines.append(f" ip ospf cost {cost}")
    if "point-to-point" in controls:
        if controls["point-to-point"] is not True:
            raise ConfigError("Invalid OSPF point-to-point control")
        lines.append(" ip ospf network point-to-point")
    return lines


def timer_lines(cfg):
    for field in ("hello-interval", "dead-interval", "cost"):
        if field in cfg:
            yield f"{field} {cfg[field]}"


def convergence(platform, process, line):
    if platform == "iosxe" and (
        m := re.fullmatch(
            r"distribute link-state(?: instance-id ([0-9]{1,10}))?(?: throttle ([0-9]{1,4}))?", line
        )
    ):
        if "iosxe-bgp-ls" in process:
            raise ConfigError("Duplicate OSPF link-state distribution")
        values = {}
        if m[1] is not None:
            values["instance-id"] = int(m[1])
        if m[2] is not None:
            values["throttle"] = int(m[2])
        process["iosxe-bgp-ls"] = values
        return True
    if platform in {"ios", "iosxe"} and (
        m := re.fullmatch(
            r"area (\S+) (?:(nssa|stub)( no-redistribution)?( no-summary)?|default-cost (0|[1-9][0-9]{0,7}))",
            line,
        )
    ):
        number = area(m[1])
        rows = process.setdefault("ios-ospf-area", [])
        row = next((r for r in rows if r["area-id"] == number), None)
        if row is None:
            row = {"area-id": number}
            rows.append(row)
        if m[5]:
            insert(row, "default-cost", int(m[5]))
            return True
        insert(row, "kind", m[2])
        if m[3]:
            row["no-redistribution"] = True
        if m[4]:
            row["no-summary"] = True
        return True
    if platform == "nxos":
        if line in {"passive-interface default", "no passive-interface default"}:
            passive(process, "default", not line.startswith("no "))
            return True
        if m := re.fullmatch(r"area (\S+) filter-list route-map (\S+) (in|out)", line):
            process.setdefault("nxos-ospf-area-filter", []).append(
                {"area-id": area(m[1]), "direction": m[3], "route-map": m[2]}
            )
            return True
    if platform == "iosxe_sdwan" and (
        m := re.fullmatch(
            r"area (\S+) range ([0-9.]+) ([0-9]+\.[0-9]+\.[0-9]+\.[0-9]+)(?: (advertise|not-advertise)| cost (0|[1-9][0-9]{0,7}))?",
            line,
        )
    ):
        row = {"area-id": area(m[1]), "prefix": ip(f"{m[2]}/{m[3]}", "network", 4)}
        if m[4]:
            row["advertise"] = m[4] == "advertise"
        if m[5]:
            row["cost"] = int(m[5])
        process.setdefault("sdwan-ospf-range", []).append(row)
        return True
    if platform == "iosxe_sdwan" and (
        m := re.fullmatch(r"max-metric router-lsa on-startup ([1-9][0-9]{0,4})", line)
    ):
        insert(process, "sdwan-max-metric-on-startup", int(m[1]))
        return True
    if platform == "iosxr" and (
        m := re.fullmatch(
            r"timers throttle spf ([1-9][0-9]{0,5}) ([1-9][0-9]{0,5}) ([1-9][0-9]{0,5})", line
        )
    ):
        insert(
            process,
            "iosxr-spf-throttle",
            {"start": int(m[1]), "hold": int(m[2]), "max-wait": int(m[3])},
        )
        return True
    if platform == "iosxe" and (
        m := re.fullmatch(
            r"timers throttle spf ([1-9][0-9]{0,5}) ([1-9][0-9]{0,5}) ([1-9][0-9]{0,5})", line
        )
    ):
        insert(
            process,
            "iosxe-spf-throttle",
            {"start": int(m[1]), "hold": int(m[2]), "max-wait": int(m[3])},
        )
        return True
    return False


def convergence_lines(platform, process):
    if "iosxe-bgp-ls" in process:
        if platform != "iosxe":
            raise ConfigError("OSPF BGP-LS distribution requires autonomous IOS XE")
        cfg = process["iosxe-bgp-ls"]
        suffix = "".join(f" {key} {cfg[key]}" for key in ("instance-id", "throttle") if key in cfg)
        yield " distribute link-state" + suffix
    for row in process.get("ios-ospf-area", []):
        if platform not in {"ios", "iosxe"}:
            raise ConfigError("Stub or NSSA options require IOS or autonomous IOS XE")
        flags = "".join(" " + key for key in ("no-redistribution", "no-summary") if row.get(key))
        yield f" area {row['area-id']} {row['kind']}{flags}"
        if "default-cost" in row:
            yield f" area {row['area-id']} default-cost {row['default-cost']}"
    for row in process.get("nxos-ospf-area-filter", []):
        if platform != "nxos":
            raise ConfigError("Nexus area route-map filters require NX-OS")
        yield f" area {IPv4Address(row['area-id'])} filter-list route-map {row['route-map']} {row['direction']}"
    for row in process.get("sdwan-ospf-range", []):
        if platform != "iosxe_sdwan":
            raise ConfigError("Manager area ranges require managed XE")
        prefix = IPv4Network(row["prefix"])
        suffix = ""
        if "advertise" in row:
            suffix = " advertise" if row["advertise"] else " not-advertise"
        elif "cost" in row:
            suffix = f" cost {row['cost']}"
        yield f" area {row['area-id']} range {prefix.network_address} {prefix.netmask}{suffix}"
    if "sdwan-max-metric-on-startup" in process:
        if platform != "iosxe_sdwan":
            raise ConfigError("Startup metric profile requires managed XE")
        yield f" max-metric router-lsa on-startup {process['sdwan-max-metric-on-startup']}"
    if timers := process.get("iosxr-spf-throttle"):
        if platform != "iosxr":
            raise ConfigError("SPF scheduler profile requires IOS XR")
        yield f" timers throttle spf {timers['start']} {timers['hold']} {timers['max-wait']}"
    if timers := process.get("iosxe-spf-throttle"):
        if platform != "iosxe":
            raise ConfigError("SPF scheduler profile requires autonomous IOS XE")
        yield f" timers throttle spf {timers['start']} {timers['hold']} {timers['max-wait']}"
    for row in process.get("vyos-ospf-interface", []):
        if platform != "vyos":
            raise ConfigError("VyOS interface settings require VyOS")
        if "area" in row:
            yield f"set protocols ospf interface {row['name']} area {row['area']}"
        if row.get("point-to-point"):
            yield f"set protocols ospf interface {row['name']} network point-to-point"
        for setting in timer_lines(row):
            yield f"set protocols ospf interface {row['name']} {setting}"


def cli(platform, processes, statement):
    head, *tail = (*statement.parents, statement.command)
    match = re.fullmatch(r"router ospf (\S+)(?: vrf (\S+))?", head)
    if not match or (match[2] and platform not in IOS | {"eos"}):
        return False
    name = process_name(platform, match[1])
    if not tail and name in processes and processes[name].get("vrf") != match[2]:
        raise ConfigError("Conflicting OSPF process scope")
    process = processes.setdefault(name, {"id": name})
    if not tail:
        if match[2]:
            process["vrf"] = match[2]
        return True
    if len(tail) == 1 and tail[0].startswith("max-lsa"):
        if platform != "eos":
            raise ConfigError("OSPF max-lsa syntax requires EOS")
        eos_max_lsa(process, tail[0])
        return True
    if path_limit(platform, process, tail):
        return True
    if len(tail) == 1:
        if convergence(platform, process, tail[0]):
            return True
        if redistribution.consume(platform, process, tail[0]):
            return True
        if platform == "iosxr" and (
            m := re.fullmatch(r"mpls traffic-eng router-id ([0-9.]+)", tail[0])
        ):
            insert(process, "iosxr-mpls-te-router-id", ip(m[1], family=4))
            return True
        if platform == "iosxe" and (m := re.fullmatch(r"maximum-paths ([1-9]|1[0-6])", tail[0])):
            insert(process, "iosxe-maximum-paths", int(m[1]))
            return True
        if platform == "iosxe" and tail[0] == "segment-routing mpls":
            insert(process, "iosxe-sr-mpls", True)
            return True
        if platform in {"ios", "iosxe"} and lfa_command(process, tail[0]):
            return True
        if m := re.fullmatch(r"router-id (\S+)", tail[0]):
            insert(process, "router-id", ip(m[1], family=4))
            return True
        if platform in IOS | {"eos"} and (
            m := re.fullmatch(r"(no )?passive-interface (\S+)", tail[0])
        ):
            passive(process, m[2], not m[1])
            return True
        if platform in IOS and (m := re.fullmatch(r"network (\S+) (\S+) area (\S+)", tail[0])):
            network(process, wildcard_prefix(m[1], m[2]), m[3])
            return True
    if platform != "iosxr" or not (a := re.fullmatch(r"area (\S+)", tail[0])):
        return False
    area_id = area(a[1])
    if len(tail) == 1:
        process.setdefault("area", []).append({"id": area_id})
        return True
    if not (m := re.fullmatch(r"interface (\S+)", tail[1])):
        return False
    block = process["area"][-1]
    if len(tail) == 2:
        block.setdefault("area-interface", []).append({"name": m[1]})
        return True
    if len(tail) == 3:
        link = block["area-interface"][-1]
        if option := re.fullmatch(r"cost ([0-9]{1,5})", tail[2]):
            insert(link, "cost", int(option[1]))
            return True
        if tail[2] == "network point-to-point":
            insert(link, "point-to-point", True)
            return True
    return False


def attachment(platform, line):
    patterns = {
        "eos": r"ip ospf area (\S+)",
        "nxos": r"ip router ospf (\S+) area (\S+)",
    }
    pattern = patterns.get(platform)
    if platform in IOS:
        pattern = r"ip ospf (\S+) area (\S+)"
    if pattern and (match := re.fullmatch(pattern, line)):
        if platform == "eos":
            return {"area": area(match[1])}
        return {"process": process_name(platform, match[1]), "area": area(match[2])}
    return None


def _vyos_link(process, name):
    rows = process.setdefault("vyos-ospf-interface", [])
    for row in rows:
        if row["name"] == name:
            return row
    row = {"name": name}
    rows.append(row)
    return row


def vyos(processes, fields):
    process = processes.setdefault("default", {"id": "default"})
    if fields and fields[0] == "redistribute":
        if any(not field or len(field.split()) != 1 or field != field.strip() for field in fields):
            return False
        return redistribution.consume("vyos", process, " ".join(fields))
    match fields:
        case ("maximum-paths", value) if re.fullmatch(r"[1-9][0-9]{0,2}", value):
            return path_limit("vyos", process, ["maximum-paths " + value])
        case ("parameters", "router-id", address):
            insert(process, "router-id", ip(address, family=4))
        case ("area", area_id, "network", prefix):
            network(process, prefix, area_id)
        case ("interface", name, "area", area_id):
            insert(_vyos_link(process, name), "area", area(area_id))
        case ("interface", name, "network", "point-to-point"):
            insert(_vyos_link(process, name), "point-to-point", True)
        case ("passive-interface", "default"):
            passive(process, "default", True)
        case ("interface", name, "passive", "disable"):
            passive(process, name, False)
        case ("interface", name, "hello-interval" | "dead-interval" | "cost" as field, value):
            if not re.fullmatch(r"[1-9][0-9]{0,4}", value):
                raise ConfigError("Expected a positive OSPF timer or cost")
            insert(_vyos_link(process, name), field, int(value))
        case _:
            return False
    return True


def interface_line(platform, cfg):
    zone = cfg["area"]
    if platform == "eos" and "process" not in cfg:
        return f" ip ospf area {IPv4Address(zone)}"
    if "process" in cfg:
        if platform in IOS:
            return f" ip ospf {cfg['process']} area {zone}"
        if platform == "nxos":
            return f" ip router ospf {cfg['process']} area {IPv4Address(zone)}"
    raise ConfigError("Target has different OSPF interface participation semantics")


def settings(platform, processes, *, xr_repairs=()):
    lines = []
    vy = platform == "vyos"
    for process in processes:
        if vy and process["id"] != "default":
            raise ConfigError("VyOS needs a default OSPF process")
        if not vy:
            name = process_name(platform, process["id"])
            suffix = " vrf " + process["vrf"] if "vrf" in process else ""
            lines.append(f"router ospf {name}{suffix}")
        if addr := process.get("router-id"):
            lines.append(
                ("set protocols ospf parameters router-id " if vy else " router-id ") + addr
            )
        if "path-limit" in process:
            lines.append(path_line(platform, process))
        if "eos-max-lsa" in process:
            lines.append(eos_max_lsa_line(platform, process))
        if "iosxe-maximum-paths" in process:
            if platform != "iosxe":
                raise ConfigError("This OSPF path limit requires autonomous IOS XE")
            lines.append(f" maximum-paths {process['iosxe-maximum-paths']}")
        if te_id := process.get("iosxr-mpls-te-router-id"):
            if platform != "iosxr":
                raise ConfigError("MPLS TE router ID requires IOS XR OSPF")
            lines.append(" mpls traffic-eng router-id " + te_id)
        if "passive-default" in process:
            if vy:
                if not process["passive-default"]:
                    raise ConfigError("No explicit VyOS passive default disable mapping")
                lines.append("set protocols ospf passive-interface default")
            else:
                lines.append(
                    " passive-interface default"
                    if process["passive-default"]
                    else " no passive-interface default"
                )
        for row in process.get("passive-interface", []):
            if vy:
                if row["passive"]:
                    raise ConfigError("No explicit VyOS passive enable mapping")
                lines.append(f"set protocols ospf interface {row['name']} passive disable")
            else:
                prefix = " " if row["passive"] else " no "
                lines.append(prefix + "passive-interface " + row["name"])
        for row in process.get("network-match", []):
            if vy:
                lines.append(f"set protocols ospf area {row['area']} network {row['prefix']}")
            elif platform in IOS:
                prefix = IPv4Network(row["prefix"])
                lines.append(
                    f" network {prefix.network_address} {prefix.hostmask} area {row['area']}"
                )
            else:
                raise ConfigError("Target requires different OSPF selection syntax")
        lines.extend(convergence_lines(platform, process))
        lines.extend(redistribution.lines(platform, process))
        if "iosxe-sr-mpls" in process:
            if platform != "iosxe" or process["iosxe-sr-mpls"] is not True:
                raise ConfigError("OSPF segment routing requires autonomous IOS XE")
            lines.append(" segment-routing mpls")
        if "ios-lfa" in process:
            lines.extend(lfa_lines(platform, process["ios-lfa"]))
        for block in process.get("area", []):
            if platform != "iosxr":
                raise ConfigError("Explicit area-interface hierarchy requires IOS XR")
            lines.append(f" area {block['id']}")
            for link in block.get("area-interface", []):
                lines.append(f"  interface {link['name']}")
                if (process["id"], block["id"], link["name"]) in xr_repairs:
                    lines.append("   fast-reroute per-link enable")
                if "cost" in link:
                    lines.append(f"   cost {link['cost']}")
                if link.get("point-to-point"):
                    lines.append("   network point-to-point")
                lines.append("  !")
            lines.append(" !")
        for row in process.get("ospf-path-vrf", []):
            if platform not in {"nxos", "iosxr"}:
                raise ConfigError("Nested OSPF VRFs require NX-OS or IOS XR")
            lines.append(" vrf " + row["name"])
            if "router-id" in row:
                lines.append("  router-id " + row["router-id"])
            lines.append(" " + path_line(platform, row))
            lines.append(" !")
        if not vy:
            lines.append("!")
    return lines
