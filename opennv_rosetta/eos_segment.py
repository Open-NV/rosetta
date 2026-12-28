"""Typed EOS IS-IS repairs, SR-MPLS policy paths, SRv6 source and RSVP controls."""

import ipaddress
import re

from .model import ConfigError

PROFILES = {"eos"}
SR = "eos-segment-routing"
AF = "eos-af-repair"
POLICY = "eos-sr-policy"
TE = ("router traffic-engineering", "segment-routing")
FAMILIES = {"link-state": "link-state", "ipv4 sr-te": "ipv4-sr-te", "ipv6 sr-te": "ipv6-sr-te"}
MAX_LABEL = 1048575
DEC = r"(?:0|[1-9][0-9]{0,9})"
REPAIR = re.compile(
    r"fast-reroute ti-lfa mode (link-protection|node-protection|disabled)(?: (level-[12]))?"
)


def _require(test):
    if not test:
        raise ConfigError("Invalid, duplicate or incomplete EOS segment routing setting")


def _address(text, version=None):
    try:
        addr = ipaddress.ip_address(text)
    except ValueError:
        raise ConfigError("Expected an EOS IP address") from None
    _require(
        str(addr) == text and "%" not in text and not (addr.is_multicast or addr.is_unspecified)
    )
    _require(version is None or addr.version == version)
    return text


def _put(row, field, value):
    _require(field not in row)
    row[field] = value
    return value


def _add(row, field, **key):
    rows = row.setdefault(field, [])
    _require(not any(all(prev.get(k) == v for k, v in key.items()) for prev in rows))
    rows.append(key)
    return key


def _repair(row, field, m, **scope):
    setting = _add(row, field, **scope, scope=m[2] or "both")
    setting["protection"] = m[1]


def isis_consume(process, subtree):
    """The existing IS-IS owner keeps the NET, process name and family declarations."""
    if subtree == ("segment-routing mpls",):
        _put(process, SR, {})
        return True
    if len(subtree) != 2:
        return False
    parent, cmd = subtree
    if parent == "segment-routing mpls":
        settings = process[SR]
        if cmd in {"no shutdown", "shutdown"}:
            _put(settings, "enabled", cmd == "no shutdown")
        elif m := re.fullmatch(rf"(prefix-segment|proxy-node-segment) (\S+) index ({DEC})", cmd):
            _add(settings, "eos-prefix-sid", kind=m[1], prefix=m[2])["index"] = int(m[3])
        else:
            raise ConfigError("Unsupported EOS IS-IS SR command")
        return True
    if parent in {"address-family ipv4 unicast", "address-family ipv6 unicast"} and (
        m := REPAIR.fullmatch(cmd)
    ):
        _repair(process, AF, m, family=parent[15:].replace(" ", "-"))
        return True
    return False


def _check_repairs(rows, field):
    seen = set()
    for row in rows:
        scope = row["scope"]
        key = row[field]
        _require(scope in {"both", "level-1", "level-2"})
        _require(row["protection"] in {"link-protection", "node-protection", "disabled"})
        _require((key, scope) not in seen)
        seen.add((key, scope))


def validate_isis(process):
    if SR not in process and AF not in process:
        return
    _require(process["profile"] == "eos")
    if SR in process:
        cfg = process[SR]
        _require(cfg and ("enabled" in cfg or cfg.get("eos-prefix-sid")))
        indices = set()
        for row in cfg.get("eos-prefix-sid", []):
            try:
                net = ipaddress.ip_network(row["prefix"], strict=True)
            except ValueError:
                raise ConfigError("Expected a canonical EOS IPv4 segment prefix") from None
            _require(str(net) == row["prefix"] and net.version == 4)
            _require(row["kind"] != "proxy-node-segment" or net.prefixlen == 32)
            _require(row["index"] not in indices)
            indices.add(row["index"])
    _check_repairs(process.get(AF, []), "family")
    for repair in process.get(AF, []):
        _require(repair["family"] in process.get("address-family", []))
        _require(repair["protection"] != "disabled" or repair["scope"] == "both")


