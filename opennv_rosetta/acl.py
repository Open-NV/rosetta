"""Platform-bound CLI access lists. No implicit policy defaults or cross-vendor mapping."""

import re
from collections import deque
from dataclasses import dataclass, field

from .model import ConfigError, ip, text_value
from .policy import decimal, store

IOS = {"ios", "iosxe", "iosxe_sdwan"}
PROFILES = IOS | {"nxos", "iosxr", "eos"}
OPERATORS = {"eq", "lt", "gt", "neq", "range"}
PROTOCOLS = {
    "tcp",
    "udp",
    "icmp",
    "gre",
    "esp",
    "ahp",
    "ospf",
    "igmp",
    "icmpv6",
    "ipv6",
    "ipv4",
    "ip",
}


# Additional names in the IOS IPv6 permit and deny command references.
# Keep the original keyword even if the device also accepts a number.
IOS_IPV6_MESSAGES = frozenset(
    {
        "beyond-scope",
        "destination-unreachable",
        "echo-request",
        "header",
        "hop-limit",
        "mld-query",
        "mld-reduction",
        "mld-report",
        "next-header",
        "no-admin",
        "no-route",
        "packet-too-big",
        "parameter-option",
        "parameter-problem",
        "port-unreachable",
        "reassembly-timeout",
        "renum-command",
        "renum-result",
        "renum-seq-number",
        "router-advertisement",
        "router-renumbering",
        "router-solicitation",
        "dhaad-request",
        "dhaad-reply",
        "mpd-solicitation",
        "mpd-advertisement",
    }
)


NX_IPV6_MESSAGES = frozenset(
    {
        "echo-request",
        "mld-query",
        "mld-reduction",
        "mld-report",
        "mldv2",
        "router-advertisement",
        "router-solicitation",
    }
)


# The cEOS 4.35.8M trials preserve an explicitly supplied code on type 2
# but rewrite 1 4 as port-unreachable. None denotes an omitted code.
EOS_IPV6_MESSAGES = {
    "packet-too-big": (2, None),
    "echo-request": (128, None),
    "echo-reply": (129, None),
    "router-solicitation": (133, None),
    "router-advertisement": (134, None),
    "neighbor-solicitation": (135, None),
    "neighbor-advertisement": (136, None),
    "port-unreachable": (1, 4),
}


def compare_ipv6_messages(groups):
    """Normalize observed aliases only in the private comparison copy."""
    verified = {
        "eos": ("icmpv6", EOS_IPV6_MESSAGES),
        "iosxe": ("icmp", {"port-unreachable": (1, 4)}),
    }
    for group in groups:
        if group["family"] != "ipv6" or group["platform"] not in verified:
            continue
        proto, names = verified[group["platform"]]
        for entry in group["access-entry"]:
            name = entry.get("icmp-type")
            if entry.get("protocol") == proto and name in names:
                number, code = names[name]
                del entry["icmp-type"]
                entry["icmp-type-number"] = number
                if code is not None:
                    entry["icmp-code"] = code


def pop(words):
    if not words:
        raise ConfigError("Incomplete access list entry")
    return words.popleft()


def number_class(name):
    value = decimal(name, 2699)
    if 1 <= value <= 99 or 1300 <= value <= 1999:
        return "standard"
    if 100 <= value <= 199 or 2000 <= value <= 2699:
        return "extended"
    raise ConfigError("Unrecognized IPv4 access list range")


def address(words, family, platform):
    first = pop(words)
    if first == "any":
        return {"any": True}
    if first == "host":
        return {"host": ip(pop(words), family=family)}
    if "/" in first and (family == 6 or platform not in IOS):
        return {"prefix": ip(first, "network", family)}
    if family == 4:
        value = ip(first, family=4)
        if words and re.fullmatch(r"[0-9.]+", words[0]):
            return {"address": value, "wildcard": ip(pop(words), family=4)}
        if platform in IOS:
            return {"host": value}
    raise ConfigError("Unsupported access list address")


