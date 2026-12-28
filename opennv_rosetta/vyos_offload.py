"""VyOS kernel Ethernet features and nftables flowtable declarations."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"vyos"}
# Keep prerequisites ahead of consumers in the candidate.
FLAGS = ("rx", "sg", "gso", "tso", "gro", "lro", "rps", "rfs", "hw-tc-offload")
ETH = re.compile("eth(?:0|[1-9][0-9]{0,4})")
LINK = re.compile(
    r"(?:eth|bond|br)(?:0|[1-9][0-9]{0,4})(?:\.([1-9][0-9]{0,3}))?|(?:tun|wg)(?:0|[1-9][0-9]{0,4})"
)
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,62}")
DESC = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .,:_/-]{0,126}")
GLOBAL = ("global-options", "state-policy", "offload", "offload-target")


def _need(valid):
    if not valid:
        raise ConfigError("Invalid or conflicting VyOS offload configuration")


def valid_name(value):
    return isinstance(value, str) and NAME.fullmatch(value) is not None


def _put(row, field, value):
    _need(field not in row)
    row[field] = value


class Projection:
    def __init__(self, profile):
        _need(profile == "vyos")
        self.settings = {"profile": profile}
        self.ports = {}
        self.tables = {}

    def consume(self, statement):
        f = statement.fields
        if not isinstance(f, tuple) or len(f) < 3:
            return False
        if (
            f[1:3] == ("interfaces", "ethernet")
            and len(f) >= 5
            and f[4] in {"switchdev", "offload"}
        ):
            _need(f[0] == "set" and ETH.fullmatch(f[3]))
            row = self.ports.setdefault(f[3], {"name": f[3]})
            if f[4] == "switchdev":
                _need(len(f) == 5)
                _put(row, "switchdev", True)
            else:
                _need(len(f) == 6 and f[5] in FLAGS)
                row.setdefault("feature", []).append(f[5])
            return True
        if f[1:3] == ("firewall", "flowtable"):
            _need(f[0] == "set" and len(f) == 6 and valid_name(f[3]))
            row = self.tables.setdefault(f[3], {"name": f[3]})
            if f[4] == "interface":
                row.setdefault("interface", []).append(f[5])
            elif f[4] in {"offload", "description"}:
                _put(row, f[4], f[5])
            else:
                _need(False)
            return True
        if f[1] == "firewall" and f[2:5] == GLOBAL[:3]:
            _need(f[0] == "set" and len(f) == 7 and f[2:6] == GLOBAL)
            _put(self.settings, "state-policy-target", f[6])
            return True
        return False

    def data(self):
        if self.ports:
            self.settings["ethernet"] = list(self.ports.values())
        if self.tables:
            self.settings["flowtable"] = list(self.tables.values())
        return validate(self.settings) if len(self.settings) > 1 else None


def _rows(data, key):
    if key not in data:
        return
    rows = data[key]
    _need(isinstance(rows, list) and rows)
    names = set()
    for row in rows:
        _need(
            isinstance(row, dict) and isinstance(row.get("name"), str) and row["name"] not in names
        )
        names.add(row["name"])
        yield row


def validate(data):
    _need(isinstance(data, dict) and data.get("profile") == "vyos" and len(data) > 1)
    _need(data.keys() <= {"profile", "ethernet", "flowtable", "state-policy-target"})
    out = {"profile": "vyos"}
    ports = []
    for port in _rows(data, "ethernet"):
        _need(
            ETH.fullmatch(port["name"])
            and port.keys() <= {"name", "feature", "switchdev"}
            and len(port) > 1
        )
        if "switchdev" in port:
            _need(port["switchdev"] is True)
        item = dict(port)
        if "feature" in port:
            features = port["feature"]
            _need(
                isinstance(features, list)
                and features
                and all(isinstance(flag, str) and flag in FLAGS for flag in features)
            )
            _need(len(features) == len(set(features)))
            item["feature"] = sorted(features, key=FLAGS.index)
        ports.append(item)
    if ports:
        out["ethernet"] = sorted(ports, key=lambda x: x["name"])
    tables = []
    owned = set()
    for table in _rows(data, "flowtable"):
        _need(
            valid_name(table["name"])
            and table.keys() <= {"name", "description", "interface", "offload"}
        )
        if "description" in table:
            desc = table["description"]
            _need(isinstance(desc, str) and DESC.fullmatch(desc) and desc.strip() == desc)
        if "offload" in table:
            _need(table["offload"] in ("software", "hardware"))
        interfaces = table.get("interface")
        _need(isinstance(interfaces, list) and interfaces)
        for port in interfaces:
            _need(isinstance(port, str) and port not in owned)
            match = LINK.fullmatch(port)
            _need(match and (not match[1] or int(match[1]) <= 4094))
            owned.add(port)
        tables.append({**table, "interface": sorted(interfaces)})
    if tables:
        out["flowtable"] = sorted(tables, key=lambda x: x["name"])
    if "state-policy-target" in data:
        _need(valid_name(data["state-policy-target"]))
        out["state-policy-target"] = data["state-policy-target"]
    return out


def render(profile, data):
    _need(profile == "vyos")
    data = validate(data)
    lines = []
    for port in data.get("ethernet", []):
        root = f"set interfaces ethernet {port['name']}"
        if port.get("switchdev"):
            lines.append(root + " switchdev")
        lines.extend(root + " offload " + flag for flag in port.get("feature", []))
    for table in data.get("flowtable", []):
        root = f"set firewall flowtable {table['name']}"
        if "description" in table:
            lines.append(f"{root} description '{table['description']}'")
        lines.extend(root + " interface " + p for p in table["interface"])
        if "offload" in table:
            lines.append(root + " offload " + table["offload"])
    if target := data.get("state-policy-target"):
        lines.append("set firewall " + " ".join(GLOBAL) + " " + target)
    return "\n".join(lines) + "\n"


def targets(device):
    if target := device.get("vyos-offload", {}).get("state-policy-target"):
        yield target
    for chain in device.get("vyos-firewall-base", {}).get("base-chain", []):
        for rule in chain["base-rule"]:
            if "offload-target" in rule:
                yield rule["offload-target"]


def references(device, interfaces, ref):
    data = device.get("vyos-offload", {})
    ports = {p["name"]: p.get("feature", []) for p in data.get("ethernet", [])}
    tables = {t["name"] for t in data.get("flowtable", [])}
    for n, name in enumerate(targets(device), 1):
        ref("vyos-flowtable-target", n, name in tables)
    position = 0
    for table in data.get("flowtable", []):
        for port in table["interface"]:
            position += 1
            ref("vyos-flowtable-interface", position, port in interfaces or port in ports)
            if table.get("offload") == "hardware":
                ref(
                    "vyos-flowtable-hw-tc-offload", position, "hw-tc-offload" in ports.get(port, ())
                )


def issues(device):
    data = device.get("vyos-offload", {})
    flags = set()
    for port in data.get("ethernet", []):
        features = set(port.get("feature", []))
        flags.add("vyos-nic-driver-and-packet-path-review-required")
        if "lro" in features:
            flags.add("vyos-lro-unsafe-for-forwarding")
        if features & {"gso", "tso"} and "sg" not in features:
            flags.add("vyos-offload-scatter-gather-unconfirmed")
        if "tso" in features and "gso" not in features:
            flags.add("vyos-tso-software-fallback-unconfirmed")
        if port.get("switchdev") or "hw-tc-offload" in features:
            flags.add("vyos-hardware-offload-capability-unconfirmed")
    used = set(targets(device))
    if used:
        flags.add("vyos-flowtable-policy-bypass-and-tracking-review-required")
    if "state-policy-target" in data:
        flags.add("vyos-flowtable-global-state-policy-review-required")
    for table in data.get("flowtable", []):
        flags.add("vyos-flowtable-ingress-and-return-path-review-required")
        if table["name"] not in used:
            flags.add("vyos-flowtable-no-modeled-enrollment")
        if table.get("offload") == "hardware":
            flags.add("vyos-hardware-offload-capability-unconfirmed")
    return flags
