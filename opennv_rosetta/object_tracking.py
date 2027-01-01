"""Cisco tracked links and lists. A configuration does not establish operational state."""

import re
from graphlib import CycleError, TopologicalSorter

from .model import ConfigError, ip

MANAGED = "iosxe_sdwan"
IOS = {"ios", "iosxe"}
LISTS = IOS | {MANAGED}
INTERFACES = LISTS | {"nxos"}
_ID = r"([1-9][0-9]{0,2}|1000)"
_VALUE = r"(0|[1-9][0-9]{0,2})"
_INTERFACE = re.compile(
    rf"track {_ID} interface ([^\s]+)(?: ([0-9]+(?:/[0-9]+)*(?:\.[0-9]+)?))? "
    r"(ip routing|ipv6 routing|line-protocol)"
)
_LIST = re.compile(rf"track {_ID} list (boolean (?:and|or)|threshold (?:weight|percentage))")
_ROUTE = re.compile(
    rf"track {_ID} (ip|ipv6) route ([0-9a-fA-F:.]+/[0-9]{{1,3}}) (reachability|metric threshold)"
)
_METRIC = re.compile(rf"threshold metric (up|down) {_VALUE}(?: (up|down) {_VALUE})?")
_VRF = re.compile(r"[A-Za-z0-9_.:-]{1,32}")
_SERVICE = re.compile(rf"track {_ID} service global")
_MEMBER = re.compile(rf"object {_ID}(?:( not)| weight {_VALUE})?")
_THRESHOLD = re.compile(rf"threshold (weight|percentage) up {_VALUE}(?: down {_VALUE})?")
_DELAY = re.compile(rf"delay (up|down) {_VALUE}(?: (up|down) {_VALUE})?")
_TIMERS = {"delay-up", "delay-down"}


def _require(ok):
    if not ok:
        raise ConfigError("Invalid or conflicting tracked object or list")


def _put(row, key, value):
    _require(key not in row)
    row[key] = value


def delay(row, line):
    match = _DELAY.fullmatch(line)
    _require(match and not _TIMERS.intersection(row))
    for direction, value in (match.groups()[:2], match.groups()[2:]):
        if direction:
            _require(int(value) <= 180)
            _put(row, "delay-" + direction, int(value))


def consume(platform, system, stmt):
    if platform not in INTERFACES or len(stmt.parents) > 1:
        return False
    head = stmt.parents[0] if stmt.parents else stmt.command
    if not head.startswith("track "):
        return False
    if interface := _INTERFACE.fullmatch(head):
        name = interface[2]
        if interface[3]:
            _require(platform in LISTS and re.fullmatch(r"[A-Za-z][-A-Za-z]*", name))
            name += interface[3]
        mode = interface[4].replace(" ", "-")
        _require(mode != "ipv6-routing" or platform in LISTS)
        key = "interface-track"
        row = {"id": int(interface[1]), "interface": name, "mode": mode}
    elif platform in IOS and (route := _ROUTE.fullmatch(head)):
        key = "route-track"
        row = {
            "id": int(route[1]),
            "profile": platform,
            "prefix": ip(route[3], "network", 4 if route[2] == "ip" else 6),
            "mode": route[4].replace(" ", "-"),
        }
    elif platform in LISTS and (group := _LIST.fullmatch(head)):
        key = "track-list"
        row = {
            "id": int(group[1]),
            "profile": platform,
            "mode": group[2].split()[1],
            "track-member": [],
        }
    elif platform == MANAGED and (service := _SERVICE.fullmatch(head)) and not stmt.parents:
        system.setdefault("service-track", []).append(int(service[1]))
        return True
    else:
        return False
    if not stmt.parents:
        system.setdefault(key, []).append(row)
        return True
    # A nested command belongs only to the immediately enclosing tracking stanza.
    rows = system.get(key)
    _require(rows and rows[-1]["id"] == row["id"])
    item = rows[-1]
    line = stmt.command
    if platform in IOS and line.startswith("delay "):
        delay(item, line)
    elif key == "interface-track":
        _require(platform in IOS and line == "carrier-delay")
        _put(item, "carrier-delay", True)
    elif key == "route-track":
        family = "ipv6" if ":" in item["prefix"] else "ip"
        if line.startswith(family + " vrf "):
            _put(item, "vrf", line.removeprefix(family + " vrf "))
        elif metric := _METRIC.fullmatch(line):
            _require(item["mode"] == "metric-threshold")
            for d, value in (metric.groups()[:2], metric.groups()[2:]):
                if d:
                    _put(item, "metric-" + d, int(value))
        else:
            raise ConfigError("Unexpected route tracking command")
    elif member := _MEMBER.fullmatch(line):
        entry = {"id": int(member[1])}
        if member[2]:
            entry["negate"] = True
        if member[3]:
            entry["weight"] = int(member[3])
        item["track-member"].append(entry)
    elif threshold := _THRESHOLD.fullmatch(line):
        _require(threshold[1] == item["mode"])
        _put(item, "up", int(threshold[2]))
        if threshold[3]:
            _put(item, "down", int(threshold[3]))
    else:
        raise ConfigError("Unsupported tracking list command")
    return True


