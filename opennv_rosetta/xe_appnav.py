"""Autonomous IOS XE AppNav-XE service insertion on Ethernet WAN ports."""

import re
from ipaddress import ip_address, ip_interface

from .ios_te import ETHERNET
from .model import ConfigError, ip, text_value

PROFILES = {"iosxe"}
_GROUP = re.compile(r"service-insertion (appnav-controller-group|service-node-group) (\S+)")
_CLASS = re.compile(r"class-map type appnav(?: (match-all|match-any))? (\S+)")
_POLICY = re.compile(r"policy-map type appnav (\S+)")
_CONTEXT = re.compile(r"service-insertion service-context waas/([1-9][0-9]{0,9})")
_PROTOCOLS = {
    "citrix",
    "mapi",
    "ms-ad-rep",
    "ms-exch-nspi",
    "ms-frs",
    "ms-frsapi",
    "ms-rfr",
    "ms-sql",
    "msn-messenger",
    "netlogon",
}
_LOAD = {"ms-port-mapper", "cifs", "http", "ica", "mapi", "nfs", "ssl", "video"}
_PREFIXES = {
    "acl-number": "access-group",
    "acl-name": "access-group name",
    "protocol": "protocol",
    "peer": "peer",
}


def _require(ok):
    if not ok:
        raise ConfigError("Invalid or conflicting autonomous AppNav-XE setting")


def _put(row, key, value):
    _require(key not in row)
    row[key] = value


def _add(row, key, value):
    values = row.setdefault(key, [])
    _require(value not in values)
    values.append(value)


class Projection:
    def __init__(self, profile):
        _require(profile in PROFILES)
        self.config = {"profile": profile}
        self.sections = {}

    def _header(self, line):
        if line in ("service-insertion swap src-ip", "no service-insertion swap src-ip"):
            _put(self.config, "swap-source-ip", not line.startswith("no "))
            return True
        if match := _GROUP.fullmatch(line):
            controller = match[1] == "appnav-controller-group"
            role = "controller-group" if controller else "node-group"
            row = {"name": match[2]}
        elif match := _CLASS.fullmatch(line):
            role = "traffic-class"
            row = {"name": match[2]}
            if match[1]:
                row["match-mode"] = match[1]
        elif match := _POLICY.fullmatch(line):
            role, row = "traffic-policy", {"name": match[1]}
        elif match := _CONTEXT.fullmatch(line):
            role, row = "waas-context", {"id": int(match[1])}
        else:
            return False
        if role == "controller-group":
            _put(self.config, role, row)
        else:
            _add(self.config, role, row)
        _put(self.sections, (line,), (role, row))
        return True

    def consume(self, statement):
        parents, line = statement.parents, statement.command
        if not parents:
            return self._header(line)
        if len(parents) == 1 and parents[0].startswith("interface "):
            if line not in ("service-insertion waas", "no service-insertion waas"):
                return False
            name = parents[0].removeprefix("interface ")
            _add(
                self.config, "wan-interface", {"name": name, "enabled": not line.startswith("no ")}
            )
            return True
        if parents not in self.sections:
            return False
        role, row = self.sections[parents]
        if line.startswith("description ") and role not in {"rule", "waas-context"}:
            _put(row, "description", text_value(line[12:]))
        elif role == "controller-group" and line.startswith("appnav-controller "):
            _add(row, "controller-address", ip(line.split(" ", 1)[1], family=4))
        elif role == "controller-group" and (
            match := re.fullmatch(r"service-insertion acg-reload-delay ([1-9][0-9]{2})", line)
        ):
            _put(row, "reload-delay", int(match[1]))
        elif role == "node-group" and line.startswith("service-node "):
            _add(row, "node-address", ip(line.split(" ", 1)[1], family=4))
        elif role == "node-group" and line in ("node-discovery enable", "no node-discovery enable"):
            _put(row, "discovery-enabled", not line.startswith("no "))
        elif role == "traffic-class":
            for kind, prefix in _PREFIXES.items():
                if match := re.fullmatch(rf"match {prefix} (\S+)", line):
                    _add(row, "appnav-match", {"kind": kind, "value": match[1]})
                    return True
            raise ConfigError("Unsupported AppNav-XE class selector")
        elif role == "traffic-policy" and (match := re.fullmatch(r"class (\S+)", line)):
            rule = {"class-name": match[1]}
            _add(row, "rule", rule)
            _put(self.sections, parents + (line,), ("rule", rule))
        elif role == "rule":
            if match := re.fullmatch(r"distribute service-node-group (\S+)", line):
                _add(row, "distribute", match[1])
            elif match := re.fullmatch(r"monitor-load (\S+)", line):
                _put(row, "monitor-load", match[1])
            elif line == "pass-through":
                _put(row, "pass-through", True)
            else:
                raise ConfigError("Unsupported AppNav-XE class action")
        elif role == "waas-context":
            if match := re.fullmatch(r"(appnav-controller-group|service-policy) (\S+)", line):
                _put(row, match[1].removeprefix("appnav-"), match[2])
            elif match := re.fullmatch(r"service-node-group (\S+)", line):
                _add(row, "node-group", match[1])
            elif match := re.fullmatch(r"vrf name (\S+)", line):
                _add(row, "vrf-name", match[1])
            elif line in ("vrf global", "vrf default"):
                _add(row, "vrf-scope", line[4:])
            elif line in ("enable", "no enable"):
                _put(row, "enabled", line == "enable")
            else:
                raise ConfigError("Unsupported AppNav-XE service context option")
        else:
            raise ConfigError("Unsupported AppNav-XE subcommand")
        return True

    def data(self):
        return self.config if len(self.config) > 1 else None


