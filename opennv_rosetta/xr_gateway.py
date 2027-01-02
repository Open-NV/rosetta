"""IOS XR first-hop hierarchy. The transaction reader owns commit boundaries."""

import re
from ipaddress import ip_address

from .fhrp import put, unicast
from .model import ConfigError, ip
from .policy import decimal
from .xr_interfaces import normalize_name

PORT = r"(?:GigabitEthernet|TenGigE|HundredGigE) ?[0-9]+(?:/[0-9]+){3}(?:\.[0-9]+)?|Bundle-Ether ?[0-9]+(?:\.[0-9]+)?"
ROOTS = {"router hsrp", "router vrrp"}


def command(rows, statement, has_child):
    path = statement.parents + (statement.command,)
    if path[0] not in ROOTS:
        return False
    if len(path) == 1:
        return has_child
    proto = path[0][7:]
    port = re.fullmatch(r"interface (" + PORT + r")", path[1])
    if not port:
        return False
    if len(path) == 2:
        return has_child
    if proto == "hsrp":
        af = re.fullmatch(r"address-family ipv([46])", path[2])
        if not af:
            return False
        if len(path) == 3:
            return has_child
        if not (m := re.fullmatch(r"hsrp ([0-9]+)(?: version (2))?", path[3])):
            return False
        version = af[1]
        number, explicit = m.groups()
        depth = 4
    else:
        af = re.fullmatch(r"address-family ipv([46])", path[2])
        combined = re.fullmatch(
            r"address-family ipv([46]) vrrp ([0-9]+)(?: version ([23]))?", path[2]
        )
        if af:
            version = af[1]
            if len(path) == 3:
                return has_child
            m = re.fullmatch(r"vrrp ([0-9]+)(?: version ([23]))?", path[3])
            if not m:
                return False
            number, explicit = m.groups()
            depth = 4
        elif combined:
            version, number, explicit = combined.groups()
            depth = 3
        else:
            return False
    device = normalize_name(port[1])
    n = decimal(number, 4095)
    key = (proto, device, "ipv" + version, n)
    if len(path) == depth:
        if not has_child or key in rows:
            raise ConfigError("Empty or duplicated XR gateway context")
        row = {"protocol": proto, "interface": device, "family": key[2], "group-id": n}
        if explicit:
            row["version"] = int(explicit)
        rows[key] = row
        return True
    if len(path) != depth + 1 or has_child or key not in rows:
        return False
    row = rows[key]
    line = statement.command
    if version == "4" and (m := re.fullmatch(r"address (\S+)", line)):
        put(row, "address", ip(m[1], family=4))
    elif version == "6" and line == "address linklocal autoconfig":
        put(row, "linklocal-autoconfig", True)
    elif proto == "hsrp" and version == "6" and (m := re.fullmatch(r"address global (\S+)", line)):
        put(row, "address", ip(m[1], family=6))
    elif m := re.fullmatch(r"priority ([0-9]+)", line):
        put(row, "priority", decimal(m[1], 255))
    elif m := re.fullmatch(r"preempt delay ([0-9]+)", line):
        put(row, "preempt-delay", decimal(m[1], 3600))
    elif proto == "vrrp" and (m := re.fullmatch(r"timer ([0-9]+)", line)):
        put(row, "advertisement-seconds", decimal(m[1], 255))
    elif m := re.fullmatch(
        ("track interface " if proto == "vrrp" else "track ") + f"({PORT}) ([0-9]+)", line
    ):
        track = {"interface": normalize_name(m[1]), "decrement": decimal(m[2], 255)}
        tracks = row.setdefault("xr-track", [])
        if any(item["interface"] == track["interface"] for item in tracks):
            raise ConfigError("Duplicate XR gateway tracking interface")
        tracks.append(track)
    else:
        return False
    return True


def validate(rows):
    for row in rows:
        is_hsrp = row["protocol"] == "hsrp"
        ipv6 = row["family"] == "ipv6"
        n = row["group-id"]
        if (
            not re.fullmatch(PORT, row["interface"])
            or normalize_name(row["interface"]) != row["interface"]
        ):
            raise ConfigError("Unsupported XR gateway interface")
        if "version" in row and (ipv6 or (is_hsrp and row["version"] != 2)):
            raise ConfigError("Unexpected explicit XR version")
        if is_hsrp:
            if not ipv6 and "version" not in row and n > 255 or "advertisement-seconds" in row:
                raise ConfigError("Invalid XR HSRP setting")
        elif not 1 <= n <= 255 or not 1 <= row.get("priority", 100) <= 254:
            raise ConfigError("Invalid XR VRRP group or priority")
        if ipv6:
            if not row.get("linklocal-autoconfig") or ("address" in row and not is_hsrp):
                raise ConfigError("Unsupported virtual IPv6 address form")
        elif "linklocal-autoconfig" in row or "address" not in row:
            raise ConfigError("Missing virtual IPv4 address")
        if "address" in row:
            unicast(row["address"], 6 if ipv6 else 4)
            if ipv6 and ip_address(row["address"]).is_link_local:
                raise ConfigError("Expected a global IPv6 virtual address")
        seen_tracks = set()
        for track in row.get("xr-track", []):
            if (
                not re.fullmatch(PORT, track["interface"])
                or normalize_name(track["interface"]) != track["interface"]
                or track["interface"] in seen_tracks
                or not 1 <= track["decrement"] <= 255
            ):
                raise ConfigError("Unsupported XR tracked interface")
            seen_tracks.add(track["interface"])


def lines(platform, rows):
    if rows and platform != "iosxr":
        raise ConfigError("XR router gateway context requires IOS XR")
    result = []
    for row in rows:
        proto = row["protocol"]
        af = row["family"]
        hsrp = proto == "hsrp"
        version = f" version {row['version']}" if "version" in row else ""
        group = f"{proto} {row['group-id']}{version}"
        result.extend([f"router {proto}", " interface " + row["interface"]])
        result.extend([f"  address-family {af}", "   " + group])
        lead = "    "
        if row.get("linklocal-autoconfig"):
            result.append(lead + "address linklocal autoconfig")
        if "address" in row:
            result.append(
                lead + ("address global " if af == "ipv6" else "address ") + row["address"]
            )
        for key, prefix in (
            ("priority", "priority"),
            ("preempt-delay", "preempt delay"),
            ("advertisement-seconds", "timer"),
        ):
            if key in row:
                result.append(lead + prefix + " " + str(row[key]))
        for track in row.get("xr-track", []):
            result.append(
                lead
                + ("track " if hsrp else "track interface ")
                + track["interface"]
                + " "
                + str(track["decrement"])
            )
        result.append("!")
    return result
