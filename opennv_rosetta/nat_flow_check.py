"""Check which configured NAT44 rule can select a new IPv4 flow."""

from ipaddress import IPv4Address, IPv4Interface, IPv4Network, summarize_address_range

from .model import ROOT, ConfigError
from .native import decode_json
from .parsers import parse
from .references import check_references

_FIELDS = {
    "direction",
    "inside",
    "outside",
    "source",
    "destination",
    "protocol",
    "source-port",
    "destination-port",
    "expected",
}
_OUTCOMES = {
    "static": {"address"},
    "static-port": {"address", "port"},
    "interface-overload": {"interface", "address"},
    "pool": {"pool", "first", "last"},
    "pool-overload": {"pool", "first", "last"},
    "no-match": set(),
    "blocked-at-ingress": set(),
}


def _require(condition):
    if not condition:
        raise ConfigError("Incomplete, unsupported or ambiguous NAT selection")


def _ip(value):
    _require(isinstance(value, str))
    try:
        return IPv4Address(value)
    except ValueError:
        raise ConfigError("Expected an IPv4 address") from None


_VYOS_OUTCOMES = {
    key: _OUTCOMES[key] for key in ("static", "static-port", "interface-overload", "no-match")
}
_VYOS_OUTCOMES.update({"excluded": set(), "address-range": {"first", "last"}})


def _case(flow, *, vyos=False):
    tag_keys = {"inside-vlan", "outside-vlan"}
    filters = {"ingress-acl", "egress-acl"}
    _require(isinstance(flow, dict) and flow.keys() - tag_keys - filters == _FIELDS)
    _require(not vyos or not filters.intersection(flow))
    for field in filters & flow.keys():
        acl = flow[field]
        _require(isinstance(acl, dict) and acl.keys() - {"sequence"} == {"name", "action"})
        _require(
            isinstance(acl["name"], str)
            and acl["name"]
            and not any(c.isspace() for c in acl["name"])
        )
        _require(acl["action"] in ("permit", "deny"))
        if "sequence" in acl:
            _require(type(acl["sequence"]) is int and 1 <= acl["sequence"] <= 4294967295)
    for name in tag_keys & flow.keys():
        _require(type(flow[name]) is int and 1 <= flow[name] <= 4094)
    _require(flow["direction"] in ("inbound", "outbound"))
    _require(flow["protocol"] in ("tcp", "udp"))
    _require(all(isinstance(flow[k], str) and flow[k] for k in ("inside", "outside")))
    for field in ("source", "destination"):
        _ip(flow[field])
    for field in ("source-port", "destination-port"):
        _require(type(flow[field]) is int and 1 <= flow[field] <= 65535)
    want = flow["expected"]
    _require(isinstance(want, dict) and isinstance(want.get("kind"), str))
    kind = want["kind"]
    if vyos:
        optional = {"kind", "rule"}
        if kind in {"interface-overload", "address-range"}:
            optional.add("port")
        _require(kind in _VYOS_OUTCOMES and want.keys() - optional == _VYOS_OUTCOMES[kind])
    else:
        _require(kind in _OUTCOMES and want.keys() - {"vrf", "kind"} == _OUTCOMES[kind])
    if kind == "blocked-at-ingress":
        _require(flow.get("ingress-acl", {}).get("action") == "deny" and "egress-acl" not in flow)
    elif "ingress-acl" in flow:
        _require(flow["ingress-acl"]["action"] == "permit")
    for key in want.keys() - {"kind"}:
        if key == "rule":
            _require(kind != "no-match" and type(want[key]) is int and 1 <= want[key] <= 999999)
        elif key == "port":
            _require(type(want[key]) is int and 1 <= want[key] <= 65535)
        elif key in ("address", "first", "last"):
            _ip(want[key])
        else:
            _require(isinstance(want[key], str) and want[key].strip() == want[key] and want[key])
    if "first" in want:
        _require(_ip(want["first"]) <= _ip(want["last"]))
    return want


