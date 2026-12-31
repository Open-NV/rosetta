"""Controller-managed IOS XE candidate fragments. No controller operations."""

import re
from decimal import Decimal

from . import managed_policy, sdwan_bfd
from .model import ConfigError, ip
from .native import Statement
from .policy import clause, qualifiers, validate_rule

SYSTEM_NUMBERS = (
    "control-session-pps",
    "domain-id",
    "max-omp-sessions",
    "overlay-id",
    "port-offset",
    "upgrade-confirm",
)
TUNNEL_NUMBERS = (
    "hello-interval",
    "hello-tolerance",
    "max-control-connections",
    "nat-refresh-interval",
    "vmanage-connection-preference",
)
TUNNEL_SWITCHES = ("last-resort-circuit", "low-bandwidth-link", "port-hop")
OMP_EXPORTS = ("eigrp", "lisp", "isis", "ospf external")
OMP_LIMITS = ("ecmp-limit", "send-path-limit")
PROBE_NUMBERS = ("threshold", "interval", "multiplier")


def parse_option(cfg, line, numbers, switches=()):
    if (m := re.fullmatch(r"(\S+) (0|[1-9][0-9]{0,9})", line)) and m[1] in numbers:
        set_once(cfg, m[1], int(m[2]))
        return True
    if (m := re.fullmatch(r"(no )?(\S+)", line)) and m[2] in switches:
        set_once(cfg, m[2], not m[1])
        return True
    return False


def parse_encapsulation(cfg, line):
    """Collect qualified SD-WAN encapsulations without collapsing TLOC weights."""
    match = re.fullmatch(r"encapsulation (ipsec|gre)(?: weight ([0-9]{1,3}))?", line)
    if not match:
        return False
    kind, raw_weight = match.groups()
    weight = int(raw_weight) if raw_weight is not None else None
    if raw_weight is not None and str(weight) != raw_weight:
        raise ConfigError("SD-WAN encapsulation weight must be a canonical integer")
    if weight is not None and not 1 <= weight <= 255:
        raise ConfigError("SD-WAN encapsulation weight must be in 1..255")
    options = cfg.setdefault("encapsulation-settings", [])
    if any(row["type"] == kind for row in options):
        raise ConfigError("Duplicate SD-WAN encapsulation")
    row = {"type": kind}
    if weight is not None:
        row["weight"] = weight
    options.append(row)
    return True


def option_lines(cfg, numbers, switches=()):
    for name in numbers:
        if name in cfg:
            yield f"{name} {cfg[name]}"
    for name in switches:
        if name in cfg:
            yield toggle(name, cfg[name])


SYSTEM_SWITCHES = ("port-hop", "admin-tech-on-failure")


def system_option(cfg, line):
    if line == "no ipv6-strict-control":
        set_once(cfg, "ipv6-strict-control-reset", True)
        return True
    if line in {"ipv6-strict-control true", "ipv6-strict-control false"}:
        set_once(cfg, "ipv6-strict-control", line.endswith("true"))
        return True
    if line == "no upgrade-confirm":
        set_once(cfg, "upgrade-confirm-disabled", True)
        return True
    if match := re.fullmatch(r"vbond (\S+)(?: port ([1-9][0-9]{0,4}))?", line):
        host, port = match.groups()
        set_once(cfg, "validator", ip(host, family=6) if ":" in host else host)
        if port:
            set_once(cfg, "validator-port", int(port))
        return True
    if line.startswith("sp-organization-name "):
        set_once(cfg, "sp-organization-name", line.removeprefix("sp-organization-name "))
        return True
    if line.startswith("gps-location "):
        # The two coordinates may arrive together in either order, or on
        # separate system lines. YANG requires the pair in the final model.
        fields = line.split(" ")[1:]
        if len(fields) not in (2, 4):
            raise ConfigError("Expected a managed location coordinate or pair")
        location = cfg.setdefault("gps-location", {})
        for name, value in zip(fields[::2], fields[1::2], strict=True):
            if name not in {"latitude", "longitude"} or not re.fullmatch(
                r"[+-]?(?:0|[1-9][0-9]{0,2})(?:\.[0-9]{1,6})?", value
            ):
                raise ConfigError("Invalid managed location coordinate")
            set_once(location, name, canonical_decimal(value))
        return True
    if m := re.fullmatch(
        r"controller-group-list ((?:0|[1-9][0-9]{0,9})(?: (?:0|[1-9][0-9]{0,9}))*)", line
    ):
        set_once(cfg, "controller-group-list", [int(value) for value in m[1].split()])
        return True
    return parse_option(cfg, line, SYSTEM_NUMBERS, SYSTEM_SWITCHES)


