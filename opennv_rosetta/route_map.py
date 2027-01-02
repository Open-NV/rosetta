"""Route-map actions and a bounded, separate IOS XR routing-policy grammar."""

import re
from dataclasses import dataclass, field

from . import bgp_filters, nat44, pbr, route_metric, sonic_policy_actions, xr_rpl
from . import large_community as large
from . import xr_large_community as xr_large
from .bgp_filters import community
from .model import ConfigError
from .policy import LIST_PLATFORMS, decimal, store

CLAUSE = r"route-map (\S+) (permit|deny) ([0-9]+)"
MATCH = {"ip": "match-ipv4-prefix-list", "ipv6": "match-ipv6-prefix-list"}


def action(row, command, xr):
    if xr and command.startswith("set med "):
        store(row, "set-med", route_metric.parse_xr(command.removeprefix("set med ")))
        return True
    if m := re.fullmatch(r"set local-preference ([0-9]+)", command):
        store(row, "local-preference", decimal(m[1], 4294967295))
        return True
    pattern = (
        r"set community \(([0-9]+:[0-9]+)\) additive"
        if xr
        else r"set community ([0-9]+:[0-9]+) additive"
    )
    if m := re.fullmatch(pattern, command):
        store(row, "add-community", community(m[1]))
        return True
    return False


def origin_maps(device):
    return {
        group["name"]
        for group in device.get("routing-policy", {}).get("route-map", [])
        if any("nxos-match-rpki" in row for row in group["statement"])
    }


def validate_origin_use(device):
    """Keep NX-OS origin validation matches on inbound IP unicast peers."""
    names = origin_maps(device)
    if not names:
        return
    unicast_peer = ("routing", "bgp", "neighbor", "neighbor-afi-safi", "config")
    bindings = {
        "route-map",
        "route-map-in",
        "route-map-out",
        "redistribute-omp-route-map",
        "static-route-map",
        "redistribute-static-map",
        "redistribute-direct-map",
    }

    def visit(value, path, profile=None):
        if isinstance(value, list):
            for item in value:
                visit(item, path, profile)
        elif isinstance(value, dict):
            for key, child in value.items():
                if key in bindings and isinstance(child, str) and child in names:
                    if key != "route-map-in" or path != unicast_peer or profile != "nxos":
                        raise ConfigError("RPKI policy requires an inbound NX-OS unicast peer")
                if isinstance(child, (dict, list)):
                    visit(child, (*path, key), value.get("profile"))

    visit(device, ())


CONTINUE_CLI = {"ios", "iosxe", "nxos", "eos"}
CONTINUE_PROFILES = CONTINUE_CLI | {"vyos"}


def _limit(platform):
    return 16777215 if platform == "eos" else 65535


def _validate_flow(statements, target=None):
    """A jump stays inside one source dialect and one route map."""
    indices = {row["sequence"] for row in statements}
    if len(indices) != len(statements) or not indices:
        raise ConfigError("Duplicate or empty route-map sequence list")
    highest = max(indices)
    source = target
    vector = None
    for row in statements:
        for key in row.keys() & large.SELECT:
            native = row[key]["profile"]
            if native not in large.MAPS or source not in {None, native}:
                raise ConfigError("Native large-community policy requires the same platform")
            source = native
        if "set-metric" in row:
            metric = row["set-metric"]
            source = route_metric.validate(metric, source)
            if row.get("action") != "permit":
                raise ConfigError("Deny with a metric is outside this profile")
            if vector is not None and vector != ("eigrp" in metric):
                raise ConfigError("Mixed scalar and EIGRP metric forms in one route map")
            vector = "eigrp" in metric
        if "on-match" not in row:
            continue
        flow = row["on-match"]
        if (
            not isinstance(flow, dict)
            or not isinstance(flow.get("profile"), str)
            or flow["profile"] not in CONTINUE_PROFILES
            or row.get("action") != "permit"
            or (source is not None and source != flow["profile"])
        ):
            raise ConfigError("Incompatible route-map continuation syntax")
        source = flow["profile"]
        if set(flow) == {"profile", "next"}:
            if flow["next"] is not True or row["sequence"] == highest or source == "nxos":
                raise ConfigError("Expected a supported route-map successor")
        elif set(flow) == {"profile", "goto"}:
            jump = flow["goto"]
            if type(jump) is not int or jump <= row["sequence"] or jump not in indices:
                raise ConfigError("Route-map target must be a later sequence in the same map")
        else:
            raise ConfigError("Expected exactly one route-map continuation target")
    if source is not None and highest > _limit(source):
        raise ConfigError("Route-map sequence exceeds the profile range")
    if vector is not None or any(
        "on-match" in row or row.keys() & large.SELECT for row in statements
    ):
        if any("pbr" in row or "sonic-actions" in row for row in statements):
            raise ConfigError("Route-map continuation or metric requires a routing policy")
        if source != "nxos" and any("nxos-match-rpki" in row for row in statements):
            raise ConfigError("NX-OS RPKI clauses cannot mix with another route-map profile")