def _address_matches(rule, value):
    if "any" in rule:
        return True
    if "host" in rule:
        address, mask = int(_ip(rule["host"])), 0xFFFFFFFF
    else:
        _require(rule.keys() == {"address", "wildcard"})
        address = int(_ip(rule["address"]))
        mask = 0xFFFFFFFF ^ int(_ip(rule["wildcard"]))
    if isinstance(value, str):
        return (int(_ip(value)) ^ address) & mask == 0

    # For an address pool, examine its CIDR blocks without enumerating hosts.
    # Bits fixed by both masks must agree. Any remaining checked bit that
    # varies within the block lets the router pick addresses on either side.
    matches = misses = False
    for block in summarize_address_range(*value):
        if (int(block.network_address) ^ address) & mask & int(block.netmask):
            misses = True
        else:
            matches = True
            if mask & int(block.hostmask):
                misses = True
        if matches and misses:
            return None
    return matches


def _port_matches(rule, value):
    if value is None:
        return None  # A PAT binding supplies the source port at runtime.
    low = rule["first"]
    op = rule["operator"]
    if op == "range":
        return low <= value <= rule["last"]
    _require(op in ("eq", "neq", "lt", "gt"))
    return {"eq": value == low, "neq": value != low, "lt": value < low, "gt": value > low}[op]


def _first_match(entries, flow):
    for entry in entries:
        if "remark" in entry:
            continue
        _require(
            entry.keys()
            <= {
                "action",
                "position",
                "sequence",
                "source",
                "destination",
                "protocol",
                "source-port",
                "destination-port",
                "log",
                "log-input",
            }
        )
        if entry.get("protocol", "ip") not in ("ip", flow["protocol"]):
            continue
        tests = [
            _address_matches(entry[key], flow[key])
            for key in ("source", "destination")
            if key in entry
        ]
        tests.extend(
            _port_matches(entry[key], flow[key])
            for key in ("source-port", "destination-port")
            if key in entry
        )
        if False in tests:
            continue
        _require(None not in tests)
        return entry
    return None


def _permits(entries, flow):
    entry = _first_match(entries, flow)
    return entry is not None and entry["action"] == "permit"


def _after_translation(flow, actual):
    """Build the packet observed at the output ACL for a new routed flow."""
    packet = flow.copy()
    inbound = flow["direction"] == "inbound"
    field = "destination" if inbound else "source"
    if "address" in actual:
        packet[field] = actual["address"]
    elif "first" in actual:
        packet[field] = (_ip(actual["first"]), _ip(actual["last"]))
    elif inbound:
        # No static destination. An existing session may select a different path.
        raise ConfigError("Missing inbound translation for output ACL check")
    if "port" in actual:
        packet[field + "-port"] = actual["port"]
    if actual["kind"].endswith("-overload"):
        packet["source-port"] = None
    return packet


