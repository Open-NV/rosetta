"""Catalyst SD-WAN AppQoE controls, service insertion and cluster dependencies."""

from __future__ import annotations

import re
from ipaddress import ip_address, ip_interface

from .model import ConfigError, ip

_SWITCHES = {"tcpopt": "tcp-optimization", "dreopt": "dre-optimization"}
_NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}")
_SNG = re.compile(r"SNG-APPQOE(?:[0-9]|[12][0-9]|3[01])?")
_GROUP = re.compile(
    r"service-insertion (appnav-controller-group|service-node-group)( appqoe)? (\S+)"
)
_CONTEXT = re.compile(r"service-insertion service-context appqoe(?:/1| (\S+))")
_PORT = re.compile(r"VirtualPortGroup(?:0|[1-9][0-9]{0,3})")
_CONTROLS = {*_SWITCHES.values(), "http-connect"}


def _require(ok):
    if not ok:
        raise ConfigError("Invalid or ambiguous managed AppQoE configuration")


def _once(row, field, value):
    _require(field not in row)
    row[field] = value


def _address(value):
    address = ip_address(ip(value))
    _require(not (address.is_multicast or address.is_unspecified or address.is_loopback))
    _require(str(address) != "255.255.255.255")
    return str(address)


class Projection:
    def __init__(self):
        self.settings = {}
        self.sections = {}
        self.nested = False
        self.nested_child = False

    def consume(self, parents, line):
        if (parents == ("sdwan",) and line == "appqoe") or (not parents and line == "sdwan appqoe"):
            _require(not self.nested)
            self.nested = True
            return True
        if parents in (("sdwan", "appqoe"), ("sdwan appqoe",)):
            _require(self.nested)
            self.nested_child = True
            return self._control(line)
        if parents in ((), ("sdwan",)):
            prefix = "appqoe " if parents else "sdwan appqoe "
            value = line.removeprefix("no ")
            if value.startswith(prefix):
                return self._control(("no " if value != line else "") + value[len(prefix) :])
        if not parents:
            if line == "platform resource service-plane-heavy":
                _once(self.settings, "service-plane-heavy", [None])
                return True
            if match := _GROUP.fullmatch(line):
                name = match[3]
                _require(name != "appqoe" and line not in self.sections)
                row = {"name": name}
                if not match[2]:
                    # Some integrated-node examples omit the AppQoE keyword.
                    # Only accept those groups when an AppQoE context owns them.
                    row["unqualified"] = [None]
                if match[1] == "appnav-controller-group":
                    _once(self.settings, "controller-group", row)
                else:
                    self.settings.setdefault("node-group", []).append(row)
                self.sections[line] = row
                return True
            if match := _CONTEXT.fullmatch(line):
                row = {"name": match[1]} if match[1] else {}
                _once(self.settings, "service-context", row)
                self.sections[line] = row
                return True
        if len(parents) != 1:
            return False
        if parents[0].startswith("interface ") and line in (
            "service-insertion appqoe",
            "no service-insertion appqoe",
        ):
            self.settings.setdefault("service-interface", []).append(
                {"name": parents[0][10:], "enabled": not line.startswith("no ")}
            )
            return True
        row = self.sections.get(parents[0])
        if row is None:
            return False
        if _CONTEXT.fullmatch(parents[0]):
            if match := re.fullmatch(
                r"(appnav-controller-group|service-node-group|cluster-type|vrf) (\S+)", line
            ):
                _once(row, match[1], match[2])
            elif line == "enable":
                _once(row, "enabled", True)
            else:
                return False
        elif line.startswith("description "):
            _once(row, "description", line[12:])
        elif match := re.fullmatch(r"appnav-controller (\S+)(?: vrf (\S+))?", line):
            _once(row, "controller", _address(match[1]))
            if match[2]:
                _once(row, "vrf", match[2])
        elif match := re.fullmatch(r"service-node (\S+)", line):
            row.setdefault("service-node", []).append(_address(match[1]))
        elif line in ("device-role service-node", "node-discovery enable"):
            _once(
                row,
                "service-node-role" if line.startswith("device-role") else "node-discovery",
                [None],
            )
        else:
            return False
        return True

    def _control(self, line):
        if match := re.fullmatch(r"(no )?(tcpopt|dreopt) enable", line):
            _once(self.settings, _SWITCHES[match[2]], match[1] is None)
        elif line == "no dreopt":
            _once(self.settings, "dre-optimization", False)
        elif match := re.fullmatch(
            r"(no )?http-connect enable (?:server-port )?((?:80|8080|8088)(?: (?:80|8080|8088)){0,2})",
            line,
        ):
            _once(
                self.settings,
                "http-connect",
                {
                    "enabled": match[1] is None,
                    "server-port": [int(port) for port in match[2].split()],
                },
            )
        else:
            raise ConfigError("Unsupported managed AppQoE control")
        return True

    def data(self):
        _require(not self.nested or self.nested_child)
        return self.settings


