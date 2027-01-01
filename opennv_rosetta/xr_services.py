"""IOS XR Ethernet flow points, bridge attachments and Ethernet pseudowires."""

import ipaddress
import re

from . import xr_etree
from .model import ConfigError
from .static_fdb import normalize_mac
from .xr_interfaces import BUNDLE, ETHERNET, SUBINTERFACE, bvi_name, normalize_name

PROFILES = {"iosxr"}
PHYSICAL = re.compile(ETHERNET)
BRIDGE_PORT = re.compile(rf"(?:{ETHERNET}|{BUNDLE})")
PORT = re.compile(rf"(?:{ETHERNET}|{BUNDLE}){SUBINTERFACE}")
NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,31}")


def require(ok):
    if not ok:
        raise ConfigError("Invalid or ambiguous IOS XR Ethernet service")


def consume(config, line):
    """Handle L2-specific encapsulation before ordinary routed subinterface syntax."""
    efp = config["xr-efp"]
    if line == "encapsulation untagged":
        require("match" not in efp)
        efp["match"] = "untagged"
    elif tags := re.fullmatch(
        r"encapsulation dot1q ([1-9][0-9]{0,3})(?:-([1-9][0-9]{0,3})| second-dot1q ([1-9][0-9]{0,3})|( exact))?",
        line,
    ):
        require("match" not in efp)
        efp.update({"match": "dot1q", "outer-id": int(tags[1])})
        if tags[2]:
            efp["outer-end"] = int(tags[2])
        if tags[3]:
            efp["inner-id"] = int(tags[3])
        if tags[4]:
            efp["exact"] = True
    elif tags := re.fullmatch(
        r"dot1q vlan ([1-9][0-9]{0,3})(?: vlan (any|[1-9][0-9]{0,3}))?", line
    ):
        require("match" not in efp)
        efp.update({"match": "dot1q", "outer-id": int(tags[1]), "ncs6k-dot1q-vlan": True})
        if tags[2] == "any":
            efp["ncs6k-inner-any"] = True
        elif tags[2]:
            efp["inner-id"] = int(tags[2])
    elif pop := re.fullmatch(r"rewrite ingress tag pop ([12]) symmetric", line):
        require("pop" not in efp and efp.get("match") == "dot1q")
        efp["pop"] = int(pop[1])
    elif line.startswith(("encapsulation ", "rewrite ", "dot1q ")):
        require(False)
    else:
        return False
    return True


def lines(efp):
    if efp["match"] == "untagged":
        return [" encapsulation untagged"]
    if efp.get("ncs6k-dot1q-vlan"):
        value = f" dot1q vlan {efp['outer-id']}"
        if "inner-id" in efp:
            value += f" vlan {efp['inner-id']}"
        elif efp.get("ncs6k-inner-any"):
            value += " vlan any"
        return [value]
    value = f" encapsulation dot1q {efp['outer-id']}"
    if "outer-end" in efp:
        value += f"-{efp['outer-end']}"
    if "inner-id" in efp:
        value += f" second-dot1q {efp['inner-id']}"
    if efp.get("exact"):
        value += " exact"
    result = [value]
    if "pop" in efp:
        result.append(f" rewrite ingress tag pop {efp['pop']} symmetric")
    return result


def validate_cfm(rows, oam, services=None, storms=None, snooping=None, mac_acl=None):
    local = {item["name"] for item in oam.get("oam-port", []) if oam.get("profile") == "iosxr"}
    bound = {
        item["interface"]
        for item in (services or {}).get("ethernet-service", [])
        if item["kind"] == "bridge" and BRIDGE_PORT.fullmatch(item["interface"])
    }
    services_by_port = {
        item["interface"]: (item["group"], item["name"])
        for item in (services or {}).get("ethernet-service", [])
        if item["kind"] == "bridge"
    }
    storm_ports = set()
    for group in (storms or {}).get("bridge-group", []):
        for domain in group["bridge-domain"]:
            for item in domain["attachment-circuit"]:
                name = item["interface"]
                key = (group["name"], domain["name"])
                require(name not in storm_ports and services_by_port.get(name, key) == key)
                storm_ports.add(name)
                services_by_port[name] = key
    bound.update(storm_ports)
    for group in (snooping or {}).get("bridge-group", []):
        for domain in group["bridge-domain"]:
            key = (group["name"], domain["name"])
            for item in domain["attachment-circuit"]:
                name = item["interface"]
                require(services_by_port.get(name, key) == key)
                bound.add(name)
    mac_ports = {
        row["interface"]
        for row in (mac_acl or {}).get("mac-binding", [])
        if mac_acl["profile"] == "iosxr"
    }
    bound.update(mac_ports)
    physical = set()
    parents = {row["name"].rsplit(".", 1)[0] for row in rows if "." in row["name"]}
    for row in rows:
        name, cfg = row["name"], row["config"]
        if "xr-l2transport" in cfg:
            require(BRIDGE_PORT.fullmatch(name) and cfg["xr-l2transport"] is True)
            allowed = {
                "name",
                "xr-l2transport",
                "description",
                "xr-frame-mtu",
                "enabled",
                "access-group",
            }
            if groups := cfg.get("access-group"):
                require(all(group["platform"] == "iosxr" for group in groups))
                bound.add(name)
            if name.startswith("Bundle-Ether"):
                allowed.add("iosxr-bundle")
            require(not set(cfg) - allowed)
            require(name not in parents)
            physical.add(name)
    require(local <= physical <= local | bound)
    for binding in (mac_acl or {}).get("mac-binding", []):
        if binding["direction"] == "out":
            require(binding["interface"] in physical)