# cEOSarm-lab 4.35.8M rewrote numeric ports in show running-config.
# Keep the observed names protocol-specific and independent of /etc/services.
_EOS_SERVICE_PORTS = {
    "tcp": {
        "ftp-data": 20,
        "ftp": 21,
        "ssh": 22,
        "telnet": 23,
        "smtp": 25,
        "tacacs": 49,
        "domain": 53,
        "www": 80,
        "pop3": 110,
        "imap": 143,
        "bgp": 179,
        "https": 443,
        "ldaps": 636,
        "imaps": 993,
        "pop3s": 995,
    },
    "udp": {
        "tacacs": 49,
        "domain": 53,
        "bootps": 67,
        "bootpc": 68,
        "tftp": 69,
        "ntp": 123,
        "snmp": 161,
        "snmptrap": 162,
        "isakmp": 500,
        "syslog": 514,
        "rip": 520,
        "dhcpv6-client": 546,
        "dhcpv6-server": 547,
        "radius": 1812,
        "radius-acct": 1813,
    },
}


def port_match(words, platform, protocol):
    def port():
        value = pop(words)
        if platform == "eos" and value in _EOS_SERVICE_PORTS[protocol]:
            return _EOS_SERVICE_PORTS[protocol][value]
        return decimal(value, 65535)

    if not words or words[0] not in OPERATORS:
        return None
    op = pop(words)
    data = {"operator": op, "first": port()}
    if op == "range":
        data["last"] = port()
        if data["last"] < data["first"]:
            raise ConfigError("Descending access list port range")
    return data


def ace(platform, group, line):
    family = 4 if group["family"] == "ipv4" else 6
    suffix = platform in IOS and family == 6
    number = None
    if suffix:
        if m := re.fullmatch(r"sequence ([0-9]+) (.+)", line):
            number, line = m.groups()
        elif m := re.fullmatch(r"(.+) sequence ([0-9]+)", line):
            line, number = m.groups()
    elif m := re.fullmatch(r"([0-9]+) (.+)", line):
        number, line = m.groups()
    entry = {"position": len(group["access-entry"]) + 1}
    if number is not None:
        if group.get("numbered"):
            raise ConfigError("Unexpected sequence on a numbered access-list command")
        entry["sequence"] = decimal(number, 4294967295)
    if line.startswith("remark "):
        entry["remark"] = text_value(line[7:])
        return entry
    words = deque(line.split())
    action = pop(words)
    if action not in {"permit", "deny"}:
        raise ConfigError("Unsupported access list disposition")
    entry["action"] = action
    extended = group["type"] == "extended"
    proto = None
    if extended:
        proto = pop(words)
        if proto not in PROTOCOLS:
            raise ConfigError("Unsupported ACL protocol")
        if (
            family == 4
            and proto in {"ipv6", "icmpv6"}
            or family == 6
            and proto in {"ip", "ipv4", "igmp"}
        ):
            raise ConfigError("Wrong ACL protocol family")
        if proto in {"ip", "ipv4"} and (proto == "ipv4") != (platform == "iosxr"):
            raise ConfigError("Wrong target IPv4 protocol spelling")
        if proto == "icmpv6" and platform not in {"eos", "iosxr"}:
            raise ConfigError("Unsupported ICMPv6 spelling for this target")
        entry["protocol"] = proto
    entry["source"] = address(words, family, platform)
    if extended:
        transport = proto in {"tcp", "udp"}
        if transport and (match := port_match(words, platform, proto)):
            entry["source-port"] = match
        entry["destination"] = address(words, family, platform)
        if transport and (match := port_match(words, platform, proto)):
            entry["destination-port"] = match
    ios6 = family == 6 and platform in {"ios", "iosxe"}
    xr6 = family == 6 and platform == "iosxr"
    nx6 = family == 6 and platform == "nxos"
    eos6 = family == 6 and platform == "eos" and proto == "icmpv6"
    if xr6 and proto == "icmpv6":
        # Keep the 8000 spelling distinct from the numeric XR "icmp" form.
        if not words or words[0] not in {"router-advertisement", "destination-unreachable"}:
            raise ConfigError("Unsupported IOS XR ICMPv6 message")
        entry["icmp-type"] = pop(words)
    elif words and (eos6 or (proto == "icmp" and (ios6 or xr6 or nx6))):
        if words[0].isdigit():
            entry["icmp-type-number"] = decimal(pop(words), 255)
            if words and words[0].isdigit():
                entry["icmp-code"] = decimal(pop(words), 255)
        elif (
            (ios6 and words[0] in IOS_IPV6_MESSAGES)
            or (nx6 and words[0] in NX_IPV6_MESSAGES)
            or (eos6 and words[0] in EOS_IPV6_MESSAGES)
        ):
            entry["icmp-type"] = pop(words)
    while words:
        flag = pop(words)
        if flag == "log" or ((ios6 or xr6) and flag == "log-input"):
            if "log" in entry or "log-input" in entry:
                raise ConfigError("Repeated or conflicting access list logging")
            entry[flag] = True
        elif flag == "established" and proto == "tcp":
            store(entry, flag, True)
        elif (ios6 or xr6 or (nx6 and proto == "ipv6")) and flag == "fragments":
            if "source-port" in entry or "destination-port" in entry:
                raise ConfigError("Fragment matches cannot select a transport port")
            store(entry, flag, True)
        elif flag == "dscp" and extended:
            store(entry, flag, decimal(pop(words), 63))
        elif proto in {"icmp", "icmpv6"} and flag in {
            "echo",
            "echo-reply",
            "unreachable",
            "time-exceeded",
            "nd-na",
            "nd-ns",
        }:
            if "icmp-type-number" in entry:
                raise ConfigError("Conflicting ICMP message selectors")
            if flag.startswith("nd-") and family != 6:
                raise ConfigError("ND requires IPv6")
            store(entry, "icmp-type", flag)
        else:
            raise ConfigError("Unsupported access list option")
    return entry


