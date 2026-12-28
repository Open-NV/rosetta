"""Selected OSPFv2 process, participation, network and area settings."""

import re
from ipaddress import IPv4Address, IPv4Network

from . import redistribution
from .model import ConfigError, ip

IOS = {"ios", "iosxe", "iosxe_sdwan"}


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
    if platform != "ios":
        raise ConfigError("Classic OSPF LFA requires IOS")
    for row in [cfg, *cfg.get("ios-lfa-area", [])]:
        scope = f" area {row['area-id']}" if "area-id" in row else ""
        if "prefix-priority" in row:
            yield f" fast-reroute per-prefix enable{scope} prefix-priority {row['prefix-priority']}"
        if "remote-tunnel" in row:
            yield f" fast-reroute per-prefix remote-lfa{scope} tunnel {row['remote-tunnel']}"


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
    if len(tail) == 1:
        if redistribution.consume(platform, process, tail[0]):
            return True
        if platform == "iosxr" and (
            m := re.fullmatch(r"mpls traffic-eng router-id ([0-9.]+)", tail[0])
        ):
            insert(process, "iosxr-mpls-te-router-id", ip(m[1], family=4))
            return True
        if platform == "ios" and lfa_command(process, tail[0]):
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


def vyos(processes, fields):
    process = processes.setdefault("default", {"id": "default"})
    if fields and fields[0] == "redistribute":
        if any(not field or len(field.split()) != 1 or field != field.strip() for field in fields):
            return False
        return redistribution.consume("vyos", process, " ".join(fields))
    match fields:
        case ("parameters", "router-id", address):
            insert(process, "router-id", ip(address, family=4))
        case ("area", area_id, "network", prefix):
            network(process, prefix, area_id)
        case ("passive-interface", "default"):
            passive(process, "default", True)
        case ("interface", name, "passive", "disable"):
            passive(process, name, False)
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


def settings(platform, processes):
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
        lines.extend(redistribution.lines(platform, process))
        if "ios-lfa" in process:
            lines.extend(lfa_lines(platform, process["ios-lfa"]))
        for block in process.get("area", []):
            if platform != "iosxr":
                raise ConfigError("Explicit area-interface hierarchy requires IOS XR")
            lines.append(f" area {block['id']}")
            for link in block.get("area-interface", []):
                lines.append(f"  interface {link['name']}")
                if "cost" in link:
                    lines.append(f"   cost {link['cost']}")
                if link.get("point-to-point"):
                    lines.append("   network point-to-point")
                lines.append("  !")
            lines.append(" !")
        if not vy:
            lines.append("!")
    return lines
