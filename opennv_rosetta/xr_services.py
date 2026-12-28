"""IOS XR Ethernet flow points, bridge attachments and Ethernet pseudowires."""

import ipaddress
import re

from .model import ConfigError

PROFILES = {"iosxr"}
PHYSICAL = re.compile(
    r"(?:GigabitEthernet|TenGigE|FortyGigE|HundredGigE|FourHundredGigE)[0-9]+(?:/[0-9]+){3}"
)
PORT = re.compile(
    r"(?:(?:GigabitEthernet|TenGigE|FortyGigE|HundredGigE|FourHundredGigE)"
    r"[0-9]+(?:/[0-9]+){3}|Bundle-Ether[1-9][0-9]{0,4})\.(?:0|[1-9][0-9]{0,8})"
)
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
        r"encapsulation dot1q ([1-9][0-9]{0,3})(?:-([1-9][0-9]{0,3})| second-dot1q ([1-9][0-9]{0,3}))?",
        line,
    ):
        require("match" not in efp)
        efp.update({"match": "dot1q", "outer-id": int(tags[1])})
        if tags[2]:
            efp["outer-end"] = int(tags[2])
        if tags[3]:
            efp["inner-id"] = int(tags[3])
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
    value = f" encapsulation dot1q {efp['outer-id']}"
    if "outer-end" in efp:
        value += f"-{efp['outer-end']}"
    if "inner-id" in efp:
        value += f" second-dot1q {efp['inner-id']}"
    result = [value]
    if "pop" in efp:
        result.append(f" rewrite ingress tag pop {efp['pop']} symmetric")
    return result


def validate_cfm(rows, oam):
    local = {item["name"] for item in oam.get("oam-port", []) if oam.get("profile") == "iosxr"}
    physical = set()
    for row in rows:
        cfg = row["config"]
        if "xr-l2transport" in cfg:
            require(PHYSICAL.fullmatch(row["name"]) and cfg["xr-l2transport"] is True)
            require(not set(cfg) - {"name", "xr-l2transport", "description", "mtu", "enabled"})
            physical.add(row["name"])
    require(physical == local)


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
            and not set(cfg) - {"name", "xr-efp", "description", "mtu", "enabled"}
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
            if "outer-end" in efp:
                require(end > start and inner is None and "pop" not in efp)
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
    for attachment in services.get("ethernet-service", []):
        require(attachment["interface"] in efps)


def validate(data):
    require(data.get("profile") == "iosxr" and data.get("ethernet-service"))
    ports, peers, circuits = set(), set(), set()
    for row in data["ethernet-service"]:
        name = row["interface"]
        require(PORT.fullmatch(name) and name not in ports)
        ports.add(name)
        require(NAME.fullmatch(row["group"]) and NAME.fullmatch(row["name"]))
        if row["kind"] == "bridge":
            require("neighbor" not in row and "pw-id" not in row)
            if "attachment-security" in row:
                validate_attachment_security(row["attachment-security"])
            continue
        require("neighbor" in row and "pw-id" in row and "attachment-security" not in row)
        try:
            peer = ipaddress.IPv4Address(row["neighbor"])
        except ValueError as exc:
            raise ConfigError("Invalid Ethernet pseudowire peer") from exc
        require(
            not (peer.is_multicast or peer.is_unspecified or peer.is_loopback or peer.is_reserved)
        )
        endpoint = (peer, row["pw-id"])
        circuit = (row["group"], row["name"])
        require(endpoint not in peers and circuit not in circuits)
        peers.add(endpoint)
        circuits.add(circuit)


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
        interface = parents[3][10:]
        for row in self.bridges:
            if row["group"] == group and row["name"] == name and row["interface"] == interface:
                return row
        return None

    @staticmethod
    def _security(row):
        return row.setdefault("attachment-security", {})

    def consume(self, statement):
        parents, line = statement.parents, statement.command
        if not parents or parents[0] != "l2vpn":
            return False
        if (
            len(parents) == 3
            and parents[1].startswith("bridge group ")
            and parents[2].startswith("bridge-domain ")
        ):
            if line.startswith("interface ") and PORT.fullmatch(line[10:]):
                self.bridges.append(
                    {
                        "kind": "bridge",
                        "group": parents[1][13:],
                        "name": parents[2][14:],
                        "interface": line[10:],
                    }
                )
                return True
            return False
        bridge = self._bridge(parents)
        if bridge is not None:
            security = bridge.get("attachment-security", {})
            base = parents[:4]
            pending_key = (bridge["group"], bridge["name"], bridge["interface"])
            if parents == base:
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
            row["interface"] = line[10:]
        elif neighbor := re.fullmatch(r"neighbor (\S+) pw-id ([1-9][0-9]{0,9})", line):
            require("neighbor" not in row)
            row.update({"neighbor": neighbor[1], "pw-id": int(neighbor[2])})
        else:
            require(False)
        return True

    def data(self):
        require(self.group is None)
        require(not self._pending_mac)
        services = self.bridges + list(self.circuits.values())
        if services:
            return {"profile": "iosxr", "ethernet-service": services}
        return None


def render(profile, data):
    require(profile == "iosxr")
    output = ["l2vpn"]
    for row in data["ethernet-service"]:
        if row["kind"] == "bridge":
            output.extend([f" bridge group {row['group']}", f"  bridge-domain {row['name']}"])
        else:
            output.extend([f" xconnect group {row['group']}", f"  p2p {row['name']}"])
        output.append(f"   interface {row['interface']}")
        if "attachment-security" in row:
            output.extend(_attachment_security_lines(row["attachment-security"]))
        if "neighbor" in row:
            output.append(f"   neighbor {row['neighbor']} pw-id {row['pw-id']}")
    return "\n".join(output) + "\n"