def header(platform, line):
    if platform in IOS:
        if m := re.fullmatch(r"ip access-list (standard|extended) (\S+)", line):
            if m[2].isdigit() and number_class(m[2]) != m[1]:
                raise ConfigError("Incorrect access list number range")
            return "ipv4", m[1], m[2]
    if platform == "eos" and (m := re.fullmatch(r"ip access-list standard (\S+)", line)):
        return "ipv4", "standard", m[1]
    if m := re.fullmatch(r"(ipv4|ipv6|ip) access-list (\S+)", line):
        if m[1] == "ipv6":
            return "ipv6", "extended", m[2]
        if (m[1] == "ip" and platform in {"eos", "nxos"}) or (
            m[1] == "ipv4" and platform == "iosxr"
        ):
            return "ipv4", "extended", m[2]
    return None


@dataclass
class Lists:
    groups: dict = field(default_factory=dict)

    def cli(self, platform, statement):
        if platform not in PROFILES:
            return False
        line, parents = statement.command, statement.parents
        if (
            not parents
            and platform in IOS
            and (m := re.fullmatch(r"access-list ([0-9]+) (.+)", line))
        ):
            group = self.groups.setdefault(
                ("ipv4", m[1]),
                {
                    "family": "ipv4",
                    "name": m[1],
                    "type": number_class(m[1]),
                    "platform": platform,
                    "numbered": True,
                    "access-entry": [],
                },
            )
            if not group.get("numbered"):
                raise ConfigError("Mixed access list forms")
            group["access-entry"].append(ace(platform, group, m[2]))
            return True
        if len(parents) > 1:
            return False
        definition = header(platform, parents[0] if parents else line)
        if not definition:
            return False
        family, kind, name = definition
        key = family, name
        if not parents:
            store(
                self.groups,
                key,
                {
                    "family": family,
                    "name": name,
                    "type": kind,
                    "platform": platform,
                    "access-entry": [],
                },
            )
        else:
            group = self.groups[key]
            if (
                platform == "iosxr"
                and family == "ipv4"
                and all("remark" in x for x in group["access-entry"])
            ):
                if re.match(r"^(?:[0-9]+ )?(?:permit|deny) (?:[0-9]+[.]|host |any(?: |$))", line):
                    group["type"] = "standard"
            group["access-entry"].append(ace(platform, group, line))
        return True


def address_line(row):
    if set(row) == {"any"} and row["any"] is True:
        return "any"
    if set(row) == {"host"}:
        return "host " + row["host"]
    if set(row) == {"prefix"}:
        return row["prefix"]
    if set(row) == {"address", "wildcard"}:
        return row["address"] + " " + row["wildcard"]
    raise ConfigError("Expected exactly one access list address form")