def canonical_decimal(value):
    number = Decimal(value).quantize(Decimal("0.000001"))
    if number == 0:
        return "0.0"
    rendered = str(number).rstrip("0")
    return rendered + "0" if rendered.endswith(".") else rendered


def system_lines(cfg):
    yield from option_lines(cfg, SYSTEM_NUMBERS, SYSTEM_SWITCHES)
    if "ipv6-strict-control" in cfg:
        yield "ipv6-strict-control " + ("true" if cfg["ipv6-strict-control"] else "false")
    if "ipv6-strict-control-reset" in cfg:
        yield "no ipv6-strict-control"
    if "upgrade-confirm-disabled" in cfg:
        yield "no upgrade-confirm"
    if "sp-organization-name" in cfg:
        yield "sp-organization-name " + cfg["sp-organization-name"]
    if groups := cfg.get("controller-group-list"):
        yield "controller-group-list " + " ".join(str(value) for value in groups)
    if location := cfg.get("gps-location"):
        yield (
            "gps-location latitude "
            + str(location["latitude"])
            + " longitude "
            + str(location["longitude"])
        )


def is_service_vpn(value):
    """Match canonical controller-mode service VPN IDs, excluding reserved IDs."""
    return bool(
        isinstance(value, str)
        and re.fullmatch(r"[1-9][0-9]{0,4}", value)
        and int(value) <= 65530
        and value != "512"
    )


def set_once(config, key, value):
    if key in config:
        raise ConfigError("Repeated SD-WAN setting")
    config[key] = value


OBJECT = r"((?:data-)?(?:ipv6-)?prefix-list) (\S+)"


def prefix_object(state, parents, line):
    if not parents:
        return line == "policy"
    if parents == ("policy",):
        if line == "lists":
            state.setdefault("prefix-object", {})
            return True
        return False
    if parents == ("policy", "lists") and (m := re.fullmatch(OBJECT, line)):
        set_once(state["prefix-object"], m.groups(), [])
        return True
    if (
        len(parents) != 3
        or parents[:2] != ("policy", "lists")
        or not (m := re.fullmatch(OBJECT, parents[2]))
    ):
        return False
    version = 6 if "ipv6" in m[1] else 4
    parts = line.split(maxsplit=2)
    if len(parts) < 2 or parts[0] != ("ipv6-prefix" if version == 6 else "ip-prefix"):
        return False
    rows = state["prefix-object"][m.groups()]
    rule = {"position": len(rows) + 1, "prefix": ip(parts[1], "network", version)}
    if len(parts) == 3:
        rule.update(qualifiers(parts[2], "iosxe_sdwan"))
    rows.append(rule)
    return True


def app_visibility(state, parents, line):
    """Parse the qualified cEdge policy application-visibility commands."""
    if parents == ("policy",):
        if line == "app-visibility":
            set_once(state.setdefault("app-visibility", {}), "enabled", True)
            return True
        if line == "ip visibility features":
            set_once(state.setdefault("app-visibility", {}), "ip-visibility", {})
            return True
    if parents == ("policy", "ip visibility features") and (
        m := re.fullmatch(r"(cxp|probe-saas) enable", line)
    ):
        set_once(
            state.setdefault("app-visibility", {}).setdefault("ip-visibility", {}),
            m[1],
            True,
        )
        return True
    return False