def _address(value):
    address = ip_address(ip(value, family=4))
    _require(
        not (
            address.is_unspecified
            or address.is_multicast
            or address.is_reserved
            or address.is_loopback
        )
    )


def validate(data):
    _require(data["profile"] in PROFILES)
    controller = data.get("controller-group", {})
    for row in [
        controller,
        *data.get("node-group", []),
        *data.get("traffic-policy", []),
        *data.get("traffic-class", []),
    ]:
        if "description" in row:
            text_value(row["description"])
    for address in controller.get("controller-address", []):
        _address(address)
    nodes = set()
    for group in data.get("node-group", []):
        for address in group.get("node-address", []):
            _address(address)
            nodes.add(address)
    _require(len(nodes) <= 64)
    for item in data.get("traffic-class", []):
        for match in item["appnav-match"]:
            kind, value = match["kind"], match["value"]
            if kind == "acl-number":
                _require(re.fullmatch(r"[1-9][0-9]{0,3}", value) and int(value) <= 2699)
            elif kind == "protocol":
                _require(value.lower() in _PROTOCOLS)
            elif kind == "peer":
                _require(re.fullmatch(r"(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}", value))
    for policy in data.get("traffic-policy", []):
        for rule in policy["rule"]:
            if "monitor-load" in rule:
                _require(rule["monitor-load"].lower() in _LOAD)
    used = set()
    for context in data.get("waas-context", []):
        groups = set(context.get("node-group", []))
        _require(not used & groups)
        used.update(groups)
    for port in data.get("wan-interface", []):
        _require(ETHERNET.fullmatch(port["name"]))


def validate_device(device):
    ports = {row["name"] for row in device.get("interfaces", {}).get("interface", [])}
    _require(all(row["name"] in ports for row in device["xe-appnav"].get("wan-interface", [])))
    _require(not device.keys() & {"sd-wan", "managed-services", "managed-policy", "managed-sig"})