def port_line(row):
    fields = [row["operator"], str(row["first"])]
    if "last" in row:
        fields.append(str(row["last"]))
    return " ".join(fields)


def body(entry, platform, family):
    parts = []
    if "remark" in entry:
        parts.extend(["remark", entry["remark"]])
    else:
        parts.append(entry["action"])
        if "protocol" in entry:
            parts.append(entry["protocol"])
        for key in ["source", "destination"]:
            if key in entry:
                parts.append(address_line(entry[key]))
            if key + "-port" in entry:
                parts.append(port_line(entry[key + "-port"]))
        if "icmp-type" in entry:
            parts.append(entry["icmp-type"])
        if "icmp-type-number" in entry:
            parts.append(str(entry["icmp-type-number"]))
            if "icmp-code" in entry:
                parts.append(str(entry["icmp-code"]))
        if entry.get("established"):
            parts.append("established")
        if "dscp" in entry:
            parts.extend(["dscp", str(entry["dscp"])])
        for flag in ("fragments", "log", "log-input"):
            if entry.get(flag):
                parts.append(flag)
    if "sequence" in entry:
        if platform in IOS and family == "ipv6":
            if platform == "iosxe_sdwan":
                parts[:0] = ["sequence", str(entry["sequence"])]
            else:
                parts.extend(["sequence", str(entry["sequence"])])
        else:
            parts.insert(0, str(entry["sequence"]))
    return " ".join(parts)


def title(group):
    platform = group["platform"]
    if group.get("numbered"):
        return "access-list " + group["name"]
    if group["family"] == "ipv6":
        return "ipv6 access-list " + group["name"]
    head = "ipv4" if platform == "iosxr" else "ip"
    kind = (
        group["type"] + " "
        if platform in IOS or (platform == "eos" and group["type"] == "standard")
        else ""
    )
    return head + " access-list " + kind + group["name"]


def validate_lists(groups):
    for group in groups:
        p, af = group["platform"], group["family"]
        if "numbered" in group:
            if (
                not group["numbered"]
                or p not in IOS
                or af != "ipv4"
                or number_class(group["name"]) != group["type"]
            ):
                raise ConfigError("Unsupported numbered access list")
        elif p == "iosxr" and af == "ipv4" and group["type"] == "standard":
            if not any("action" in item for item in group["access-entry"]):
                raise ConfigError("XR standard ACL requires a source rule")
        elif header(p, title(group)) != (af, group["type"], group["name"]):
            raise ConfigError("Unsupported access list header")
        previous = 0
        numbered = None
        reference = {**group, "access-entry": []}
        for item in group["access-entry"]:
            has_seq = "sequence" in item
            if numbered is not None and has_seq != numbered:
                raise ConfigError("Mixed implicit and explicit access list sequences")
            numbered = has_seq
            if has_seq:
                if item["sequence"] <= previous:
                    raise ConfigError("Access list sequences must increase strictly")
                previous = item["sequence"]
            try:
                check = ace(p, reference, body(item, p, af))
            except (KeyError, TypeError):
                raise ConfigError("Incomplete access list entry") from None
            if check != item:
                raise ConfigError("Inconsistent access list entry")
            reference["access-entry"].append(check)


def render(platform, groups):
    result = []
    for group in groups:
        if platform != group["platform"]:
            raise ConfigError("Review target ACL semantics before changing platforms")
        numbered = group.get("numbered")
        if not numbered:
            result.append(title(group))
        for item in group["access-entry"]:
            prefix = title(group) + " " if numbered else " "
            result.append(prefix + body(item, platform, group["family"]))
        result.append("!")
    return result


def bind_cmd(platform, family):
    if platform == "iosxr":
        return family + " access-group"
    if family == "ipv4":
        return "ip access-group"
    return "ipv6 access-group" if platform == "eos" else "ipv6 traffic-filter"


_PACL = {"ipv4": "ip port access-group", "ipv6": "ipv6 port traffic-filter"}