MULTICAST_AF = r"address-family ipv4 vrf (\S+)"
MULTICAST_SWITCHES = ("spt-only", "msdp-interworking")


def multicast_option(state, parents, line):
    """Recognize the documented managed service-VRF multicast modes."""
    if parents == ("sdwan",) and line == "multicast":
        set_once(state, "multicast-nested", False)
        return True

    if parents == ("sdwan", "multicast"):
        af = re.fullmatch(MULTICAST_AF, line)
        if af:
            state["multicast-nested"] = True
    elif parents == ("sdwan",):
        af = re.fullmatch("multicast " + MULTICAST_AF, line)
    else:
        af = None
    if af:
        vrf = af[1]
        if not is_service_vpn(vrf):
            raise ConfigError("Multicast requires a managed service VPN")
        set_once(state.setdefault("multicast-vpn", {}), vrf, {"vrf": vrf})
        return True

    if len(parents) == 3 and parents[:2] == ("sdwan", "multicast"):
        af = re.fullmatch(MULTICAST_AF, parents[2])
    elif len(parents) == 2 and parents[0] == "sdwan":
        af = re.fullmatch("multicast " + MULTICAST_AF, parents[1])
    else:
        af = None
    if not af:
        return False
    row = state["multicast-vpn"][af[1]]
    if match := re.fullmatch(r"replicator(?: threshold (0|[1-9][0-9]{0,9}))?", line):
        set_once(row, "replicator", True)
        if match[1] is not None:
            row["replicator-threshold"] = int(match[1])
        return True
    if line in MULTICAST_SWITCHES:
        set_once(row, line, True)
        return True
    return False


