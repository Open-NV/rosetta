"""Bounded IOS XR IS-IS SR-MPLS SID and mapping-server subset."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError
from .native import Statement

_PROCESS = re.compile(r"router isis ([A-Za-z0-9_.-]{1,32})")
_AF = {"address-family ipv4 unicast": "ipv4", "address-family ipv6 unicast": "ipv6"}
_LOOPBACK = re.compile(r"interface Loopback([0-9]{1,5})")
_LINK = re.compile(
    r"interface (?:(?:GigabitEthernet|TenGigE|HundredGigE|FourHundredGigE)(?:[0-9]+/){2,5}[0-9]+"
    r"|Bundle-Ether[0-9]{1,5}(?:\.[0-9]{1,5})?)"
)
_MAP_PREFIX = re.compile(r"(\S+) ([0-9]+) range ([0-9]+)")


def _fail(message="Invalid or unsupported IOS XR SR-MPLS SID configuration"):
    raise ConfigError(message)


def _prefix(value, family=None):
    try:
        net = ipaddress.ip_network(value, strict=True)
    except (TypeError, ValueError) as exc:
        raise ConfigError("Invalid canonical IOS XR SID mapping prefix") from exc
    if str(net) != value or (family and net.version != int(family[-1])):
        _fail("SID mapping prefix address family or canonical form mismatch")
    return net


def _sid_command(command, keyword):
    pattern = rf"{keyword} (index|absolute) ([0-9]+)(?: (protected))?"
    match = re.fullmatch(pattern, command)
    if not match:
        return None
    kind, raw, protected = match.groups()
    if len(raw) > 7:
        _fail("SID value is too long")
    value = int(raw)
    if kind == "index" and not 0 <= value <= 1048575:
        _fail("SID index is outside the MPLS label range")
    if kind == "absolute" and not 16 <= value <= 1048575:
        _fail("Absolute SID is outside the usable MPLS label range")
    if protected and keyword != "adjacency-sid":
        _fail("Protection is valid only on manual adjacency SIDs")
    return kind, value, bool(protected)


def _validate(data):
    if (
        not isinstance(data, dict)
        or set(data)
        != {
            "profile",
            "enablement",
            "xr-prefix-sid",
            "adjacency-sid",
            "mapping-server",
            "mapping-advertisement",
        }
        or data["profile"] != "iosxr"
    ):
        _fail()
    list_keys = (
        "enablement",
        "xr-prefix-sid",
        "adjacency-sid",
        "mapping-server",
        "mapping-advertisement",
    )
    if any(not isinstance(data[key], list) for key in list_keys):
        _fail("Invalid IOS XR SID list")
    if any(not isinstance(row, dict) for key in list_keys for row in data[key]):
        _fail("Invalid IOS XR SID row")
    enabled = set()
    for row in data["enablement"]:
        if (
            set(row) != {"instance", "family", "sr-prefer"}
            or not isinstance(row["instance"], str)
            or not isinstance(row["family"], str)
            or not _PROCESS.fullmatch("router isis " + row["instance"])
            or row["family"] not in {"ipv4", "ipv6"}
            or type(row["sr-prefer"]) is not bool
        ):
            _fail("Invalid IS-IS SR-MPLS enablement")
        key = (row["instance"], row["family"])
        if key in enabled:
            _fail("Duplicate IS-IS SR-MPLS enablement")
        enabled.add(key)
    prefix_keys, prefix_sid_values = set(), set()
    for row in data["xr-prefix-sid"]:
        expected = {
            "instance",
            "interface",
            "family",
            "kind",
            "value",
            "algorithm",
            "algorithm-configured",
            "n-flag-clear",
            "explicit-null",
            "php-disable",
        }
        if (
            set(row) != expected
            or not isinstance(row["instance"], str)
            or not isinstance(row["interface"], str)
            or not isinstance(row["family"], str)
            or not isinstance(row["kind"], str)
            or (row["instance"], row["family"]) not in enabled
            or row["family"] not in {"ipv4", "ipv6"}
            or not _LOOPBACK.fullmatch("interface " + row["interface"])
        ):
            _fail("Prefix SID requires an enabled IS-IS AF and loopback")
        if (
            row["kind"] not in {"index", "absolute"}
            or type(row["value"]) is not int
            or type(row["algorithm"]) is not int
            or type(row["algorithm-configured"]) is not bool
            or not 0 <= row["algorithm"] <= 255
            or not row["algorithm-configured"]
            and row["algorithm"] != 0
        ):
            _fail("Invalid prefix SID value")
        if (row["kind"] == "index" and not 0 <= row["value"] <= 1048575) or (
            row["kind"] == "absolute" and not 16 <= row["value"] <= 1048575
        ):
            _fail("Invalid prefix SID label or index")
        if any(
            type(row[k]) is not bool for k in ("n-flag-clear", "explicit-null", "php-disable")
        ) or (row["explicit-null"] and row["php-disable"]):
            _fail("Invalid or conflicting prefix SID flags")
        _sid_command(f"prefix-sid {row['kind']} {row['value']}", "prefix-sid")
        key = (row["instance"], row["interface"], row["family"], row["algorithm"])
        sid_key = (row["kind"], row["value"])
        if key in prefix_keys or sid_key in prefix_sid_values:
            _fail("Duplicate prefix SID key or value")
        prefix_keys.add(key)
        prefix_sid_values.add(sid_key)
    adj_keys, adj_values = set(), set()
    for row in data["adjacency-sid"]:
        if (
            set(row) != {"instance", "interface", "family", "kind", "value", "protected"}
            or not isinstance(row["instance"], str)
            or not isinstance(row["interface"], str)
            or not isinstance(row["family"], str)
            or not isinstance(row["kind"], str)
            or (row["instance"], row["family"]) not in enabled
            or row["family"] not in {"ipv4", "ipv6"}
            or not _LINK.fullmatch("interface " + row["interface"])
        ):
            _fail("Adjacency SID requires an enabled IS-IS AF and routed link interface")
        if (
            row["kind"] not in {"index", "absolute"}
            or type(row["value"]) is not int
            or type(row["protected"]) is not bool
        ):
            _fail("Invalid adjacency SID")
        if (row["kind"] == "index" and not 0 <= row["value"] <= 1048575) or (
            row["kind"] == "absolute" and not 16 <= row["value"] <= 1048575
        ):
            _fail("Invalid adjacency SID label or index")
        _sid_command(f"adjacency-sid {row['kind']} {row['value']}", "adjacency-sid")
        key = (row["instance"], row["interface"], row["family"])
        sid_key = (row["kind"], row["value"])
        if key in adj_keys or sid_key in adj_values:
            _fail("Duplicate adjacency SID key or value")
        adj_keys.add(key)
        adj_values.add(sid_key)
    map_keys, mapped = set(), []
    for row in data["mapping-server"]:
        if (
            set(row) != {"family", "prefix", "first-sid", "range"}
            or not isinstance(row["family"], str)
            or not isinstance(row["prefix"], str)
            or row["family"] not in {"ipv4", "ipv6"}
            or type(row["first-sid"]) is not int
            or type(row["range"]) is not int
        ):
            _fail("Invalid SR mapping-server entry")
        net = _prefix(row["prefix"], row["family"])
        if (
            row["range"] < 1
            or row["first-sid"] < 0
            or row["first-sid"] + row["range"] - 1 > 1048575
        ):
            _fail("Mapping SID range exceeds the usable SID index space")
        key = (row["family"], str(net))
        if key in map_keys:
            _fail("Duplicate mapping-server prefix")
        for old_net, old_first, old_last in mapped:
            if net.version == old_net.version and net.overlaps(old_net):
                _fail("Overlapping mapping-server prefixes")
            if not (row["first-sid"] + row["range"] - 1 < old_first or row["first-sid"] > old_last):
                _fail("Overlapping mapping-server SID ranges")
        map_keys.add(key)
        mapped.append((net, row["first-sid"], row["first-sid"] + row["range"] - 1))
    ad_keys = set()
    for row in data["mapping-advertisement"]:
        if (
            set(row)
            != {
                "instance",
                "family",
                "advertise-local",
                "domain-wide",
                "receive",
                "receive-configured",
            }
            or not isinstance(row["instance"], str)
            or not isinstance(row["family"], str)
            or (row["instance"], row["family"]) not in enabled
            or row["family"] not in {"ipv4", "ipv6"}
            or any(
                type(row[k]) is not bool
                for k in ("advertise-local", "domain-wide", "receive", "receive-configured")
            )
            or (row["domain-wide"] and not row["advertise-local"])
            or not (row["advertise-local"] or row["receive-configured"])
            or not (row["receive"] or row["receive-configured"])
        ):
            _fail("Invalid IS-IS mapping advertisement settings")
        key = (row["instance"], row["family"])
        if key in ad_keys:
            _fail("Duplicate IS-IS mapping advertisement")
        ad_keys.add(key)


class Projection:
    """Consume explicitly modeled SR-MPLS commands while preserving unrelated IS-IS."""

    def __init__(self, profile):
        if profile != "iosxr":
            _fail("Unsupported SR-MPLS SID profile")
        self.config = {
            "profile": profile,
            "enablement": [],
            "xr-prefix-sid": [],
            "adjacency-sid": [],
            "mapping-server": [],
            "mapping-advertisement": [],
        }
        self._p2p = set()
        self._map_advertise_seen = set()
        self._map_receive_seen = set()

    def consume(self, s: Statement) -> bool:
        c, p = s.command, s.parents
        if not p and (m := _PROCESS.fullmatch(c)):
            return False
        if p and p[0].startswith("router isis "):
            name = p[0][12:]
            family = (
                _AF.get(p[1])
                if len(p) == 2
                else (_AF.get(p[2]) if len(p) == 3 and p[1].startswith("interface ") else None)
            )
            if (
                len(p) == 2
                and family
                and c in {"segment-routing mpls", "segment-routing mpls sr-prefer"}
            ):
                if any(
                    r["instance"] == name and r["family"] == family
                    for r in self.config["enablement"]
                ):
                    _fail("Duplicate IS-IS SR-MPLS enablement")
                self.config["enablement"].append(
                    {"instance": name, "family": family, "sr-prefer": c.endswith("sr-prefer")}
                )
                return True
            if len(p) == 2 and _LINK.fullmatch(p[1]) and c == "point-to-point":
                self._p2p.add((name, p[1][10:]))
                return False
            if len(p) == 3 and family and p[1].startswith("interface "):
                intf = p[1][10:]
                prefix_match = re.fullmatch(
                    r"prefix-sid (?:algorithm ([0-9]+) )?(index|absolute) ([0-9]+)((?: (?:n-flag-clear|explicit-null|php-disable))*)",
                    c,
                )
                if prefix_match and (len(prefix_match[1] or "0") > 3 or len(prefix_match[3]) > 7):
                    _fail("Prefix SID value is too long")
                parsed = (prefix_match[2], int(prefix_match[3]), False) if prefix_match else None
                if _LOOPBACK.fullmatch("interface " + intf) and parsed:
                    if (name, family) not in {
                        (r["instance"], r["family"]) for r in self.config["enablement"]
                    }:
                        _fail("Prefix SID appears without SR-MPLS enabled for its IS-IS family")
                    kind, value, _ = parsed
                    algorithm = int(prefix_match[1]) if prefix_match[1] else 0
                    option_words = prefix_match[4].split()
                    opts = set(option_words)
                    if len(opts) != len(option_words) or (
                        "explicit-null" in opts and "php-disable" in opts
                    ):
                        _fail("Duplicate or conflicting prefix SID flags")
                    self.config["xr-prefix-sid"].append(
                        {
                            "instance": name,
                            "interface": intf,
                            "family": family,
                            "kind": kind,
                            "value": value,
                            "algorithm": algorithm,
                            "algorithm-configured": bool(prefix_match[1]),
                            "n-flag-clear": "n-flag-clear" in opts,
                            "explicit-null": "explicit-null" in opts,
                            "php-disable": "php-disable" in opts,
                        }
                    )
                    return True
                parsed = (
                    _sid_command(c, "adjacency-sid") if c.startswith("adjacency-sid ") else None
                )
                if _LINK.fullmatch("interface " + intf) and parsed:
                    if (name, intf) not in self._p2p:
                        _fail(
                            "Manual adjacency SID is modeled only on an explicit IS-IS point-to-point interface"
                        )
                    if (name, family) not in {
                        (r["instance"], r["family"]) for r in self.config["enablement"]
                    }:
                        _fail("Adjacency SID appears without SR-MPLS enabled for its IS-IS family")
                    self.config["adjacency-sid"].append(
                        {
                            "instance": name,
                            "interface": intf,
                            "family": family,
                            "kind": parsed[0],
                            "value": parsed[1],
                            "protected": parsed[2],
                        }
                    )
                    return True
                if c.startswith(("prefix-sid", "adjacency-sid")):
                    _fail("Unsupported or misplaced IS-IS SID command")
            if len(p) == 2 and family and c.startswith("segment-routing prefix-sid-map "):
                if (name, family) not in {
                    (r["instance"], r["family"]) for r in self.config["enablement"]
                }:
                    _fail("Mapping advertisement requires IS-IS SR-MPLS enablement")
                match = re.fullmatch(
                    r"segment-routing prefix-sid-map (advertise-local(?: domain-wide)?|receive|receive disable)",
                    c,
                )
                if not match:
                    _fail("Unsupported IS-IS prefix-SID mapping command")
                value = match[1]
                key = (name, family)
                row = next(
                    (
                        r
                        for r in self.config["mapping-advertisement"]
                        if (r["instance"], r["family"]) == key
                    ),
                    None,
                )
                if row is None:
                    row = {
                        "instance": name,
                        "family": family,
                        "advertise-local": False,
                        "domain-wide": False,
                        "receive": True,
                        "receive-configured": False,
                    }
                    self.config["mapping-advertisement"].append(row)
                if value.startswith("advertise-local"):
                    if key in self._map_advertise_seen:
                        _fail("Duplicate IS-IS local mapping advertisement")
                    self._map_advertise_seen.add(key)
                    row["advertise-local"] = True
                    row["domain-wide"] = value.endswith("domain-wide")
                else:
                    if key in self._map_receive_seen:
                        _fail("Duplicate IS-IS mapping receive setting")
                    self._map_receive_seen.add(key)
                    row["receive"] = value != "receive disable"
                    row["receive-configured"] = True
                return True
            if any(x.startswith("segment-routing") for x in p[1:]) or c.startswith(
                ("segment-routing", "prefix-sid", "adjacency-sid")
            ):
                _fail("Unsupported or misplaced SR-MPLS IS-IS command")
            return False
        if not p and c in {"segment-routing", "segment-routing mapping-server"}:
            return False
        if p == ("segment-routing",) and c == "mapping-server":
            return False
        if p == ("segment-routing", "mapping-server") and c == "prefix-sid-map":
            return False
        if (
            len(p) == 3
            and p[:2] == ("segment-routing", "mapping-server")
            and p[2] == "prefix-sid-map"
            and c in {"address-family ipv4", "address-family ipv6"}
        ):
            return False
        if (
            len(p) == 4
            and p[:3] == ("segment-routing", "mapping-server", "prefix-sid-map")
            and p[3] in {"address-family ipv4", "address-family ipv6"}
        ):
            m = _MAP_PREFIX.fullmatch(c)
            if not m:
                _fail("Unsupported mapping-server entry")
            if len(m[2]) > 7 or len(m[3]) > 7:
                _fail("Mapping-server SID value is too long")
            family = p[3].split()[-1]
            net = _prefix(m[1], family)
            self.config["mapping-server"].append(
                {"family": family, "prefix": str(net), "first-sid": int(m[2]), "range": int(m[3])}
            )
            return True
        if p and (p[0] == "segment-routing" or c.startswith("segment-routing")):
            _fail("Unsupported IOS XR segment-routing mapping-server command")
        return False

    def data(self):
        if not any(
            self.config[k]
            for k in (
                "enablement",
                "xr-prefix-sid",
                "adjacency-sid",
                "mapping-server",
                "mapping-advertisement",
            )
        ):
            return None
        data = {**self.config}
        _validate(data)
        return data


def validate(data):
    _validate(data)


def render(profile, data, *, include_enablement=True):
    if profile != "iosxr":
        _fail()
    _validate(data)
    out = []
    if include_enablement:
        by_instance = {}
        for row in data["enablement"]:
            by_instance.setdefault(row["instance"], []).append(row)
        for name, rows in by_instance.items():
            for row in rows:
                out.extend(
                    [
                        f"router isis {name}",
                        f" address-family {row['family']} unicast",
                        "  segment-routing mpls" + (" sr-prefer" if row["sr-prefer"] else ""),
                    ]
                )
    for field in ("xr-prefix-sid", "adjacency-sid"):
        for row in data[field]:
            lines = _interface_sid_lines(field, row)
            out.extend(
                [
                    f"router isis {row['instance']}",
                    f" interface {row['interface']}",
                    *lines,
                ]
            )
    if data["mapping-server"]:
        out.extend(["segment-routing", " mapping-server", "  prefix-sid-map"])
        for family in ("ipv4", "ipv6"):
            rows = [r for r in data["mapping-server"] if r["family"] == family]
            if rows:
                out.append(f"   address-family {family}")
                out.extend(f"    {r['prefix']} {r['first-sid']} range {r['range']}" for r in rows)
    for row in data["mapping-advertisement"]:
        out.extend([f"router isis {row['instance']}", f" address-family {row['family']} unicast"])
        if row["advertise-local"]:
            out.append(
                "  segment-routing prefix-sid-map advertise-local"
                + (" domain-wide" if row["domain-wide"] else "")
            )
        if row["receive-configured"]:
            out.append(
                "  segment-routing prefix-sid-map receive"
                + (" disable" if not row["receive"] else "")
            )
    return "\n".join(out) + ("\n" if out else "")


SID_LISTS = ("xr-prefix-sid", "adjacency-sid", "mapping-server", "mapping-advertisement")


def _interface_sid_lines(field, row):
    """Return the shared child commands used by standalone and scoped renderers."""
    if field == "xr-prefix-sid":
        words = []
        if row["algorithm-configured"]:
            words.extend(["algorithm", str(row["algorithm"])])
        words.extend([row["kind"], str(row["value"])])
        words.extend(k for k in ("n-flag-clear", "explicit-null", "php-disable") if row[k])
        return [f"  address-family {row['family']} unicast", "   prefix-sid " + " ".join(words)]
    if field == "adjacency-sid":
        return [
            "  point-to-point",
            f"  address-family {row['family']} unicast",
            f"   adjacency-sid {row['kind']} {row['value']}"
            + (" protected" if row["protected"] else ""),
        ]
    _fail("Unsupported interface SID field")


def shared_data(segment):
    """Adapt the single XR activation list to the SID-specific projection."""
    auxiliary = segment.get("sid")
    if auxiliary is not None and (
        not isinstance(auxiliary, dict)
        or set(auxiliary) != set(SID_LISTS)
        or not any(auxiliary.values())
    ):
        _fail("Invalid or empty IOS XR SID settings")
    return {
        "profile": "iosxr",
        "enablement": [
            {
                "instance": r["instance"],
                "family": r["family"],
                "sr-prefer": r.get("sr-prefer", False),
            }
            for r in segment["isis"]
        ],
        **(auxiliary or {key: [] for key in SID_LISTS}),
    }


def scoped_commands(segment):
    """Place each child on its actual address family, without repeating any IS-IS parent."""
    commands = {}
    if not segment:
        return commands
    data = shared_data(segment)
    for row in data["enablement"]:
        key = (row["instance"], row["family"] + "-unicast")
        commands[key] = ["segment-routing mpls" + (" sr-prefer" if row["sr-prefer"] else "")]
    for row in data["mapping-advertisement"]:
        lines = commands[row["instance"], row["family"] + "-unicast"]
        if row["advertise-local"]:
            lines.append(
                "segment-routing prefix-sid-map advertise-local"
                + (" domain-wide" if row["domain-wide"] else "")
            )
        if row["receive-configured"]:
            lines.append(
                "segment-routing prefix-sid-map receive" + ("" if row["receive"] else " disable")
            )
    for field in ("xr-prefix-sid", "adjacency-sid"):
        for row in data[field]:
            key = row["instance"], row["interface"], row["family"] + "-unicast"
            interface_commands = _interface_sid_lines(field, row)
            # Scoped renderer owns the interface and AF parents. Keep only the SID leaf here;
            # adjacency's point-to-point prerequisite is rendered by the caller's link model.
            commands.setdefault(key, []).append(interface_commands[-1].strip())
    return commands


def mapping_lines(rows):
    out = []
    if rows:
        out.extend(["segment-routing", " mapping-server", "  prefix-sid-map"])
        last = None
        for row in rows:
            if row["family"] != last:
                last = row["family"]
                out.append(f"   address-family {last}")
            out.append(f"    {row['prefix']} {row['first-sid']} range {row['range']}")
    return out


def validate_bindings(segment, processes):
    """Reject modeled contradictions. External allocation and hardware remain review items."""
    if not isinstance(segment, dict) or not isinstance(processes, list):
        _fail("Invalid IOS XR SID binding scope")
    sid = segment.get("sid")
    if not isinstance(sid, dict):
        _fail("Missing IOS XR SID data")
    attachments = {}
    for process in processes:
        if not isinstance(process, dict) or process.get("profile") != "iosxr":
            continue
        instance = process.get("id")
        links = process.get("interface", [])
        if not isinstance(instance, str) or not isinstance(links, list):
            _fail("Invalid IOS XR IS-IS process attachment scope")
        for link in links:
            if not isinstance(link, dict) or not isinstance(link.get("name"), str):
                _fail("Invalid IOS XR IS-IS interface attachment")
            if not isinstance(link.get("address-family", []), list):
                _fail("Invalid IOS XR IS-IS interface address-family")
            for af in link.get("address-family", []):
                if not isinstance(af, str) or af not in {"ipv4-unicast", "ipv6-unicast"}:
                    _fail("Invalid IOS XR IS-IS interface address-family")
                key = (instance, link["name"], af.split("-")[0])
                if key in attachments:
                    _fail("Ambiguous duplicate IOS XR IS-IS interface address-family")
                attachments[key] = link
    for kind in ("xr-prefix-sid", "adjacency-sid"):
        for row in sid[kind]:
            link = attachments.get((row["instance"], row["interface"], row["family"]))
            if not link or link.get("enabled") is not True:
                _fail("SID requires the corresponding IS-IS interface and address family")
            if kind == "adjacency-sid" and link.get("network-type") != "point-to-point":
                _fail("Adjacency SID requires an explicit point-to-point link")
    # Prefix and mapping indexes refer to the SRGB. Adjacency indexes
    # refer to the SRLB. Identical offsets can be valid in disjoint blocks.
    local = segment.get("srlb")
    adj_labels = set()
    for row in sid["adjacency-sid"]:
        if row["kind"] == "index" and not local:
            continue
        label = row["value"] + (local["first"] if row["kind"] == "index" else 0)
        if local and not local["first"] <= label <= local["last"]:
            _fail("Adjacency SID falls outside the configured local block")
        if label in adj_labels:
            _fail("Duplicate resolved adjacency label")
        adj_labels.add(label)
    srgb = segment.get("srgb", [])
    if not isinstance(srgb, list):
        _fail("Invalid IOS XR SRGB binding")
    if srgb:
        if len(srgb) != 1:
            _fail("SID allocation requires at most one validated SRGB")
        (block,) = srgb
        if (
            not isinstance(block, dict)
            or type(block.get("first")) is not int
            or type(block.get("last")) is not int
        ):
            _fail("Invalid IOS XR SRGB binding")
        low, high = block["first"], block["last"]
        labels = set()
        for row in sid["xr-prefix-sid"]:
            label = row["value"] + (low if row["kind"] == "index" else 0)
            if not low <= label <= high or label in labels:
                _fail("Duplicate or out-of-block IOS XR prefix label")
            labels.add(label)
        # Mapping-server ranges are indices into this SRGB. Reject collisions with
        # locally configured prefix SIDs after resolving both to MPLS labels.
        for row in sid["mapping-server"]:
            start = low + row["first-sid"]
            end = start + row["range"] - 1
            if end > high or any(start <= v <= end for v in labels):
                _fail("Mapping range conflicts with the configured label block or prefix")
        if any(low <= label <= high for label in adj_labels):
            _fail("Adjacency SID overlaps the global block")
    else:
        # Index and absolute forms cannot be compared safely without a configured SRGB.
        # Reject only exact same numeric values across forms, which is an ambiguity.
        prefix_index = {r["value"] for r in sid["xr-prefix-sid"] if r["kind"] == "index"}
        prefix_absolute = {r["value"] for r in sid["xr-prefix-sid"] if r["kind"] == "absolute"}
        if prefix_index & prefix_absolute:
            _fail("Ambiguous prefix SID index/absolute allocation without an SRGB")
        if adj_labels & prefix_absolute or (
            local and any(local["first"] <= label <= local["last"] for label in prefix_absolute)
        ):
            _fail("Absolute prefix SID overlaps the local label space")
        for row in sid["mapping-server"]:
            if any(row["first-sid"] <= v < row["first-sid"] + row["range"] for v in prefix_index):
                _fail("Local prefix index overlaps the mapping range")


def references(segment, interfaces, ref):
    sid = segment.get("sid")
    if not sid:
        return
    ports = {p["name"]: p["config"] for p in interfaces}
    for key in ("xr-prefix-sid", "adjacency-sid"):
        for n, row in enumerate(sid[key], 1):
            addresses = ports.get(row["interface"], {}).get("address", [])
            ref(
                "xr-" + key.removeprefix("xr-") + "-interface-address",
                n,
                any(
                    ipaddress.ip_interface(ip).version == int(row["family"][-1]) for ip in addresses
                ),
            )
    for n, row in enumerate(sid["mapping-advertisement"], 1):
        if row["advertise-local"]:
            ref(
                "xr-local-prefix-sid-map",
                n,
                any(m["family"] == row["family"] for m in sid["mapping-server"]),
            )