def ordered(system):
    """Visit dependent lists after their declared members, even for forward references."""
    groups = {r["id"]: r for r in system.get("track-list", [])}
    if not groups:
        return []
    graph = {
        n: [m["id"] for m in row["track-member"] if m["id"] in groups] for n, row in groups.items()
    }
    try:
        return [groups[n] for n in TopologicalSorter(graph).static_order()]
    except CycleError:
        raise ConfigError("Circular tracking list reference") from None


def validate(device):
    system = device.get("system", {}).get("config", {})
    promotions = [
        g
        for port in device.get("interfaces", {}).get("interface", [])
        for g in port["config"].get("gateway-group", [])
        if "tloc-preference-increase" in g
    ]
    if len(promotions) > 1:
        raise ConfigError("TLOC preference can be increased by only one VRRP group")
    probes = device.get("active-probes", {})
    ids = [row["id"] for row in probes.get("track", [])]
    ids.extend(row["id"] for row in system.get("interface-track", []))
    routes = system.get("route-track", [])
    ids.extend(r["id"] for r in routes)
    ids.extend(system.get("service-track", []))
    lists = ordered(system)
    ids.extend(row["id"] for row in lists)
    if len(ids) != len(set(ids)):
        raise ConfigError("A tracking object cannot have multiple sources")
    profiles = {row["profile"] for row in lists + routes}
    for route in routes:
        _require(route["prefix"] == ip(route["prefix"], "network"))
        if "vrf" in route:
            _require(_VRF.fullmatch(route["vrf"]))
        if {"metric-up", "metric-down"} & route.keys():
            _require(route["mode"] == "metric-threshold")
            _require(route.get("metric-up", -1) < route.get("metric-down", 256))
    if system.get("service-track"):
        profiles.add(MANAGED)
    if probes.get("track"):
        profiles.add(probes["profile"])
    _require(len(profiles) <= 1)
    if MANAGED in profiles:
        _require(
            not any(
                (_TIMERS | {"carrier-delay"}) & r.keys() for r in system.get("interface-track", [])
            )
        )
    for row in lists:
        mode = row["mode"]
        members = row["track-member"]
        if row["profile"] == MANAGED:
            _require(len(members) <= 16 and not _TIMERS.intersection(row))
        for member in members:
            _require("negate" not in member or mode in {"and", "or"})
            _require("weight" not in member or mode == "weight")
        if "up" in row:
            _require(mode in {"weight", "percentage"})
            _require(row["up"] <= (100 if mode == "percentage" else 255))
        if "down" in row:
            _require("up" in row and row["down"] < row["up"])


def require_profile(platform, system):
    if system.get("interface-track"):
        _require(platform in INTERFACES)
    if system.get("service-track"):
        _require(platform == MANAGED)
    for row in system.get("interface-track", []):
        if row["mode"] == "ipv6-routing":
            _require(platform in LISTS)
        if (_TIMERS | {"carrier-delay"}) & row.keys():
            _require(platform in IOS)
    for key in ("route-track", "track-list"):
        for row in system.get(key, []):
            _require(platform == row["profile"])


def delay_lines(row):
    values = [f"{d} {row['delay-' + d]}" for d in ("down", "up") if "delay-" + d in row]
    if values:
        yield " delay " + " ".join(values)


def lines(system):
    for row in system.get("interface-track", []):
        mode = row["mode"].replace("-routing", " routing")
        yield f"track {row['id']} interface {row['interface']} {mode}"
        if row.get("carrier-delay"):
            yield " carrier-delay"
        yield from delay_lines(row)
    for row in system.get("route-track", []):
        family = "ipv6" if ":" in row["prefix"] else "ip"
        mode = row["mode"].replace("-", " ")
        yield f"track {row['id']} {family} route {row['prefix']} {mode}"
        if "vrf" in row:
            yield f" {family} vrf {row['vrf']}"
        metrics = [f"{d} {row['metric-' + d]}" for d in ("up", "down") if "metric-" + d in row]
        if metrics:
            yield " threshold metric " + " ".join(metrics)
        yield from delay_lines(row)
    for number in system.get("service-track", []):
        yield f"track {number} service global"
    for row in ordered(system):
        kind = "boolean" if row["mode"] in {"and", "or"} else "threshold"
        yield f"track {row['id']} list {kind} {row['mode']}"
        for member in row["track-member"]:
            extra = " not" if member.get("negate") else ""
            if "weight" in member:
                extra = f" weight {member['weight']}"
            yield f" object {member['id']}{extra}"
        if "up" in row:
            down = f" down {row['down']}" if "down" in row else ""
            yield f" threshold {row['mode']} up {row['up']}{down}"
        yield from delay_lines(row)