def parse_statement(state, stmt):
    """Project only the cEdge SD-WAN subtree, excluding centralized policy."""
    parents, line = stmt.parents, stmt.command
    top = (parents or (line,))[0]
    # Cisco publishes both the separate CLI modes and compact add-on commands.
    # Expand only understood parent paths, before the usual scope checks.
    if top.startswith("policy "):
        child = top[7:]
        if child.startswith("lists "):
            path = ("policy", "lists", child[6:])
        else:
            path = ("policy", child)
        if not parents:
            state["policy-seen"] = True
            if path[1] == "lists":
                state.setdefault("prefix-object", {})
        path += (*parents[1:], line) if parents else ()
        return parse_statement(state, Statement(stmt.index, path[:-1], path[-1]))
    if top.startswith("sdwan interface "):
        m = re.fullmatch(r"sdwan interface (\S+)(?: ((?:ipv6 )?access-list \S+ (?:in|out)))?", top)
        if not m or (parents and m[2]):
            return False
        header = "interface " + m[1]
        if not parents:
            state.setdefault("transport", {}).setdefault(m[1], {"name": m[1]})
            if not m[2]:
                return True
            line = m[2]
        parents = ("sdwan", header, *parents[1:])
        top = "sdwan"
    if sdwan_bfd.parse_statement(state, stmt):
        return True
    if m := re.fullmatch(r"endpoint-tracker (\S+)", top):
        rows = state.setdefault("endpoint-tracker", {})
        if not parents:
            set_once(rows, m[1], {"name": m[1]})
            return True
        if len(parents) != 1:
            return False
        tracker = rows[m[1]]
        if line == "tracker-type static-route":
            set_once(tracker, "tracker-type", "static-route")
        elif endpoint := re.fullmatch(r"endpoint-ip (\S+)(?: (tcp|udp) ([1-9][0-9]{0,4}))?", line):
            set_once(tracker, "endpoint-ip", ip(endpoint[1], family=4))
            if endpoint[2]:
                set_once(tracker, "protocol", endpoint[2])
                set_once(tracker, "port", int(endpoint[3]))
        else:
            return parse_option(tracker, line, PROBE_NUMBERS)
        return True
    if top == "policy":
        if not parents:
            state["policy-seen"] = True
            return True
        return (
            app_visibility(state, parents, line)
            or prefix_object(state, parents, line)
            or managed_policy.consume(state, stmt)
        )
    if not parents:
        if line == "port-channel load-balance-hash-algo sdwan":
            set_once(state, "port-channel-hash", "sdwan")
            return True
        return line == "sdwan"
    if top != "sdwan":
        return False
    if multicast_option(state, parents, line):
        return True
    if parents == ("sdwan",):
        if m := re.fullmatch(
            r"(ip|ipv6) load-sharing algorithm (ip-and-ports|src-dst-ip|src-ip-only)", line
        ):
            key = "ipv4-algorithm" if m[1] == "ip" else "ipv6-algorithm"
            set_once(state, key, m[2])
            return True
        if line == "omp":
            state.setdefault("omp", {})
            return True
        if m := re.fullmatch(r"interface (\S+)", line):
            state.setdefault("transport", {}).setdefault(m[1], {"name": m[1]})
            return True
        return False
    if parents[1] == "omp":
        omp = state["omp"]
        if len(parents) == 2:
            if parse_option(omp, line, OMP_LIMITS):
                return True
            if line in ("shutdown", "no shutdown"):
                set_once(omp, "enabled", line == "no shutdown")
            elif line in ("graceful-restart", "no graceful-restart"):
                set_once(omp, "graceful-restart", line == "graceful-restart")
            elif m := re.fullmatch(r"address-family (ipv4|ipv6)", line):
                omp.setdefault("omp-family", {}).setdefault(m[1], {"family": m[1]})
            else:
                return False
            return True
        if len(parents) == 3 and (af := re.fullmatch(r"address-family (ipv4|ipv6)", parents[2])):
            if line.startswith("advertise ") and line.removeprefix("advertise ") in OMP_EXPORTS:
                protocol = line.removeprefix("advertise ").replace(" ", "-")
                set_once(omp["omp-family"][af[1]], "advertise-" + protocol, True)
                return True
            if m := re.fullmatch(r"(no )?advertise (connected|static|bgp)", line):
                cfg = omp["omp-family"][af[1]]
                set_once(cfg, "advertise-" + m[2], not m[1])
                return True
        return False
    if not (interface := re.fullmatch(r"interface (\S+)", parents[1])):
        return False
    cfg = state["transport"][interface[1]]
    if len(parents) == 2:
        if managed_policy.attach(cfg, line):
            return True
        if line == "tunnel-interface":
            cfg.setdefault("tunnel", {})
            return True
        if m := re.fullmatch(r"tloc-extension (\S+)", line):
            set_once(cfg, "tloc-extension", m[1])
            return True
        return False
    if len(parents) != 3 or parents[2] != "tunnel-interface":
        return False
    tunnel = cfg["tunnel"]
    if parse_option(tunnel, line, TUNNEL_NUMBERS, TUNNEL_SWITCHES):
        return True
    if m := re.fullmatch(r"carrier (\S+)", line):
        set_once(tunnel, "carrier", m[1])
    elif m := re.fullmatch(r"color (\S+)( restrict)?", line):
        set_once(tunnel, "color", m[1])
        if m[2]:
            tunnel["restricted"] = True
    elif parse_encapsulation(tunnel, line):
        pass
    elif m := re.fullmatch(r"bind (\S+)", line):
        set_once(tunnel, "bind", m[1])
    elif m := re.fullmatch(r"(no )?allow-service (\S+)", line):
        tunnel.setdefault("service", []).append({"name": m[2], "enabled": not m[1]})
    else:
        return False
    return True