def _rows(app, field):
    rows = app.get(field, [])
    _require(isinstance(rows, list) and (rows or field not in app))
    seen = set()
    for row in rows:
        _require(isinstance(row, dict) and isinstance(row.get("name"), str))
        _require(row["name"] not in seen)
        seen.add(row["name"])
        yield row


def _name(value):
    _require(isinstance(value, str) and _NAME.fullmatch(value))


def _group(row, context, reference, fields):
    _require(
        isinstance(row, dict) and row.keys() <= {"name", "description", "unqualified", *fields}
    )
    _name(row.get("name"))
    _require(row["name"] != "appqoe")
    if "description" in row:
        value = row["description"]
        _require(
            isinstance(value, str)
            and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_. /-]{0,127}", value)
            and value == value.strip()
        )
    if "unqualified" in row:
        _require(row["unqualified"] == [None] and row["name"] == context.get(reference))


def validate(app):
    _require(
        isinstance(app, dict)
        and app
        and app.keys()
        <= (
            _CONTROLS
            | {
                "controller-group",
                "node-group",
                "service-context",
                "service-interface",
                "service-plane-heavy",
            }
        )
    )
    for field in _SWITCHES.values():
        if field in app:
            _require(type(app[field]) is bool)
    if "http-connect" in app:
        http = app["http-connect"]
        _require(isinstance(http, dict) and set(http) == {"enabled", "server-port"})
        _require(type(http["enabled"]) is bool)
        ports = http["server-port"]
        _require(isinstance(ports, list) and 1 <= len(ports) <= 3)
        _require(all(type(p) is int and p in (80, 8080, 8088) for p in ports))
        _require(len(set(ports)) == len(ports))
    for port in _rows(app, "service-interface"):
        _require(set(port) == {"name", "enabled"} and _PORT.fullmatch(port["name"]))
        _require(type(port["enabled"]) is bool)
    context = app.get("service-context", {})
    if "service-context" in app:
        _require(
            isinstance(context, dict)
            and context.keys()
            <= {
                "name",
                "appnav-controller-group",
                "service-node-group",
                "cluster-type",
                "vrf",
                "enabled",
            }
            and context.keys() - {"name"}
        )
        for field in {
            "name",
            "appnav-controller-group",
            "service-node-group",
            "vrf",
        } & context.keys():
            _name(context[field])
        _require(
            context.get("cluster-type", "service-controller")
            in ("service-controller", "integrated-service-node")
        )
        _require(context.get("enabled", True) is True)
    if "controller-group" in app:
        group = app["controller-group"]
        _group(group, context, "appnav-controller-group", {"controller", "vrf"})
        _require(_address(group.get("controller")) == group["controller"])
        if "vrf" in group:
            _name(group["vrf"])
    count = 0
    for group in _rows(app, "node-group"):
        _group(
            group,
            context,
            "service-node-group",
            {"service-node", "service-node-role", "node-discovery"},
        )
        for key in ("service-node-role", "node-discovery"):
            if key in group:
                _require(group[key] == [None])
        nodes = group.get("service-node", [])
        _require(
            isinstance(nodes, list)
            and (nodes or ("service-node" not in group and "node-discovery" in group))
        )
        _require(all(_address(node) == node for node in nodes) and len(set(nodes)) == len(nodes))
        count += len(nodes)
        _require(count <= 64)
        if context.get("cluster-type") == "integrated-service-node":
            _require(len(nodes) <= 1)
        if "service-node-role" in group:
            _require(not context and "controller-group" not in app)
    _require(len(app.get("node-group", [])) <= 32)
    if "service-plane-heavy" in app:
        _require(
            app["service-plane-heavy"] == [None]
            and any("service-node-role" in group for group in app.get("node-group", []))
        )


def active(app):
    return bool(
        any(app.get(field) is True for field in _SWITCHES.values())
        or app.get("http-connect", {}).get("enabled")
        or app.keys() & {"controller-group", "node-group", "service-context"}
        or any(port["enabled"] for port in app.get("service-interface", []))
    )


def controls(app):
    for command, field in _SWITCHES.items():
        if field in app:
            yield f" {'' if app[field] else 'no '}appqoe {command} enable"
    if http := app.get("http-connect"):
        ports = " ".join(map(str, http["server-port"]))
        yield f" {'' if http['enabled'] else 'no '}appqoe http-connect enable server-port {ports}"