def _repair_line(row):
    suffix = "" if row["scope"] == "both" else " " + row["scope"]
    return "fast-reroute ti-lfa mode " + row["protection"] + suffix


def isis_lines(process):
    if SR not in process:
        return []
    sr = process[SR]
    lines = ["  segment-routing mpls"]
    if "enabled" in sr:
        lines.append("    no shutdown" if sr["enabled"] else "    shutdown")
    lines.extend(
        f"    {r['kind']} {r['prefix']} index {r['index']}" for r in sr.get("eos-prefix-sid", [])
    )
    return lines


def repair_lines(process, af):
    return ["    " + _repair_line(row) for row in process.get(AF, []) if row["family"] == af]


class Projection:
    def __init__(self, profile):
        self.profile = profile
        self.cfg = {"profile": profile}
        self.blocks = set()
        self.policies = {}
        self.paths = {}
        self.families = {}

    def consume(self, statement):
        if self.profile != "eos":
            return False
        parents = statement.parents
        line = statement.command
        path = (*parents, line)
        root = path[0]
        if root in {"mpls rsvp", "router srv6", "router traffic-engineering"}:
            self.blocks.add(root)
            if not parents or path == TE:
                return True
            if root == "mpls rsvp" and len(path) == 2 and line in {"no shutdown", "shutdown"}:
                _put(self.cfg, "rsvp-enabled", line == "no shutdown")
            elif root == "router srv6":
                if path == ("router srv6", "vrf default"):
                    _put(self.cfg, "srv6-default", {})
                elif parents == ("router srv6", "vrf default") and (
                    m := re.fullmatch(r"local address (\S+)", line)
                ):
                    _put(self.cfg["srv6-default"], "local-address", _address(m[1], 6))
                elif parents == ("router srv6", "vrf default") and line == "disabled":
                    _put(self.cfg["srv6-default"], "disabled", True)
                else:
                    raise ConfigError("Unsupported EOS SRv6 default VRF statement")
            elif path[:2] == TE:
                self._policy(parents, line)
            else:
                raise ConfigError("Unsupported EOS traffic engineering command")
            return True
        if not parents and (m := re.fullmatch(rf"mpls label range isis-sr ({DEC}) ({DEC})", line)):
            _put(self.cfg, "eos-srgb", {"base": int(m[1]), "size": int(m[2])})
            return True
        if len(parents) == 1 and root.startswith("interface "):
            name = root[10:]
            if m := re.fullmatch(
                rf"node-segment (ipv[46]) (label|index) ({DEC})(?: (explicit-null|no-php))?", line
            ):
                row = _add(self.cfg, "eos-node-sid", interface=name, family=m[1])
                row[m[2]] = int(m[3])
                if m[4]:
                    row["disposition"] = m[4]
                return True
            if line.startswith("isis ") and (m := REPAIR.fullmatch(line[5:])):
                _repair(self.cfg, "eos-link-repair", m, interface=name)
                return True
        if re.fullmatch(r"router bgp [0-9]+", root) and len(path) >= 2:
            family = FAMILIES.get(path[1].removeprefix("address-family "))
            if family and path[1].startswith("address-family "):
                if len(path) == 2:
                    self.families[family] = _add(self.cfg, "eos-te-af", family=family)
                elif len(path) == 3 and (m := re.fullmatch(r"neighbor (\S+) activate", line)):
                    peers = self.families[family].setdefault("active-peer", [])
                    _require(m[1] not in peers)
                    peers.append(_address(m[1]))
                else:
                    raise ConfigError("Unsupported EOS traffic engineering peer control")
                return True
        return False

    def _policy(self, parents, line):
        if parents == TE and (m := re.fullmatch(rf"policy endpoint (\S+) color ({DEC})", line)):
            self.policies[line] = _add(self.cfg, POLICY, endpoint=_address(m[1]), color=int(m[2]))
            return
        if len(parents) not in (3, 4) or parents[2] not in self.policies:
            raise ConfigError("Unsupported EOS SR-TE policy scope")
        policy = self.policies[parents[2]]
        if len(parents) == 3:
            if m := re.fullmatch(rf"binding-sid ({DEC})", line):
                _put(policy, "binding-sid", int(m[1]))
                return
            if m := re.fullmatch(rf"path-group preference ({DEC})", line):
                self.paths[parents[2], line] = _add(policy, "eos-candidate", preference=int(m[1]))
                return
        elif (parents[2], parents[3]) in self.paths:
            path = self.paths[parents[2], parents[3]]
            if m := re.fullmatch(r"explicit-null (none|ipv4|ipv6|both)", line):
                _put(path, "explicit-null", m[1])
                return
            if m := re.fullmatch(
                rf"segment-list label-stack ((?:{DEC} )*{DEC})(?: weight ({DEC}))?", line
            ):
                stacks = path.setdefault("eos-label-stack", [])
                entry = {
                    "position": len(stacks) + 1,
                    "eos-stack-entry": [
                        {"depth": i, "label": int(token)} for i, token in enumerate(m[1].split(), 1)
                    ],
                }
                if m[2] is not None:
                    entry["weight"] = int(m[2])
                stacks.append(entry)
                return
        raise ConfigError("Invalid EOS SR-TE policy subcommand")

    def data(self):
        for root, field in (
            ("mpls rsvp", "rsvp-enabled"),
            ("router traffic-engineering", POLICY),
            ("router srv6", "srv6-default"),
        ):
            if root in self.blocks:
                _require(field in self.cfg)
        return self.cfg if len(self.cfg) > 1 else None