def data(state, *, flow_visibility=False):
    sdwan_bfd.validate(state)
    for name in state.get("tracked", {}):
        if name not in state.get("endpoint-tracker", {}):
            raise ConfigError("Track object requires a matching endpoint tracker")
        state["endpoint-tracker"][name]["tracked"] = True
    wan = {
        key: list(state[key].values()) for key in ("bfd-color", "endpoint-tracker") if key in state
    }
    for key in ("bfd-app-route", "bfd-enhanced-app-route", "bfd-sla-dampening"):
        if key in state:
            wan[key] = state[key]
    for key in ("port-channel-hash", "ipv4-algorithm", "ipv6-algorithm"):
        if key in state:
            wan[key] = state[key]
    if local := managed_policy.data(state):
        wan["managed-policy"] = local
    if state.get("policy-seen") and not (
        local or flow_visibility or "prefix-object" in state or "app-visibility" in state
    ):
        raise ConfigError("Empty cEdge policy fragment")
    if "prefix-object" in state:
        if not state["prefix-object"]:
            raise ConfigError("Expected at least one managed prefix object")
        wan["prefix-object"] = [
            {"kind": k, "name": n, "prefix-entry": entries}
            for (k, n), entries in state["prefix-object"].items()
        ]
    if "app-visibility" in state:
        visibility = state["app-visibility"]
        if not visibility:
            raise ConfigError("Empty application visibility policy")
        wan["app-visibility"] = visibility
    if state.get("multicast-nested") is False:
        raise ConfigError("Empty SD-WAN multicast section")
    if "multicast-vpn" in state:
        wan["multicast-vpn"] = list(state["multicast-vpn"].values())
    if "transport" in state:
        transport = []
        for row in state["transport"].values():
            row = {**row}
            if "tunnel" in row:
                tunnel = {**row["tunnel"]}
                if settings := tunnel.pop("encapsulation-settings", None):
                    if len(settings) == 1 and "weight" not in settings[0]:
                        tunnel["encapsulation"] = settings[0]["type"]
                    else:
                        tunnel["encapsulation-options"] = settings
                row["tunnel"] = tunnel
            transport.append(row)
        wan["transport"] = transport
    if "omp" in state:
        omp = state["omp"].copy()
        if "omp-family" in omp:
            omp["omp-family"] = list(omp["omp-family"].values())
        wan["omp"] = omp
    return wan