def validate_routed_pairs(device):
    """Check XR Layer 3 double-tag classifiers against other routed and L2 services."""
    from bisect import bisect_left

    entries = device.get("interfaces", {}).get("interface", [])
    routed = {r["name"] for r in entries if "xr-outer-tag" in r["config"].get("dot1q", {})}
    if not routed:
        return
    require(
        not routed.intersection(
            link["name"] for link in device.get("mpls", {}).get("interface", [])
        )
    )
    inner_ranges = {}
    outer_tags = {}
    outer_ranges = []
    for row in entries:
        name, cfg = row["name"], row["config"]
        parent = name.rsplit(".", 1)[0]
        tags = cfg.get("dot1q", cfg.get("xr-efp", {}))
        if "outer-id" not in tags:
            continue
        protocol = tags.get("xr-outer-tag", "dot1q")
        start = tags["outer-id"]
        if "inner-id" in tags:
            inner = tags["inner-id"]
            inner_ranges.setdefault((parent, protocol, start), []).append(
                (inner, tags.get("xr-inner-end", inner))
            )
            if name in routed:
                outer_tags.setdefault((parent, protocol), set()).add(start)
        else:
            outer_ranges.append((parent, protocol, start, tags.get("outer-end", start)))
    for (parent, protocol, outer), spans in inner_ranges.items():
        if outer not in outer_tags.get((parent, protocol), ()):
            continue
        last = 0
        for start, stop in sorted(spans):
            require(start > last)
            last = stop
    ordered = {key: sorted(tags) for key, tags in outer_tags.items()}
    for parent, protocol, start, stop in outer_ranges:
        group = ordered.get((parent, protocol), ())
        i = bisect_left(group, start)
        require(i == len(group) or group[i] > stop)