def validate_maps(policy):
    bgp_filters.validate(policy)
    large_lists = {
        (group["profile"], group["name"]): group
        for group in policy.get("bgp-filter", [])
        if group["kind"] == large.KIND
    }
    definitions = {
        (row["kind"], row["name"])
        for row in policy.get("bgp-filter", [])
        if row["profile"] in LIST_PLATFORMS
    }
    for item in policy.get("route-map", []):
        pbr.validate_map(item)
        _validate_flow(item["statement"])
        for row in item["statement"]:
            large.validate(row, large_lists)
            for kind in ("community", "as-path"):
                name = row.get("match-" + kind)
                if name is not None and (kind, name) not in definitions:
                    raise ConfigError("Missing definition for route-map filter match")
            if "add-community" in row:
                community(row["add-community"])
            if "sonic-actions" in row:
                if row.keys() - {"sequence", "action", "local-preference", "sonic-actions"}:
                    raise ConfigError("Cannot mix SONiC set actions with other route-map dialects")
                sonic_policy_actions.validate(row)
            if row["action"] == "deny" and (
                {"add-community", "local-preference", large.SET}.intersection(row)
                or "sonic-actions" in row
            ):
                raise ConfigError("Deny with set actions is outside this profile")
            if len(set(MATCH.values()).intersection(row)) > 1:
                raise ConfigError("Combining match families is outside this profile")
    for row in policy.get("route-policy", []):
        xr_rpl.validate(row)
        large.validate(row, large_lists, xr=True)
        if "drop-all" in row and (row["drop-all"] is not True or set(row) != {"name", "drop-all"}):
            raise ConfigError("An unconditional drop cannot carry actions or match conditions")
        if "add-community" in row:
            community(row["add-community"])
        if "set-med" in row:
            route_metric.render_xr(row["set-med"])