def definitions(app):
    if "service-plane-heavy" in app:
        yield "platform resource service-plane-heavy"
    for kind, groups in (
        ("appnav-controller-group", [app["controller-group"]] if "controller-group" in app else []),
        ("service-node-group", app.get("node-group", [])),
    ):
        for group in groups:
            qualifier = "" if "unqualified" in group else " appqoe"
            yield f"service-insertion {kind}{qualifier} {group['name']}"
            if "description" in group:
                yield f" description {group['description']}"
            if "controller" in group:
                vrf = " vrf " + group["vrf"] if "vrf" in group else ""
                yield f" appnav-controller {group['controller']}{vrf}"
            if "service-node-role" in group:
                yield " device-role service-node"
            if "node-discovery" in group:
                yield " node-discovery enable"
            for node in group.get("service-node", []):
                yield " service-node " + node
    if ctx := app.get("service-context"):
        suffix = " " + ctx["name"] if "name" in ctx else "/1"
        yield "service-insertion service-context appqoe" + suffix
        for field in ("appnav-controller-group", "service-node-group", "cluster-type", "vrf"):
            if field in ctx:
                yield f" {field} {ctx[field]}"
        if ctx.get("enabled"):
            yield " enable"


def references(app, vrfs, ref):
    ctx = app.get("service-context", {})
    controller = app.get("controller-group", {})
    nodes = {group["name"] for group in app.get("node-group", [])}
    for field, targets, code in (
        ("appnav-controller-group", {controller.get("name")}, "appqoe-controller-group"),
        ("service-node-group", nodes, "appqoe-service-node-group"),
    ):
        if field in ctx or ctx.get("enabled"):
            ref(code, 1, field in ctx and ctx[field] in targets)
    for index, config in enumerate((controller, ctx), 1):
        if "vrf" in config:
            ref("appqoe-vrf", index, config["vrf"] in vrfs | {"default", "global"})


def review(app, interfaces):
    issues = set()
    if active(app):
        issues.add("managed-appqoe-peer-and-traffic-policy-review-required")
    if app.get("dre-optimization"):
        issues.add("managed-appqoe-dre-resources-and-peer-review-required")
    ctx = app.get("service-context", {})
    controller = app.get("controller-group", {})
    groups = app.get("node-group", [])
    if ctx or controller or groups or app.get("service-interface"):
        issues.add("managed-appqoe-site-role-vrf-and-cluster-health-review-required")
    if len(groups) > 1:
        issues.add("managed-appqoe-multiple-node-groups-release-review-required")
    if ctx.get("cluster-type") == "service-controller" and controller:
        vrf = controller.get("vrf", "")
        if not re.fullmatch(r"[1-9][0-9]{0,4}", vrf) or int(vrf) > 65525 or vrf == "512":
            issues.add("managed-appqoe-dedicated-service-vpn-required")
        if not any(
            row["config"].get("vrf") == vrf
            and row["config"].get("enabled") is not False
            and any(
                str(ip_interface(address).ip) == controller["controller"]
                for address in row["config"].get("address", [])
            )
            for row in interfaces
        ):
            issues.add("managed-appqoe-controller-interface-unresolved")
    if (
        (controller or groups)
        and not ctx.get("enabled")
        and not any("service-node-role" in group for group in groups)
    ):
        issues.add("managed-appqoe-no-enabled-service-context")
    for group in groups:
        if not _SNG.fullmatch(group["name"]):
            issues.add("managed-appqoe-service-node-group-name-review-required")
        if controller and ctx.get("service-node-group") == group["name"]:
            local = ip_address(controller["controller"])
            for address in group.get("service-node", []):
                if ip_address(address).version != local.version or ip_address(address) == local:
                    issues.add("managed-appqoe-incompatible-cluster-endpoints")
    ports = {row["name"]: row["config"] for row in interfaces}
    bound = [
        ports.get(row["name"], {}) for row in app.get("service-interface", []) if row["enabled"]
    ]
    if any("service-node-role" in group for group in groups):
        if "service-plane-heavy" not in app:
            issues.add("managed-appqoe-service-plane-resources-unconfirmed")
        if not bound:
            issues.add("managed-appqoe-service-interface-incomplete")
    if any(port.get("enabled") is False or not port.get("address") for port in bound):
        issues.add("managed-appqoe-service-interface-incomplete")
    if ctx.get("cluster-type") == "integrated-service-node" or "unqualified" in controller:
        if controller and ip_address(controller["controller"]).version == 6:
            issues.add("managed-appqoe-ipv6-control-requires-external-nodes")
        addresses = {
            str(ip_interface(prefix).ip) for port in bound for prefix in port.get("address", [])
        }
        if not controller or controller["controller"] not in addresses:
            issues.add("managed-appqoe-integrated-controller-address-unresolved")
    return issues