def references(device, vrfs, acl_definitions, ref):
    app = device["xe-appnav"]
    controller = app.get("controller-group", {})
    if controller:
        local = {
            str(ip_interface(prefix).ip)
            for port in device.get("interfaces", {}).get("interface", [])
            if not port["config"].get("vrf")
            for prefix in port["config"].get("address", [])
        }
        ref(
            "appnav-local-controller",
            1,
            len(local.intersection(controller["controller-address"])) == 1,
        )
    groups = {row["name"] for row in app.get("node-group", [])}
    classes = {row["name"] for row in app.get("traffic-class", [])}
    policies = {row["name"]: row for row in app.get("traffic-policy", [])}
    for index, item in enumerate(app.get("traffic-class", []), 1):
        for match in item["appnav-match"]:
            if match["kind"].startswith("acl-"):
                ref("appnav-class-acl", index, ("iosxe", "ipv4", match["value"]) in acl_definitions)
    for index, policy in enumerate(policies.values(), 1):
        for rule in policy["rule"]:
            ref("appnav-policy-class", index, rule["class-name"] in classes)
            ref("appnav-policy-group", index, set(rule.get("distribute", [])) <= groups)
    for index, ctx in enumerate(app.get("waas-context", []), 1):
        if "controller-group" in ctx or ctx.get("enabled"):
            ref(
                "appnav-context-controller",
                index,
                "name" in controller and ctx.get("controller-group") == controller["name"],
            )
        policy = policies.get(ctx.get("service-policy"))
        if "service-policy" in ctx or ctx.get("enabled"):
            ref("appnav-context-policy", index, policy is not None)
        assigned = set(ctx.get("node-group", []))
        ref("appnav-context-group", index, assigned <= groups)
        if policy:
            for rule in policy["rule"]:
                ref(
                    "appnav-context-distribution",
                    index,
                    set(rule.get("distribute", [])) <= assigned,
                )
        ref("appnav-context-vrf", index, set(ctx.get("vrf-name", [])) <= vrfs)
    if any(row["enabled"] for row in app.get("wan-interface", [])):
        ref("appnav-wan-context", 1, any(row.get("enabled") for row in app.get("waas-context", [])))


def _description(lines, row):
    if "description" in row:
        lines.append(" description " + row["description"])


def render(profile, data):
    _require(profile == data["profile"])
    validate(data)
    lines = []
    if "swap-source-ip" in data:
        lines.append(("" if data["swap-source-ip"] else "no ") + "service-insertion swap src-ip")
    if controller := data.get("controller-group"):
        lines.append("service-insertion appnav-controller-group " + controller["name"])
        _description(lines, controller)
        lines.extend(" appnav-controller " + value for value in controller["controller-address"])
        if "reload-delay" in controller:
            lines.append(f" service-insertion acg-reload-delay {controller['reload-delay']}")
        lines.append("!")
    for group in data.get("node-group", []):
        lines.append("service-insertion service-node-group " + group["name"])
        _description(lines, group)
        lines.extend(" service-node " + value for value in group.get("node-address", []))
        if "discovery-enabled" in group:
            lines.append(
                " node-discovery enable"
                if group["discovery-enabled"]
                else " no node-discovery enable"
            )
        lines.append("!")
    for item in data.get("traffic-class", []):
        mode = item["match-mode"] + " " if "match-mode" in item else ""
        lines.append(f"class-map type appnav {mode}{item['name']}")
        _description(lines, item)
        for match in item["appnav-match"]:
            lines.append(f" match {_PREFIXES[match['kind']]} {match['value']}")
        lines.append("!")
    for policy in data.get("traffic-policy", []):
        lines.append("policy-map type appnav " + policy["name"])
        _description(lines, policy)
        for rule in policy["rule"]:
            lines.append(" class " + rule["class-name"])
            lines.extend(
                "  distribute service-node-group " + name for name in rule.get("distribute", [])
            )
            if "monitor-load" in rule:
                lines.append("  monitor-load " + rule["monitor-load"])
            if rule.get("pass-through"):
                lines.append("  pass-through")
        lines.append("!")
    for ctx in data.get("waas-context", []):
        lines.append(f"service-insertion service-context waas/{ctx['id']}")
        if "controller-group" in ctx:
            lines.append(" appnav-controller-group " + ctx["controller-group"])
        lines.extend(" service-node-group " + name for name in ctx.get("node-group", []))
        if "service-policy" in ctx:
            lines.append(" service-policy " + ctx["service-policy"])
        lines.extend(" vrf name " + name for name in ctx.get("vrf-name", []))
        lines.extend(" vrf " + scope for scope in ctx.get("vrf-scope", []))
        if "enabled" in ctx:
            lines.append(" enable" if ctx["enabled"] else " no enable")
        lines.append("!")
    # The controller address must exist before its group. Re-enter the WAN
    # interface only after the policy, groups and context have been defined.
    for port in data.get("wan-interface", []):
        lines.append("interface " + port["name"])
        lines.append(" service-insertion waas" if port["enabled"] else " no service-insertion waas")
        lines.append("!")
    return "\n".join(lines) + "\n"