def validate(data):
    _require(data.get("profile") == "eos" and len(data) > 1)
    if "eos-srgb" in data:
        b = data["eos-srgb"]
        _require(b["base"] + b["size"] - 1 <= MAX_LABEL)
    if "srv6-default" in data:
        cfg = data["srv6-default"]
        _require(bool(cfg))
        if "local-address" in cfg:
            _address(cfg["local-address"], 6)
    for row in data.get("eos-node-sid", []):
        _require(re.fullmatch(r"Loopback(?:0|[1-9][0-9]{0,8})", row["interface"]))
    _check_repairs(data.get("eos-link-repair", []), "interface")
    for row in data.get("eos-link-repair", []):
        _require(
            re.fullmatch(
                r"(?:Ethernet[1-9][0-9]*(?:/[1-9][0-9]*){0,2}|Port-Channel[1-9][0-9]*|Vlan[1-9][0-9]*)",
                row["interface"],
            )
        )
    labels = set()
    for policy in data.get(POLICY, []):
        _address(policy["endpoint"])
        _require(policy["binding-sid"] not in labels)
        labels.add(policy["binding-sid"])
        for path in policy["eos-candidate"]:
            seen = set()
            for position, entry in enumerate(path["eos-label-stack"], 1):
                _require(position == entry["position"])
                stack = tuple(e["label"] for e in entry["eos-stack-entry"])
                _require(stack not in seen)
                seen.add(stack)
                for depth, e in enumerate(entry["eos-stack-entry"], 1):
                    _require(depth == e["depth"])
    for af in data.get("eos-te-af", []):
        for address in af["active-peer"]:
            _address(address)