def validate_interfaces(rows, services):
    efps = set()
    matches = {}
    for row in rows:
        name, cfg = row["name"], row["config"]
        if "xr-efp" not in cfg:
            continue
        require(
            PORT.fullmatch(name)
            and not set(cfg) - {"name", "xr-efp", "description", "xr-frame-mtu", "enabled"}
        )
        efps.add(name)
        parent = name.rsplit(".", 1)[0]
        efp = cfg["xr-efp"]
        if efp["match"] == "untagged":
            require(set(efp) == {"match"})
            start, end, inner = 0, 0, None
        else:
            require("outer-id" in efp)
            start = efp["outer-id"]
            end = efp.get("outer-end", start)
            inner = efp.get("inner-id")
            if "ncs6k-dot1q-vlan" in efp:
                require(
                    efp["ncs6k-dot1q-vlan"] is True
                    and name.startswith(("GigabitEthernet", "TenGigE", "Bundle-Ether"))
                    and int(name.rsplit(".", 1)[1]) <= 4095
                    and not set(efp)
                    - {"match", "outer-id", "ncs6k-dot1q-vlan", "inner-id", "ncs6k-inner-any"}
                    and 1 <= start <= 4094
                    and (inner is None or 1 <= inner <= 4094)
                )
            if "ncs6k-inner-any" in efp:
                # A wildcard occupies the whole outer-tag match for overlap checks.
                require(
                    efp["ncs6k-inner-any"] is True and efp.get("ncs6k-dot1q-vlan") and inner is None
                )
            if "outer-end" in efp:
                require(end > start and inner is None and "pop" not in efp)
            if "exact" in efp:
                require(efp["exact"] is True and inner is None and "outer-end" not in efp)
            if efp.get("pop") == 2:
                require(inner is not None)
        matches.setdefault(parent, []).append((start, end, inner))
    # A range or single-tag rule can shadow a more specific QinQ match.
    # Sort by outer tag and reject overlaps without expanding VLAN ranges.
    for group in matches.values():
        prior_end = -1
        inner_ids = set()
        for start, end, inner in sorted(group, key=lambda entry: entry[0]):
            if start > prior_end:
                inner_ids.clear()
            else:
                require(
                    start == end == prior_end
                    and inner is not None
                    and None not in inner_ids
                    and inner not in inner_ids
                )
            prior_end = end
            inner_ids.add(inner)
    # Preserve the existing EFP consistency check when configuring local
    # attachments together with their service bindings. Standalone service
    # fragments may refer to EFPs supplied elsewhere; check_references()
    # identifies those unresolved references.
    declared = {row["name"]: row["config"] for row in rows}
    for attachment in services.get("ethernet-service", []):
        name = attachment["interface"]
        if BRIDGE_PORT.fullmatch(name):
            # A new full-port attachment is distinguished from a storm-only
            # attachment by its explicit local transport interface.
            require(name in declared and declared[name].get("xr-l2transport") is True)
        else:
            require(name in efps or (not efps and name not in declared))

    for row in services.get("xr-bridge-settings", []):
        name = row.get("routed-interface")
        if name and name in declared:
            cfg = declared[name]
            require(not cfg.keys() & {"xr-efp", "xr-l2transport", "dot1q", "mode", "channel-group"})


def _name(value):
    require(isinstance(value, str) and NAME.fullmatch(value) is not None)


def _endpoint(row, peers):
    address, pw_id = row.get("neighbor"), row.get("pw-id")
    require(isinstance(address, str) and type(pw_id) is int and 1 <= pw_id <= 4294967295)
    try:
        peer = ipaddress.IPv4Address(address)
    except ValueError as exc:
        raise ConfigError("Invalid Ethernet pseudowire peer") from exc
    require(
        not (
            peer.is_multicast
            or peer.is_unspecified
            or peer.is_loopback
            or peer.is_reserved
            or peer.is_link_local
        )
    )
    endpoint = (peer, pw_id)
    require(endpoint not in peers)
    peers.add(endpoint)


def _pseudowire(row, peers, *, backup=False, explicit_ipv4=False, split_horizon=False):
    _endpoint(row, peers)
    if "pw-class" in row:
        _name(row["pw-class"])
    if "neighbor-ipv4" in row:
        require(explicit_ipv4 and row["neighbor-ipv4"] is True)
    if "split-horizon" in row:
        require(split_horizon and row["split-horizon"] is True)
    if "backup" in row:
        require(backup and isinstance(row["backup"], dict))
        standby = row["backup"]
        require(set(standby) == {"neighbor", "pw-id"})
        _endpoint(standby, peers)


def _static_mac(value):
    require(
        isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{1,4}(?:\.[0-9a-fA-F]{1,4}){2}", value)
    )
    return normalize_mac(".".join(part.zfill(4) for part in value.split(".")))


def _static_entries(values, seen, domain):
    require(isinstance(values, list) and bool(values))
    for address in values:
        require(address == _static_mac(address))
        key = (*domain, address)
        require(key not in seen)
        seen.add(key)


def _validate_bridge_settings(rows, static):
    domains, bvis = set(), set()
    common = {"group", "bridge-domain"}
    options = {
        "routed-interface",
        "flooding",
        "mtu",
        "shutdown",
        "mac-learning-disabled",
        "mac-aging-time",
        "static-mac-drop",
    }
    for row in rows:
        require(
            isinstance(row, dict)
            and common <= set(row) <= common | options
            and bool(options & set(row))
        )
        _name(row["group"])
        _name(row["bridge-domain"])
        domain = (row["group"], row["bridge-domain"])
        require(domain not in domains)
        domains.add(domain)
        if "routed-interface" in row:
            bvi = bvi_name(row["routed-interface"])
            require(bvi not in bvis)
            bvis.add(bvi)
        if "flooding" in row:
            require(row["flooding"] in ("disable", "unknown-unicast-disable"))
        for flag in ("shutdown", "mac-learning-disabled"):
            if flag in row:
                require(row[flag] is True)
        for field, low, high in (("mtu", 46, 65535), ("mac-aging-time", 300, 30000)):
            if field in row:
                require(type(row[field]) is int and low <= row[field] <= high)
        if "static-mac-drop" in row:
            _static_entries(row["static-mac-drop"], static, domain)