@dataclass
class RouteMaps:
    filters: bgp_filters.Filters = field(default_factory=bgp_filters.Filters)
    maps: dict = field(default_factory=dict)
    xr: dict = field(default_factory=dict)
    active: str | None = None
    phase: str = ""
    nat_selectors: set[str] = field(default_factory=set)

    def statement(self, name, number, platform=None):
        index = decimal(number, _limit(platform))
        if not index:
            raise ConfigError("Route-map sequence must be positive")
        return self.maps.setdefault(name, {}).setdefault(index, {"sequence": index})

    def iosxr(self, statement):
        cmd = statement.command
        if self.active is None:
            if not statement.parents and (m := re.fullmatch(r"route-policy (\S+)", cmd)):
                self.active = m[1]
                store(self.xr, m[1], {"name": m[1]})
                self.phase = "start"
                return True
            return False
        row = self.xr[self.active]
        if self.phase == "start" and (m := re.fullmatch(r"if destination in (\S+) then", cmd)):
            row["prefix-set-ref"] = m[1]
            self.phase = "actions"
        elif next_phase := xr_rpl.advance(row, self.phase, cmd):
            self.phase = next_phase
        elif self.phase == "start" and (condition := xr_large.parse_condition(cmd)):
            row[large.MATCH] = condition
            self.phase = "actions"
        elif self.phase in {"start", "actions"} and (mutation := xr_large.parse_action(cmd)):
            store(row, large.SET, mutation)
            self.phase = "actions"
        elif self.phase == "start" and cmd == "drop":
            row["drop-all"] = True
            self.phase = "end-policy"
        elif self.phase in {"start", "actions"} and action(row, cmd, True):
            self.phase = "actions"
        elif self.phase in {"start", "actions"} and cmd == "pass":
            self.phase = "else" if "prefix-set-ref" in row or large.MATCH in row else "end-policy"
        elif self.phase == "else" and cmd == "else":
            self.phase = "drop"
        elif self.phase == "drop" and cmd == "drop":
            self.phase = "endif"
        elif self.phase == "endif" and cmd == "endif":
            self.phase = "end-policy"
        elif self.phase == "end-policy" and cmd == "end-policy" and not statement.parents:
            self.active = None
        else:
            raise ConfigError("Unsupported or incomplete IOS XR route policy")
        return True

    def cli(self, platform, s):
        if self.filters.cli(platform, s):
            return True
        if platform == "iosxr":
            return self.iosxr(s)
        if platform not in LIST_PLATFORMS:
            return False
        if not s.parents and (m := re.fullmatch(CLAUSE, s.command)):
            store(self.statement(m[1], m[3], platform), "action", m[2])
            return True
        if len(s.parents) == 1 and (header := re.fullmatch(CLAUSE, s.parents[0])):
            row = self.statement(header[1], header[3], platform)
            if header[1] in self.nat_selectors:
                return nat44.consume_match(row, s.command)
            if large.cli(platform, row, s.command):
                return True
            if s.command.startswith("set metric "):
                store(
                    row,
                    "set-metric",
                    route_metric.parse(platform, s.command.removeprefix("set metric ")),
                )
                return True
            if platform in CONTINUE_CLI and (
                m := re.fullmatch(r"continue(?: ([0-9]+))?", s.command)
            ):
                target = (
                    {"next": True} if m[1] is None else {"goto": decimal(m[1], _limit(platform))}
                )
                store(row, "on-match", {"profile": platform, **target})
                return True
            if m := re.fullmatch(r"match (ip|ipv6) address prefix-list (\S+)", s.command):
                store(row, MATCH[m[1]], m[2])
                return True
            if m := re.fullmatch(r"match (community|as-path) (\S+)", s.command):
                store(row, "match-" + m[1], m[2])
                return True
            if platform == "nxos" and (
                m := re.fullmatch(r"match rpki (invalid|valid|not-found)", s.command)
            ):
                store(row, "nxos-match-rpki", m[1])
                return True
            return pbr.consume_statement(platform, row, s.command) or action(row, s.command, False)
        return False

    def vyos(self, fields):
        if self.filters.vyos(fields):
            return True
        match fields:
            case ("set", "policy", "route-map", name, "rule", number, *rest):
                row = self.statement(name, number)
                if large.vyos(row, rest):
                    return True
                match rest:
                    case ("on-match", "next"):
                        store(row, "on-match", {"profile": "vyos", "next": True})
                    case ("on-match", "goto", value):
                        store(row, "on-match", {"profile": "vyos", "goto": decimal(value, 65535)})
                    case ("action", disposition):
                        store(row, "action", disposition)
                    case ("match", ("ip" | "ipv6") as af, "address", "prefix-list", value):
                        store(row, MATCH[af], value)
                    case ("set", "metric", value):
                        store(row, "set-metric", route_metric.parse("vyos", value))
                    case ("set", "local-preference", value):
                        store(row, "local-preference", decimal(value, 4294967295))
                    case ("set", "community", "add", value):
                        store(row, "add-community", community(value))
                    case _:
                        return False
                return True
        return False

    def sonic(self, key, fields):
        # The pinned match_prefix_set leaf references PREFIX_SET, not PREFIX_LIST.
        if not isinstance(key, str):
            return False
        name, sep, number = key.partition("|")
        if (
            not sep
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}", name)
            or not isinstance(fields, dict)
            or "route_operation" not in fields
        ):
            return False
        if set(fields) - {"route_operation"} - sonic_policy_actions.NATIVE:
            return False
        if not isinstance(fields["route_operation"], str) or fields["route_operation"] not in {
            "permit",
            "deny",
        }:
            raise ConfigError("Invalid SONiC route-map operation")
        row = self.statement(name, number)
        store(row, "action", fields["route_operation"])
        sonic_policy_actions.consume(row, fields)
        return True

    def data(self):
        if self.active is not None:
            raise ConfigError("Missing IOS XR end-policy")
        result = self.filters.data()
        if self.maps:
            result["route-map"] = [
                {"name": name, "statement": [rows[k] for k in sorted(rows)]}
                for name, rows in self.maps.items()
            ]
        if self.xr:
            result["route-policy"] = list(self.xr.values())
        return result