class _Rules:
    def __init__(self, model):
        device = model[ROOT]
        self.nat = device.get("nat44", {})
        _require(self.nat.get("static-mapping") or self.nat.get("dynamic-mapping"))
        _require(not any(issue.code.startswith("nat-") for issue in check_references(model)))
        self.ports = {
            row["name"]: row["config"] for row in device.get("interfaces", {}).get("interface", [])
        }
        self.vrfs = {
            row["name"] for row in device.get("network-instances", {}).get("network-instance", [])
        }
        self.acls = {
            row["name"]: row.get("access-entry", [])
            for row in device.get("access-lists", {}).get("cli-acl", [])
            if row["family"] == "ipv4"
        }
        self.maps = {
            row["name"]: row["statement"]
            for row in device.get("routing-policy", {}).get("route-map", [])
        }
        self.pools = {row["name"]: row for row in self.nat.get("address-pool", [])}

    def _public(self, name):
        port = self.ports.get(name, {})
        _require("vrf" not in port)
        addresses = [IPv4Interface(value) for value in port.get("address", []) if ":" not in value]
        # Parsing puts the primary first even when IOS XE prints secondaries first.
        _require(
            addresses
            and port.get("enabled", True)
            and not port.get("address-client", {}).get("ipv4")
        )
        return str(addresses[0].ip)

    def _selected(self, rule, flow):
        if "access-list" in rule:
            _require(rule["access-list"] in self.acls)
            return _permits(self.acls[rule["access-list"]], flow)
        _require(rule["route-map"] in self.maps)
        for statement in self.maps[rule["route-map"]]:
            match = statement["nat-match"]
            if "interface" in match and match["interface"].casefold() != flow["outside"].casefold():
                continue
            _require(match["access-list"] in self.acls)
            if not _permits(self.acls[match["access-list"]], flow):
                continue
            return statement["action"] == "permit"
        return False

    def _static(self, flow, inbound, vrf):
        for rule in self.nat.get("static-mapping", []):
            if not inbound and rule.get("vrf") != vrf:
                continue
            if "protocol" in rule and (
                rule["protocol"] != flow["protocol"]
                or rule["global-port" if inbound else "local-port"]
                != flow["destination-port" if inbound else "source-port"]
            ):
                continue
            public = rule.get("global-address") or self._public(rule["global-interface"])
            if "network-prefix-length" in rule:
                length = rule["network-prefix-length"]
                local = IPv4Network((rule["local-address"], length))
                remote = IPv4Network((public, length))
                original, translated = (remote, local) if inbound else (local, remote)
                address = IPv4Address(flow["destination" if inbound else "source"])
                if address in original:
                    offset = int(address) - int(original.network_address)
                    yield rule["position"], {"kind": "static", "address": str(translated[offset])}
                continue
            if inbound:
                if public != flow["destination"]:
                    continue
            elif rule["local-address"] != flow["source"]:
                continue
            value = {"kind": "static", "address": rule["local-address"] if inbound else public}
            if "protocol" in rule:
                value.update(
                    kind="static-port", port=rule["local-port" if inbound else "global-port"]
                )
            if "vrf" in rule:
                value["vrf"] = rule["vrf"]
            yield rule["position"], value

    def _dynamic(self, flow, vrf):
        for rule in self.nat.get("dynamic-mapping", []):
            if rule.get("vrf") != vrf or not self._selected(rule, flow):
                continue
            if "interface" in rule:
                name = rule["interface"]
                value = {
                    "kind": "interface-overload",
                    "interface": name,
                    "address": self._public(name),
                }
            else:
                _require(rule["pool"] in self.pools)
                pool = self.pools[rule["pool"]]
                value = {
                    "kind": "pool-overload" if rule.get("overload") else "pool",
                    "pool": pool["name"],
                    "first": pool["first"],
                    "last": pool["last"],
                }
            if vrf:
                value["vrf"] = vrf
            yield rule["position"], value

    def _binding(self, flow, *, ingress):
        direction = "in" if ingress else "out"
        source, destination = (
            ("outside", "inside") if flow["direction"] == "inbound" else ("inside", "outside")
        )
        port = self.ports[flow[source if ingress else destination]]
        bindings = [
            binding["name"]
            for binding in port.get("access-group", [])
            if binding["family"] == "ipv4" and binding["direction"] == direction
        ]
        _require(len(bindings) <= 1)
        return bindings[0] if bindings else None

    def _filter(self, flow, different, *, translation=None):
        ingress = translation is None
        field = "ingress-acl" if ingress else "egress-acl"
        want = flow.get(field, {})
        name = self._binding(flow, ingress=ingress)
        if not want and name is None:
            return None
        if want and name != want["name"]:
            different.add(field + ".name")
        if name is None:
            result = {"action": "unbound"}
        elif not any("action" in entry for entry in self.acls.get(name, [])):
            # An absent or empty list must never count as an implicit denial.
            result = {"action": "undefined"}
        else:
            packet = flow if ingress else _after_translation(flow, translation)
            entry = _first_match(self.acls[name], packet)
            result = {
                "action": entry["action"] if entry else "deny",
                "sequence": entry.get("sequence") if entry else None,
                "implicit": entry is None,
            }
        for key in ("action", "sequence"):
            if key in want and want[key] != result.get(key):
                different.add(field + "." + key)
        return result

    def check(self, flow, index):
        want = _case(flow)
        different = set()
        for side in ("inside", "outside"):
            port = self.ports.get(flow[side], {})
            _require(port.get("nat44-role", {}).get("side") == side)
            _require(port.get("enabled", True))
            parent = flow[side].partition(".")[0]
            _require(self.ports.get(parent, {}).get("enabled", True))
            tag = side + "-vlan"
            if tag in flow and port.get("dot1q") != {"outer-id": flow[tag]}:
                different.add(tag)
        _require("vrf" not in self.ports[flow["outside"]])
        vrf = self.ports[flow["inside"]].get("vrf")
        _require(vrf is None or vrf in self.vrfs)
        inbound = flow["direction"] == "inbound"
        ingress = self._filter(flow, different)
        if ingress and ingress["action"] != "permit":
            # Do not select a NAT rule or predict the output header on a blocked
            # packet. An absent or undefined list cannot establish a denial.
            denied = ingress["action"] == "deny"
            actual_kind = "blocked-at-ingress" if denied else "unverified-ingress"
            if actual_kind != want["kind"]:
                different.add("kind")
            if want.get("vrf") != vrf:
                different.add("vrf")
            if not denied:
                different.add("ingress-acl.action")
            return {
                "row": index,
                "matched": not different,
                "actual": actual_kind,
                "mapping": None,
                "different": sorted(different),
                "ingress-acl": ingress,
            }

        choices = list(self._static(flow, inbound, vrf))
        if not inbound:
            choices.extend(self._dynamic(flow, vrf))
        # Do not infer runtime precedence between competing rules or use any
        # previously installed bindings for a new inbound connection.
        _require(len(choices) <= 1)
        if choices:
            position, actual = choices[0]
        else:
            position, actual = None, {"kind": "no-match"}
            if vrf:
                actual["vrf"] = vrf
        different.update(k for k in want.keys() | actual.keys() if want.get(k) != actual.get(k))
        if actual.get("vrf") != vrf:
            different.add("vrf")
        egress = self._filter(flow, different, translation=actual) if "egress-acl" in flow else None
        result = {
            "row": index,
            "matched": not different,
            "actual": actual["kind"],
            "mapping": position,
            "different": sorted(different),
        }
        if ingress is not None:
            result["ingress-acl"] = ingress
        if egress is not None:
            result["egress-acl"] = egress
        if not choices and egress and egress["action"] == "deny":
            result["review"] = (
                "The output ACL denies the untranslated packet. Verify on the device."
            )
        elif not choices:
            result["review"] = (
                "No static mapping selected. Check active sessions and filtering separately."
                if inbound
                else "Traffic could leave without translation. Verify outbound filtering separately."
            )
        if "egress-acl" not in flow and self._binding(flow, ingress=False) is not None:
            warning = "An output IPv4 ACL is bound but unchecked. Include egress-acl to check it."
            result["review"] = " ".join(filter(None, (result.get("review"), warning)))
        return result