def validate(data):
    collections = {
        "ethernet-service",
        "vpls-vfi",
        "vpls-access-pw",
        "xr-pw-class",
        "xr-bridge-settings",
    }
    require(
        isinstance(data, dict)
        and data.get("profile") == "iosxr"
        and set(data) <= collections | {"profile"}
        and any(key in data for key in collections)
    )
    for key in collections & set(data):
        require(isinstance(data[key], list) and bool(data[key]))
    ports, peers, circuits, bridges, classes = set(), set(), set(), set(), set()
    vfi_names = set()
    static = set()
    for row in data.get("ethernet-service", []):
        require(isinstance(row, dict) and {"kind", "interface", "name", "group"} <= set(row))
        name = row["interface"]
        require(
            isinstance(name, str)
            and normalize_name(name) == name
            and (PORT.fullmatch(name) or (row["kind"] == "bridge" and BRIDGE_PORT.fullmatch(name)))
            and name not in ports
        )
        ports.add(name)
        _name(row["group"])
        _name(row["name"])
        common = {"kind", "interface", "name", "group"}
        if row["kind"] == "bridge":
            require(
                set(row)
                <= common
                | {"attachment-security", "split-horizon", "static-mac-address", "etree-role"}
            )
            if "static-mac-address" in row:
                _static_entries(row["static-mac-address"], static, (row["group"], row["name"]))
            if "attachment-security" in row:
                validate_attachment_security(row["attachment-security"])
            if "split-horizon" in row:
                require(row["split-horizon"] is True)
            if "etree-role" in row:
                require(row["etree-role"] == "leaf")
            continue
        require(row["kind"] == "pseudowire")
        require(set(row) <= common | {"neighbor", "pw-id", "pw-class", "backup", "neighbor-ipv4"})
        circuit = (row["group"], row["name"])
        require(circuit not in circuits)
        circuits.add(circuit)
        _pseudowire(row, peers, backup=True, explicit_ipv4=True)
    for row in data.get("vpls-vfi", []):
        require(
            isinstance(row, dict)
            and {"group", "bridge-domain", "name", "vpls-pw"} <= set(row)
            and set(row) <= {"group", "bridge-domain", "name", "vpls-pw", "shutdown"}
        )
        for key in ("group", "bridge-domain", "name"):
            _name(row[key])
        bridge = (row["group"], row["bridge-domain"])
        require(bridge not in bridges and row["name"] not in vfi_names)
        bridges.add(bridge)
        vfi_names.add(row["name"])
        if "shutdown" in row:
            require(row["shutdown"] is True)
        require(isinstance(row["vpls-pw"], list) and bool(row["vpls-pw"]))
        for peer in row["vpls-pw"]:
            require(
                isinstance(peer, dict)
                and set(peer) <= {"neighbor", "pw-id", "pw-class", "static-mac-address"}
            )
            _pseudowire(peer, peers)
            if "static-mac-address" in peer:
                _static_entries(peer["static-mac-address"], static, bridge)
    for row in data.get("vpls-access-pw", []):
        require(
            isinstance(row, dict)
            and {"group", "bridge-domain"} <= set(row)
            and set(row)
            <= {
                "group",
                "bridge-domain",
                "neighbor",
                "pw-id",
                "pw-class",
                "split-horizon",
                "backup",
                "static-mac-address",
            }
        )
        _name(row["group"])
        _name(row["bridge-domain"])
        _pseudowire(row, peers, backup=True, split_horizon=True)
        if "static-mac-address" in row:
            _static_entries(row["static-mac-address"], static, (row["group"], row["bridge-domain"]))
    _validate_bridge_settings(data.get("xr-bridge-settings", []), static)
    for row in data.get("xr-pw-class", []):
        require(
            isinstance(row, dict)
            and {"name", "encapsulation"} <= set(row)
            and set(row) <= {"name", "encapsulation", "protocol"}
        )
        _name(row["name"])
        require(row["name"] not in classes and row["encapsulation"] == "mpls")
        classes.add(row["name"])
        if "protocol" in row:
            require(row["protocol"] == "ldp")