def validate_device(device):
    data = device.get("eos-segment", {})
    processes = device.get("routing", {}).get("isis-process", [])
    if not data and not any(SR in proc for proc in processes):
        return
    block = data.get("eos-srgb")
    indices = [r["index"] for p in processes for r in p.get(SR, {}).get("eos-prefix-sid", [])]
    nodes = data.get("eos-node-sid", [])
    indices.extend(n["index"] for n in nodes if "index" in n)
    absolute = [n["label"] for n in nodes if "label" in n]
    if block:
        _require(all(i < block["size"] for i in indices))
        offset = [label - block["base"] for label in absolute]
        _require(all(0 <= i < block["size"] for i in offset))
        indices.extend(offset)
    _require(len(set(indices)) == len(indices) and len(set(absolute)) == len(absolute))
    _require(not data.get("eos-te-af") or "bgp" in device.get("routing", {}))
    ports = {p["name"]: p["config"] for p in device.get("interfaces", {}).get("interface", [])}
    for row in nodes + data.get("eos-link-repair", []):
        _require(row["interface"] in ports)
        _require(ports[row["interface"]].get("routed", True) is True)


def references(device, ref):
    data = device.get("eos-segment", {})
    routing = device.get("routing", {})
    processes = routing.get("isis-process", [])
    sr = any(p.get(SR, {}).get("enabled") is True for p in processes)
    if sr or data.get("rsvp-enabled"):
        ref("eos-sr-mpls-forwarding", 1, device.get("mpls", {}).get("forwarding") is True)
    if data.get("eos-node-sid") or data.get("eos-link-repair") or any(p.get(AF) for p in processes):
        ref("eos-isis-sr-activation", 1, sr)
    peers = {
        p["address"]
        for p in routing.get("bgp", {}).get("neighbor", [])
        if "remote-as" in p["config"]
    }
    for i, address in enumerate(
        (p for af in data.get("eos-te-af", []) for p in af["active-peer"]), 1
    ):
        ref("eos-segment-peer", i, address in peers)


def render(profile, data):
    _require(profile == "eos")
    lines = []
    if "eos-srgb" in data:
        block = data["eos-srgb"]
        lines.append(f"mpls label range isis-sr {block['base']} {block['size']}")
    if "rsvp-enabled" in data:
        lines.append("mpls rsvp")
        lines.append("   no shutdown" if data["rsvp-enabled"] else "   shutdown")
    if cfg := data.get("srv6-default"):
        lines.extend(["router srv6", "   vrf default"])
        if cfg.get("disabled"):
            lines.append("      disabled")
        if address := cfg.get("local-address"):
            lines.append("      local address " + address)
    if data.get(POLICY):
        lines.extend([TE[0], "   " + TE[1]])
    for policy in data.get(POLICY, []):
        lines.extend(
            [
                f"      policy endpoint {policy['endpoint']} color {policy['color']}",
                f"         binding-sid {policy['binding-sid']}",
            ]
        )
        for path in policy["eos-candidate"]:
            lines.append(f"         path-group preference {path['preference']}")
            if "explicit-null" in path:
                lines.append("            explicit-null " + path["explicit-null"])
            for stack in path["eos-label-stack"]:
                text = " ".join(str(entry["label"]) for entry in stack["eos-stack-entry"])
                weight = f" weight {stack['weight']}" if "weight" in stack else ""
                lines.append(f"            segment-list label-stack {text}{weight}")
    return "".join(line + "\n" for line in lines)


def interface_commands(profile, data):
    _require(profile == "eos")
    ports = {}
    for row in data.get("eos-node-sid", []):
        key = "index" if "index" in row else "label"
        suffix = " " + row["disposition"] if "disposition" in row else ""
        ports.setdefault(row["interface"], []).append(
            f"node-segment {row['family']} {key} {row[key]}{suffix}"
        )
    for row in data.get("eos-link-repair", []):
        ports.setdefault(row["interface"], []).append("isis " + _repair_line(row))
    return ports


def bgp_lines(data):
    lines = []
    for row in data.get("eos-te-af", []):
        lines.append("address-family " + row["family"].replace("-sr-te", " sr-te"))
        lines.extend(f"  neighbor {addr} activate" for addr in row["active-peer"])
    return lines