def validate_port_scope(name, cfg):
    bindings = cfg.get("access-group", [])
    if not any("scope" in binding for binding in bindings):
        return
    if (
        not re.fullmatch(
            r"(?:Ethernet[1-9][0-9]*/[1-9][0-9]*(?:/[1-9][0-9]*)?|port-channel[1-9][0-9]{0,3})",
            name,
        )
        or "channel-group" in cfg
        or len(bindings) != 1
    ):
        raise ConfigError("Expected a Layer 2 Nexus port or port channel with ingress port ACLs")


def attachment(platform, line):
    if platform == "nxos":
        for family, prefix in _PACL.items():
            if match := re.fullmatch(prefix + r" (\S+) in", line):
                return {
                    "family": family,
                    "platform": platform,
                    "name": match[1],
                    "direction": "in",
                    "scope": "port",
                }
    for family in ("ipv4", "ipv6"):
        prefix = bind_cmd(platform, family)
        if m := re.fullmatch(prefix + r" (\S+) (\S+)", line):
            directions = (
                {"ingress": "in", "egress": "out"}
                if platform == "iosxr"
                else {"in": "in", "out": "out"}
            )
            if m[2] not in directions:
                raise ConfigError("Unsupported ACL direction")
            return {
                "family": family,
                "platform": platform,
                "name": m[1],
                "direction": directions[m[2]],
            }
    return None


def attachments(platform, cfg):
    lines = []
    for group in cfg.get("access-group", []):
        if platform != group["platform"]:
            raise ConfigError("ACL attachments require the original target")
        direction = group["direction"]
        if group.get("scope") == "port":
            if platform != "nxos" or direction != "in":
                raise ConfigError("NX-OS port ACLs require ingress")
            lines.append(f" {_PACL[group['family']]} {group['name']} in")
            continue
        if platform == "iosxr":
            direction = {"in": "ingress", "out": "egress"}[direction]
        lines.append(f" {bind_cmd(platform, group['family'])} {group['name']} {direction}")
    return lines


def _xr_ra_review(entries):
    """Check ordering and scope without simulating an ASIC or deciding trust."""
    issues = set()
    blanket_permit = False
    has_filter = False
    permits_other_ipv6 = False
    for entry in entries:
        if "action" not in entry:
            continue
        protocol = entry["protocol"]
        all_addresses = entry["source"].get("any") and entry["destination"].get("any")
        unrestricted = all_addresses and not entry.keys() & {"dscp", "fragments", "icmp-code"}
        ra = (
            entry.get("icmp-type") == "router-advertisement" or entry.get("icmp-type-number") == 134
        )
        if entry["action"] == "permit":
            if unrestricted and protocol == "ipv6":
                permits_other_ipv6 = True
            if unrestricted and (
                protocol == "ipv6"
                or ra
                or (
                    protocol in {"icmp", "icmpv6"}
                    and not entry.keys() & {"icmp-type", "icmp-type-number"}
                )
            ):
                blanket_permit = True
        elif ra:
            has_filter = True
            issues.add("xr-l2-ra-filter-review-required")
            if blanket_permit:
                issues.add("xr-l2-ra-deny-shadowed-by-permit")
            if not unrestricted:
                issues.add("xr-l2-ra-filter-limited-match-review-required")
    if has_filter and not permits_other_ipv6:
        issues.add("xr-l2-ra-other-ipv6-traffic-review-required")
    return issues


def xr_layer2_review(device, ports):
    """Only inspect the ACLs bound to explicitly bridged main interfaces."""
    issues = set()
    attached = [
        group
        for port in ports
        if port.get("xr-l2transport")
        for group in port.get("access-group", [])
    ]
    mac = device.get("mac-acl", {}).get("mac-binding", [])
    if any(binding["direction"] == "out" for binding in attached + mac):
        issues.add("xr-l2-egress-acl-release-review-required")
    if not attached:
        return issues
    issues.add("xr-l2-ip-acl-hardware-review-required")
    if device.get("resource-controls", {}).get("acl-permit-statistics"):
        issues.add("xr-l2-ip-acl-permit-statistics-conflict")
    inbound = {
        group["name"]
        for group in attached
        if group["family"] == "ipv6" and group["direction"] == "in"
    }
    for group in device.get("access-lists", {}).get("cli-acl", []):
        if group["family"] == "ipv6" and group["name"] in inbound:
            issues.update(_xr_ra_review(group["access-entry"]))
    return issues