def validate_attachment_security(data):
    require(isinstance(data, dict) and data)
    require(set(data) <= {"mac-limit", "dynamic-arp-inspection", "ip-source-guard"})
    if "mac-limit" in data:
        row = data["mac-limit"]
        require(isinstance(row, dict) and set(row) <= {"maximum", "action", "notification"})
        require(type(row.get("maximum")) is int and 1 <= row["maximum"] <= 512000)
        require(row.get("action", "no-flood") in {"flood", "no-flood", "shutdown"})
        require(row.get("notification", "none") in {"both", "none", "trap"})
    if "dynamic-arp-inspection" in data:
        row = data["dynamic-arp-inspection"]
        require(isinstance(row, dict) and set(row) <= {"logging", "address-validation"})
        require("logging" not in row or row["logging"] is True)
        require("logging" in row or "address-validation" in row)
        if "address-validation" in row:
            checks = row["address-validation"]
            require(
                isinstance(checks, dict)
                and set(checks) <= {"src-mac", "dst-mac", "ipv4"}
                and checks
                and all(value is True for value in checks.values())
            )
    if "ip-source-guard" in data:
        row = data["ip-source-guard"]
        require(isinstance(row, dict) and set(row) <= {"logging"})
        require("logging" not in row or row["logging"] is True)


def _attachment_security_lines(security):
    output = []
    if "mac-limit" in security:
        limit = security["mac-limit"]
        output.extend(["    mac", "     limit", f"      maximum {limit['maximum']}"])
        if "action" in limit:
            output.append(f"      action {limit['action']}")
        if "notification" in limit:
            output.append(f"      notification {limit['notification']}")
    if "dynamic-arp-inspection" in security:
        dai = security["dynamic-arp-inspection"]
        output.append("    dynamic-arp-inspection")
        if dai.get("logging"):
            output.append("     logging")
        if "address-validation" in dai:
            output.append("     address-validation")
            for check in ("src-mac", "dst-mac", "ipv4"):
                if check in dai["address-validation"]:
                    output.append(f"      {check}")
    if "ip-source-guard" in security:
        ipsg = security["ip-source-guard"]
        output.append("    ip-source-guard")
        if ipsg.get("logging"):
            output.append("     logging")
    return output