def validate_wan(wan):
    sdwan_bfd.validate(wan)
    if "managed-policy" in wan:
        managed_policy.validate(wan["managed-policy"])
    if "multicast-vpn" in wan and not wan["multicast-vpn"]:
        raise ConfigError("Expected managed service VPN multicast settings")
    for row in wan.get("multicast-vpn", []):
        if not is_service_vpn(row["vrf"]) or len(row) == 1:
            raise ConfigError("Expected managed service VPN multicast settings")
        for key in ("replicator", *MULTICAST_SWITCHES):
            if key in row and row[key] is not True:
                raise ConfigError("Only affirmative multicast settings are supported")
        if "replicator-threshold" in row and row.get("replicator") is not True:
            raise ConfigError("A threshold requires a multicast replicator")
    if "app-visibility" in wan:
        visibility = wan["app-visibility"]
        if not visibility:
            raise ConfigError("Empty application visibility policy")
        if visibility.get("enabled") is not True and "enabled" in visibility:
            raise ConfigError("Application visibility can only be enabled in this profile")
        if not set(visibility) <= {"enabled", "ip-visibility"}:
            raise ConfigError("Unsupported application visibility setting")
        if "ip-visibility" in visibility and not visibility["ip-visibility"]:
            raise ConfigError("IP visibility needs an enabled feature")
        if features := visibility.get("ip-visibility"):
            if any(
                key not in {"cxp", "probe-saas"} or value is not True
                for key, value in features.items()
            ):
                raise ConfigError("Unsupported IP visibility feature")
    for af in wan.get("omp", {}).get("omp-family", []):
        for protocol in OMP_EXPORTS:
            key = "advertise-" + protocol.replace(" ", "-")
            if key in af and (
                af[key] is not True or (protocol == "ospf external" and af["family"] != "ipv4")
            ):
                raise ConfigError("Unqualified OMP address family or advertisement form")
    for probe in wan.get("endpoint-tracker", []):
        if probe.get("tracked") is False:
            raise ConfigError("A candidate only models an explicit track object")
        if ip(probe["endpoint-ip"], family=4) != probe["endpoint-ip"]:
            raise ConfigError("Expected a canonical IPv4 endpoint")
    for group in wan.get("bfd-color", []):
        if len(group) < 2:
            raise ConfigError("Expected BFD color settings")
        if "multiplier" in group and not 1 <= group["multiplier"] <= 60:
            raise ConfigError("BFD color multiplier outside supported range")
    for group in wan.get("prefix-object", []):
        family = 6 if "ipv6" in group["kind"] else 4
        for i, entry in enumerate(group["prefix-entry"], start=1):
            if i != entry["position"] or "eq" in entry:
                raise ConfigError("Unsupported managed prefix set form")
            if group["kind"].startswith("data-") and ("ge" in entry or "le" in entry):
                raise ConfigError("Data prefix objects require exact entries")
            validate_rule(entry, family)
    if host := wan.get("config", {}).get("validator"):
        if ":" in host:
            if ip(host, family=6) != host:
                raise ConfigError("Expected a canonical IPv6 Validator address")
        elif re.fullmatch(r"[0-9.]+", host):
            ip(host, family=4)
        elif len(host) > 253 or any(
            not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
            for label in host.split(".")
        ):
            raise ConfigError("Expected a Validator IPv4 address or DNS name")
    for iface in wan.get("transport", []):
        name = iface["name"]
        if "tloc-extension" in iface:
            if "tunnel" in iface or iface["tloc-extension"] == name:
                raise ConfigError("TLOC extension needs a distinct transport")
        elif "tunnel" not in iface and not iface.get("local-access-group"):
            raise ConfigError("Empty SD-WAN transport")
        managed_policy.validate_bindings(iface)
        tunnel = iface.get("tunnel", {})
        if "bind" in tunnel and (
            not re.fullmatch(r"Loopback[0-9]+", name) or tunnel["bind"] == name
        ):
            raise ConfigError("This profile binds a loopback to a distinct physical transport")
        services = tunnel.get("service", [])
        if len(services) > 1 and any(x["name"] == "all" and x["enabled"] for x in services):
            raise ConfigError("Allowing all services overrides individual settings")


def toggle(command, enabled):
    return ("" if enabled else "no ") + command