def _vyos_port_matches(rule, key, port):
    if key in rule:
        return rule[key] == port
    if key + "-range" in rule:
        return any(
            span["first"] <= port <= span.get("last", span["first"])
            for span in rule[key + "-range"]
        )
    return True


class _VyOSRules:
    """Check the configured NAT decision on a supplied two-interface path."""

    def __init__(self, model):
        device = model[ROOT]
        self.ports = {
            item["name"]: item["config"]
            for item in device.get("interfaces", {}).get("interface", [])
        }
        rules = device.get("nat44", {}).get("translation-rule", [])
        _require(rules and not any(i.code.startswith("nat-") for i in check_references(model)))
        self.chains = {"source": {}, "destination": {}}
        for rule in sorted(rules, key=lambda r: r["number"]):
            if rule.get("disable"):
                continue
            chain = rule["direction"]
            side = "outbound-interface" if chain == "source" else "inbound-interface"
            self.chains[chain].setdefault(rule[side], []).append(rule)

    def _first(self, chain, interface, flow):
        for rule in self.chains[chain].get(interface, []):
            if rule.get("protocol", "tcp_udp") not in (flow["protocol"], "tcp_udp"):
                continue
            if not all(
                _vyos_port_matches(rule, key, flow[key])
                for key in ("source-port", "destination-port")
            ):
                continue
            if any(
                _ip(flow[field]) not in IPv4Network(rule[field + "-address"])
                for field in ("source", "destination")
                if field + "-address" in rule
            ):
                continue
            return rule
        return None

    def _translate(self, rule, outside):
        if rule is None:
            return {"kind": "no-match"}
        if rule.get("exclude"):
            return {"kind": "excluded"}
        value = rule["translation-address"]
        if value == "masquerade":
            port = self.ports[outside]
            addresses = [str(IPv4Interface(s).ip) for s in port.get("address", []) if ":" not in s]
            _require(len(addresses) == 1 and not port.get("address-client", {}).get("ipv4"))
            actual = {"kind": "interface-overload", "interface": outside, "address": addresses[0]}
        elif "-" in value:
            first, last = value.split("-")
            actual = {"kind": "address-range", "first": first, "last": last}
        else:
            actual = {
                "kind": "static-port" if "translation-port" in rule else "static",
                "address": value,
            }
        if "translation-port" in rule:
            actual["port"] = rule["translation-port"]
        return actual

    def check(self, flow, index):
        want = _case(flow, vyos=True)
        different = set()
        inside, outside = flow["inside"], flow["outside"]
        _require(inside != outside)
        for side in ("inside", "outside"):
            interface = flow[side]
            port = self.ports.get(interface)
            _require(port and port.get("enabled", True) and "vrf" not in port)
            parent = self.ports.get(interface.partition(".")[0], {})
            _require(parent.get("enabled", True))
            key = side + "-vlan"
            if key in flow and port.get("dot1q") != {"outer-id": flow[key]}:
                different.add(key)

        # Destination translation runs before source selection. These cases
        # describe one direction, so do not certify a second rewrite or hairpin.
        if flow["direction"] == "outbound":
            _require(self._first("destination", inside, flow) is None)
            rule = self._first("source", outside, flow)
        else:
            rule = self._first("destination", outside, flow)
            if inside in self.chains["source"]:
                packet = flow.copy()
                if rule and not rule.get("exclude"):
                    _require("-" not in rule["translation-address"])
                    packet["destination"] = rule["translation-address"]
                    packet["destination-port"] = rule.get(
                        "translation-port", flow["destination-port"]
                    )
                _require(self._first("source", inside, packet) is None)
        actual = self._translate(rule, outside)
        number = rule["number"] if rule else None
        if "rule" in want:
            actual["rule"] = number
        different.update(
            key for key in want.keys() | actual.keys() if want.get(key) != actual.get(key)
        )
        result = {
            "row": index,
            "matched": not different,
            "actual": actual["kind"],
            "rule": number,
            "different": sorted(different),
        }
        if actual["kind"] in {"excluded", "no-match"}:
            result["review"] = (
                "No address translation selected. Check forwarding and firewall policy separately."
            )
        return result


def check_nat_flows(platform, configuration, flows):
    """Check input filtering, NAT selection and optional output filtering without echoing addresses."""
    _require(platform in ("ios", "iosxe", "vyos"))
    _require(isinstance(configuration, str) and isinstance(flows, str))
    rows = decode_json(flows)
    _require(isinstance(rows, list) and rows)
    checker = _VyOSRules if platform == "vyos" else _Rules
    rules = checker(parse(platform, configuration))
    results = [rules.check(flow, index) for index, flow in enumerate(rows, 1)]
    return {"passed_known_checks": all(r["matched"] for r in results), "results": results}