class Projection:
    """The multicast handler dispatches the common l2vpn and bridge headings."""

    def __init__(self, profile):
        require(profile == "iosxr")
        self.circuits = {}
        self.bridges = []
        self.group = None
        self._pending_mac = set()
        self.vfis = {}
        self.access_pws = {}
        self.pw_classes = {}
        self.pseudowires = {}
        self.bridge_settings = {}
        self._mac_headers = set()
        self._pending_domain_mac = set()
        self._pending_aging = set()
        self._storm_only = set()

    def prepare(self, statements):
        """Keep storm-only attachment sections in their original projection."""
        for index, statement in enumerate(statements):
            parents = statement.parents
            if not (
                len(parents) == 3
                and parents[0] == "l2vpn"
                and parents[1].startswith("bridge group ")
                and parents[2].startswith("bridge-domain ")
                and statement.command.startswith("interface ")
                and PHYSICAL.fullmatch(normalize_name(statement.command[10:]))
            ):
                continue
            header = (*parents, statement.command)
            first = index + 1
            end = first
            while end < len(statements) and statements[end].parents[:4] == header:
                end += 1
            if end > first and all(
                child.parents == header and child.command.startswith("storm-control ")
                for child in statements[first:end]
            ):
                self._storm_only.add(statement.index)

    def _bridge(self, parents):
        if (
            len(parents) < 4
            or parents[0] != "l2vpn"
            or not parents[1].startswith("bridge group ")
            or not parents[2].startswith("bridge-domain ")
            or not parents[3].startswith("interface ")
        ):
            return None
        group = parents[1][13:]
        name = parents[2][14:]
        interface = normalize_name(parents[3][10:])
        for row in self.bridges:
            if row["group"] == group and row["name"] == name and row["interface"] == interface:
                return row
        return None

    @staticmethod
    def _security(row):
        return row.setdefault("attachment-security", {})

    @staticmethod
    def _neighbor(line, *, explicit_ipv4=False):
        family = r"(ipv4 )?" if explicit_ipv4 else r"()"
        match = re.fullmatch(r"neighbor " + family + r"(\S+) pw-id ([1-9][0-9]{0,9})", line)
        require(match is not None)
        row = {"neighbor": match[2], "pw-id": int(match[3])}
        if match[1]:
            row["neighbor-ipv4"] = True
        return row

    def _pw_children(self, parents, line):
        row, kind = self.pseudowires[parents]
        if match := re.fullmatch(r"pw-class (\S+)", line):
            require("pw-class" not in row)
            row["pw-class"] = match[1]
        elif line.startswith("backup neighbor "):
            require(kind in {"xconnect", "access"} and "backup" not in row)
            row["backup"] = self._neighbor(line.removeprefix("backup "))
        elif line == "split-horizon group":
            require(kind == "access" and "split-horizon" not in row)
            row["split-horizon"] = True
        elif match := re.fullmatch(r"static-mac-address (\S+)", line):
            require(kind in {"access", "vfi"})
            row.setdefault("static-mac-address", []).append(_static_mac(match[1]))
        else:
            require(False)
        return True

    def _vpls(self, parents, line):
        if (
            len(parents) == 3
            and parents[1].startswith("bridge group ")
            and parents[2].startswith("bridge-domain ")
        ):
            bridge = {"group": parents[1][13:], "bridge-domain": parents[2][14:]}
            if line.startswith("vfi "):
                key = (*parents, line)
                require(key not in self.vfis)
                self.vfis[key] = {**bridge, "name": line[4:], "vpls-pw": []}
                return True
            if line.startswith("neighbor "):
                key = (*parents, line)
                require(key not in self.access_pws)
                row = {**bridge, **self._neighbor(line)}
                self.access_pws[key] = row
                self.pseudowires[key] = (row, "access")
                return True
        if parents in self.vfis:
            row = self.vfis[parents]
            if line == "shutdown":
                require("shutdown" not in row)
                row["shutdown"] = True
                return True
            if line.startswith("neighbor "):
                key = (*parents, line)
                require(key not in self.pseudowires)
                peer = self._neighbor(line)
                row["vpls-pw"].append(peer)
                self.pseudowires[key] = (peer, "vfi")
                return True
            require(False)
        return False

    def _pw_class(self, parents, line):
        if parents == ("l2vpn",) and line.startswith("pw-class "):
            key = (*parents, line)
            require(key not in self.pw_classes)
            self.pw_classes[key] = {"name": line[9:]}
            return True
        if parents in self.pw_classes:
            row = self.pw_classes[parents]
            require(line == "encapsulation mpls" and "encapsulation" not in row)
            row["encapsulation"] = "mpls"
            return True
        if parents[:-1] in self.pw_classes and parents[-1] == "encapsulation mpls":
            row = self.pw_classes[parents[:-1]]
            require(line == "protocol ldp" and "protocol" not in row)
            row["protocol"] = "ldp"
            return True
        return False

    def _settings_row(self, parents):
        key = (parents[1][13:], parents[2][14:])
        return self.bridge_settings.setdefault(key, {"group": key[0], "bridge-domain": key[1]})

    def _bridge_settings(self, parents, line):
        if (
            len(parents) < 3
            or not parents[1].startswith("bridge group ")
            or not parents[2].startswith("bridge-domain ")
        ):
            return False
        base = parents[:3]
        if parents == base:
            if line.startswith("routed interface "):
                row = self._settings_row(base)
                require("routed-interface" not in row)
                row["routed-interface"] = bvi_name(normalize_name(line[17:]))
                return True
            if match := re.fullmatch(r"flooding (disable|unknown-unicast disable)", line):
                row = self._settings_row(base)
                require("flooding" not in row)
                row["flooding"] = match[1].replace(" ", "-")
                return True
            if match := re.fullmatch(r"mtu ([1-9][0-9]{0,4})", line):
                row = self._settings_row(base)
                require("mtu" not in row)
                row["mtu"] = int(match[1])
                return True
            if line == "shutdown":
                row = self._settings_row(base)
                require("shutdown" not in row)
                row["shutdown"] = True
                return True
            if line == "mac":
                require(base not in self._mac_headers)
                self._settings_row(base)
                self._mac_headers.add(base)
                self._pending_domain_mac.add(base)
                return True
        if parents == base + ("mac",):
            require(base in self._mac_headers)
            row = self._settings_row(base)
            if line == "learning disable":
                require("mac-learning-disabled" not in row)
                row["mac-learning-disabled"] = True
            elif line == "aging":
                require(base not in self._pending_aging and "mac-aging-time" not in row)
                self._pending_aging.add(base)
            elif match := re.fullmatch(r"static-address (\S+) drop", line):
                row.setdefault("static-mac-drop", []).append(_static_mac(match[1]))
            else:
                require(False)
            self._pending_domain_mac.discard(base)
            return True
        if parents == base + ("mac", "aging"):
            match = re.fullmatch(r"time ([1-9][0-9]{0,4})", line)
            require(match is not None and base in self._pending_aging)
            self._settings_row(base)["mac-aging-time"] = int(match[1])
            self._pending_aging.remove(base)
            return True
        return False

    def consume(self, statement):
        parents, line = statement.parents, statement.command
        if not parents or parents[0] != "l2vpn":
            return False
        if (
            len(parents) == 3
            and parents[1].startswith("bridge group ")
            and parents[2].startswith("bridge-domain ")
        ):
            if line.startswith("interface "):
                interface = normalize_name(line[10:])
                if PORT.fullmatch(interface) or BRIDGE_PORT.fullmatch(interface):
                    if statement.index in self._storm_only:
                        return False
                    self.bridges.append(
                        {
                            "kind": "bridge",
                            "group": parents[1][13:],
                            "name": parents[2][14:],
                            "interface": interface,
                        }
                    )
                    return True
        if self._bridge_settings(parents, line):
            return True
        bridge = self._bridge(parents)
        if bridge is not None:
            security = bridge.get("attachment-security", {})
            base = parents[:4]
            pending_key = (bridge["group"], bridge["name"], bridge["interface"])
            if parents == (*base, "etree"):
                return xr_etree.consume(bridge, line, nested=True)
            if parents == base:
                if xr_etree.consume(bridge, line):
                    return True
                if match := re.fullmatch(r"static-mac-address (\S+)", line):
                    bridge.setdefault("static-mac-address", []).append(_static_mac(match[1]))
                    return True
                if line == "split-horizon group":
                    require("split-horizon" not in bridge)
                    bridge["split-horizon"] = True
                    return True
                if line == "mac":
                    require(pending_key not in self._pending_mac and "mac-limit" not in security)
                    self._pending_mac.add(pending_key)
                    return True
                if line == "dynamic-arp-inspection":
                    require("dynamic-arp-inspection" not in security)
                    self._security(bridge)["dynamic-arp-inspection"] = {}
                    return True
                if line == "ip-source-guard":
                    require("ip-source-guard" not in security)
                    self._security(bridge)["ip-source-guard"] = {}
                    return True
            if parents == base + ("mac",):
                if line == "limit":
                    require(pending_key in self._pending_mac and "mac-limit" not in security)
                    self._pending_mac.remove(pending_key)
                    self._security(bridge)["mac-limit"] = {}
                    return True
            if parents == base + ("mac", "limit"):
                limit = self._security(bridge).setdefault("mac-limit", {})
                if match := re.fullmatch(r"maximum ([1-9][0-9]{0,5})", line):
                    require("maximum" not in limit)
                    limit["maximum"] = int(match[1])
                    return True
                if match := re.fullmatch(r"action (flood|no-flood|shutdown)", line):
                    require("action" not in limit)
                    limit["action"] = match[1]
                    return True
                if match := re.fullmatch(r"notification (both|none|trap)", line):
                    require("notification" not in limit)
                    limit["notification"] = match[1]
                    return True
                require(False)
            if parents == base + ("dynamic-arp-inspection",):
                dai = self._security(bridge).setdefault("dynamic-arp-inspection", {})
                if line == "logging":
                    require("logging" not in dai)
                    dai["logging"] = True
                    return True
                if line == "address-validation":
                    require("address-validation" not in dai)
                    dai["address-validation"] = {}
                    return True
                require(False)
            if parents == base + ("dynamic-arp-inspection", "address-validation"):
                checks = (
                    self._security(bridge)
                    .setdefault("dynamic-arp-inspection", {})
                    .setdefault("address-validation", {})
                )
                if line in {"src-mac", "dst-mac", "ipv4"}:
                    require(line not in checks)
                    checks[line] = True
                    return True
                require(False)
            if parents == base + ("ip-source-guard",):
                ipsg = self._security(bridge).setdefault("ip-source-guard", {})
                if line == "logging":
                    require("logging" not in ipsg)
                    ipsg["logging"] = True
                    return True
                require(False)
        if parents in self.pseudowires:
            return self._pw_children(parents, line)
        if self._pw_class(parents, line) or self._vpls(parents, line):
            return True
        if len(parents) == 1 and line.startswith("xconnect group "):
            require(self.group is None)
            self.group = line
            return True
        if (
            len(parents) == 2
            and parents[1].startswith("xconnect group ")
            and line.startswith("p2p ")
        ):
            require(self.group in (None, parents[1]))
            self.group = None
            key = (*parents, line)
            require(key not in self.circuits)
            self.circuits[key] = {
                "kind": "pseudowire",
                "group": parents[1].removeprefix("xconnect group "),
                "name": line[4:],
            }
            return True
        if parents not in self.circuits:
            return False
        row = self.circuits[parents]
        if line.startswith("interface "):
            require("interface" not in row)
            row["interface"] = normalize_name(line[10:])
        elif line.startswith("neighbor "):
            require("neighbor" not in row)
            row.update(self._neighbor(line, explicit_ipv4=True))
            self.pseudowires[(*parents, line)] = (row, "xconnect")
        else:
            require(False)
        return True

    def data(self):
        require(self.group is None)
        require(not self._pending_mac and not self._pending_domain_mac and not self._pending_aging)
        collections = {
            "ethernet-service": self.bridges + list(self.circuits.values()),
            "vpls-vfi": list(self.vfis.values()),
            "vpls-access-pw": list(self.access_pws.values()),
            "xr-pw-class": list(self.pw_classes.values()),
            "xr-bridge-settings": list(self.bridge_settings.values()),
        }
        data = {key: rows for key, rows in collections.items() if rows}
        if data:
            candidate = {"profile": "iosxr", **data}
            validate(candidate)
            return candidate
        return None