def lines(wan, *, flow_commands=()):
    result = []
    if (
        wan.get("prefix-object")
        or wan.get("app-visibility")
        or flow_commands
        or wan.get("managed-policy")
    ):
        result.append("policy")
        result.extend(flow_commands)
    if groups := wan.get("prefix-object"):
        result.append(" lists")
        for group in groups:
            result.append(f"  {group['kind']} {group['name']}")
            cmd = "ipv6-prefix" if "ipv6" in group["kind"] else "ip-prefix"
            result.extend("   " + cmd + " " + clause(entry) for entry in group["prefix-entry"])
            result.append("  !")
    if local := wan.get("managed-policy"):
        result.extend(managed_policy.lines(local))
    if visibility := wan.get("app-visibility"):
        if visibility.get("enabled"):
            result.append(" app-visibility")
        if features := visibility.get("ip-visibility"):
            result.append(" ip visibility features")
            for name in ("cxp", "probe-saas"):
                if name in features:
                    result.append(f"  {name} enable")
    if result:
        result.append("!")
    result.extend(sdwan_bfd.lines(wan))
    for row in wan.get("bfd-color", []):
        result.append("bfd color " + row["color"])
        result.extend(
            " " + s
            for s in option_lines(row, ("hello-interval", "multiplier"), ("pmtu-discovery",))
        )
        result.append("!")
    for row in wan.get("endpoint-tracker", []):
        result.extend(["endpoint-tracker " + row["name"], " tracker-type static-route"])
        target = " endpoint-ip " + row["endpoint-ip"]
        if "protocol" in row:
            target += f" {row['protocol']} {row['port']}"
        result.append(target)
        result.extend(" " + s for s in option_lines(row, PROBE_NUMBERS))
        result.append("!")
        if row.get("tracked"):
            result.append(f"track {row['name']} endpoint-tracker")
    if "port-channel-hash" in wan:
        result.append("port-channel load-balance-hash-algo sdwan")
    if not any(
        key in wan
        for key in ("transport", "omp", "multicast-vpn", "ipv4-algorithm", "ipv6-algorithm")
    ):
        return result
    result.append("sdwan")
    for family, key in (("ip", "ipv4-algorithm"), ("ipv6", "ipv6-algorithm")):
        if key in wan:
            result.append(f" {family} load-sharing algorithm {wan[key]}")
    if vpns := wan.get("multicast-vpn"):
        # IOS XE documentation presents the address-family mode both ways.
        # Retain the documented CLI-template form for MSDP-only VPNs.
        nested = [row for row in vpns if row.get("replicator")]
        if nested:
            result.append(" multicast")
            for row in nested:
                result.append(f"  address-family ipv4 vrf {row['vrf']}")
                command = "   replicator"
                if "replicator-threshold" in row:
                    command += f" threshold {row['replicator-threshold']}"
                result.append(command)
                result.extend("   " + key for key in MULTICAST_SWITCHES if row.get(key))
                result.append("  !")
            result.append(" !")
        for row in vpns:
            if not row.get("replicator"):
                result.append(f" multicast address-family ipv4 vrf {row['vrf']}")
                result.extend("  " + key for key in MULTICAST_SWITCHES if row.get(key))
                result.append(" !")
    for iface in wan.get("transport", []):
        result.append(" interface " + iface["name"])
        result.extend(managed_policy.attachment_lines(iface))
        if dest := iface.get("tloc-extension"):
            result.append("  tloc-extension " + dest)
        elif "tunnel" in iface:
            tunnel = iface["tunnel"]
            result.append("  tunnel-interface")
            if encapsulation := tunnel.get("encapsulation"):
                result.append(f"   encapsulation {encapsulation}")
            for option in tunnel.get("encapsulation-options", []):
                command = "   encapsulation " + option["type"]
                if "weight" in option:
                    command += f" weight {option['weight']}"
                result.append(command)
            for name in ("color", "bind", "carrier"):
                if name in tunnel:
                    suffix = " restrict" if name == "color" and tunnel.get("restricted") else ""
                    result.append(f"   {name} {tunnel[name]}{suffix}")
            result.extend("   " + s for s in option_lines(tunnel, TUNNEL_NUMBERS, TUNNEL_SWITCHES))
            for svc in tunnel.get("service", []):
                result.append("   " + toggle("allow-service " + svc["name"], svc["enabled"]))
            result.append("  !")
        result.append(" !")
    if "omp" in wan:
        omp = wan["omp"]
        result.append(" omp")
        if "enabled" in omp:
            result.append("  " + toggle("shutdown", not omp["enabled"]))
        if "graceful-restart" in omp:
            result.append("  " + toggle("graceful-restart", omp["graceful-restart"]))
        result.extend("  " + s for s in option_lines(omp, OMP_LIMITS))
        for af in omp.get("omp-family", []):
            result.append("  address-family " + af["family"])
            for protocol in ("connected", "static", "bgp"):
                if "advertise-" + protocol in af:
                    result.append(
                        "   " + toggle("advertise " + protocol, af["advertise-" + protocol])
                    )
            for protocol in OMP_EXPORTS:
                if af.get("advertise-" + protocol.replace(" ", "-")):
                    result.append("   advertise " + protocol)
            result.append("  !")
        result.append(" !")
    return result + ["!"]