def render(platform, policy, db=None):
    lines = bgp_filters.render(platform, policy, db)
    for row in policy.get("route-policy", []):
        if platform != "iosxr":
            raise ConfigError("XR policy control flow requires an explicit target mapping")
        lines.append("route-policy " + row["name"])
        if xr_rpl.FILTER in row:
            lines.extend(xr_rpl.render(row[xr_rpl.FILTER]))
            lines.append("end-policy")
            continue
        if row.get("drop-all"):
            lines.extend([" drop", "end-policy"])
            continue
        ref = row.get("prefix-set-ref")
        if ref:
            lines.append(f" if destination in {ref} then")
        elif large.MATCH in row:
            lines.append(" " + xr_large.render_condition(row[large.MATCH]))
        conditional = bool(ref or large.MATCH in row)
        indent = "  " if conditional else " "
        if large.SET in row:
            lines.append(indent + xr_large.render_action(row[large.SET]))
        if "local-preference" in row:
            lines.append(indent + f"set local-preference {row['local-preference']}")
        if "add-community" in row:
            lines.append(indent + f"set community ({row['add-community']}) additive")
        if "set-med" in row:
            lines.append(indent + "set med " + route_metric.render_xr(row["set-med"]))
        lines.append(indent + "pass")
        if conditional:
            lines.extend([" else", "  drop", " endif"])
        lines.append("end-policy")
    for item in policy.get("route-map", []):
        _validate_flow(item["statement"], platform)
        for row in sorted(item["statement"], key=lambda x: x["sequence"]):
            name, index = item["name"], row["sequence"]
            if platform == "sonic":
                if set(row) - {"sequence", "action", "local-preference", "sonic-actions"}:
                    raise ConfigError("Unsupported SONiC route map attributes")
                fields = {"route_operation": row["action"]}
                fields.update(sonic_policy_actions.render(row))
                store(db.setdefault("ROUTE_MAP", {}), f"{name}|{index}", fields)
                continue
            if platform != "sonic" and "sonic-actions" in row:
                raise ConfigError("Observed SONiC route-map set actions require a SONiC target")
            if platform == "vyos":
                body = f"set policy route-map {name} rule {index} "
                lines.append(body + "action " + row["action"])
            elif platform in LIST_PLATFORMS:
                lines.append(f"route-map {name} {row['action']} {index}")
                body = " "
            else:
                raise ConfigError("No automatic conversion of route maps to XR routing policy")
            if "nxos-match-rpki" in row:
                if platform != "nxos":
                    raise ConfigError("Native RPKI policy requires NX-OS")
                lines.append(body + "match rpki " + row["nxos-match-rpki"])
            if "pbr" in row:
                lines.extend(pbr.statement_lines(platform, row["pbr"]))
            if clause := row.get("nat-match"):
                if platform not in {"ios", "iosxe"}:
                    raise ConfigError("NAT route maps require IOS or standalone IOS XE")
                lines.append(body + "match ip address " + clause["access-list"])
                if "interface" in clause:
                    lines.append(body + "match interface " + clause["interface"])
            for family, key in MATCH.items():
                if key in row:
                    lines.append(body + f"match {family} address prefix-list {row[key]}")
            for kind in ("community", "as-path"):
                if "match-" + kind in row:
                    lines.append(body + f"match {kind} " + row["match-" + kind])
            if large.MATCH in row:
                lines.append(body + large.render_match(platform, row[large.MATCH]))
            if large.SET in row:
                update = row[large.SET]
                if platform == "vyos" and "member" in update:
                    for value in update["member"]:
                        lines.append(body + f"set large-community {update['operation']} '{value}'")
                else:
                    lines.append(body + large.render_action(platform, update))
            if "local-preference" in row:
                lines.append(body + f"set local-preference {row['local-preference']}")
            if "add-community" in row:
                comm = row["add-community"]
                cmd = (
                    f"set community add {comm}"
                    if platform == "vyos"
                    else f"set community {comm} additive"
                )
                lines.append(body + cmd)
            if "set-metric" in row:
                lines.append(
                    body + "set metric " + route_metric.render(platform, row["set-metric"])
                )
            if flow := row.get("on-match"):
                if platform == "vyos":
                    suffix = "next" if "next" in flow else f"goto {flow['goto']}"
                    lines.append(body + "on-match " + suffix)
                else:
                    lines.append(body + "continue" + (f" {flow['goto']}" if "goto" in flow else ""))
            if platform != "vyos":
                lines.append("!")
    return lines