def _pw_lines(row, indent):
    prefix = " " * indent
    family = "ipv4 " if row.get("neighbor-ipv4") else ""
    result = [f"{prefix}neighbor {family}{row['neighbor']} pw-id {row['pw-id']}"]
    if "pw-class" in row:
        result.append(f"{prefix} pw-class {row['pw-class']}")
    if row.get("split-horizon"):
        result.append(f"{prefix} split-horizon group")
    for address in row.get("static-mac-address", []):
        result.append(f"{prefix} static-mac-address {address}")
    if standby := row.get("backup"):
        result.append(f"{prefix} backup neighbor {standby['neighbor']} pw-id {standby['pw-id']}")
    return result


def render(profile, data):
    require(profile == "iosxr")
    validate(data)
    output = ["l2vpn"]
    for row in data.get("xr-pw-class", []):
        output.extend([f" pw-class {row['name']}", "  encapsulation mpls"])
        if row.get("protocol"):
            output.append("   protocol ldp")
    for row in data.get("ethernet-service", []):
        if row["kind"] == "bridge":
            output.extend([f" bridge group {row['group']}", f"  bridge-domain {row['name']}"])
        else:
            output.extend([f" xconnect group {row['group']}", f"  p2p {row['name']}"])
        output.append(f"   interface {row['interface']}")
        output.extend(xr_etree.lines(row, 4))
        if row["kind"] == "bridge" and row.get("split-horizon"):
            output.append("    split-horizon group")
        if "attachment-security" in row:
            output.extend(_attachment_security_lines(row["attachment-security"]))
        for address in row.get("static-mac-address", []):
            output.append(f"    static-mac-address {address}")
        if "neighbor" in row:
            output.extend(_pw_lines(row, 3))
    for row in data.get("vpls-access-pw", []):
        output.extend([f" bridge group {row['group']}", f"  bridge-domain {row['bridge-domain']}"])
        output.extend(_pw_lines(row, 3))
    for row in data.get("vpls-vfi", []):
        output.extend(
            [
                f" bridge group {row['group']}",
                f"  bridge-domain {row['bridge-domain']}",
                f"   vfi {row['name']}",
            ]
        )
        if row.get("shutdown"):
            output.append("    shutdown")
        for peer in row["vpls-pw"]:
            output.extend(_pw_lines(peer, 4))
    for row in data.get("xr-bridge-settings", []):
        output.extend([f" bridge group {row['group']}", f"  bridge-domain {row['bridge-domain']}"])
        if "routed-interface" in row:
            output.append(f"   routed interface {row['routed-interface']}")
        if "flooding" in row:
            line = (
                "flooding disable"
                if row["flooding"] == "disable"
                else "flooding unknown-unicast disable"
            )
            output.append(f"   {line}")
        if "mtu" in row:
            output.append(f"   mtu {row['mtu']}")
        if row.get("shutdown"):
            output.append("   shutdown")
        if any(
            field in row for field in ("mac-learning-disabled", "mac-aging-time", "static-mac-drop")
        ):
            output.append("   mac")
            if row.get("mac-learning-disabled"):
                output.append("    learning disable")
            if "mac-aging-time" in row:
                output.extend(["    aging", f"     time {row['mac-aging-time']}"])
            for address in row.get("static-mac-drop", []):
                output.append(f"    static-address {address} drop")
    return "\n".join(output) + "\n"
