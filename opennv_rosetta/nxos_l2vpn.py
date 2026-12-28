"""Nexus 7000 NX-OS Ethernet VPWS and manually configured VPLS services."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError, text_value
from .switching import compact, expand

PROFILES = {"nxos"}
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}")
_NUMBER = r"[1-9][0-9]{0,9}"
_PORT_PATH = r"[0-9]{1,3}(?:/[0-9]{1,3}){1,2}(?:\.[1-9][0-9]{0,8})?"
_PORT = re.compile(rf"Ethernet({_PORT_PATH})")
_NATIVE_PORT = rf"(?i:ethernet) ?({_PORT_PATH})"
_EFP = re.compile(rf"service instance ({_NUMBER}) ethernet")
_PW = re.compile(rf"interface (?i:pseudowire) ?({_NUMBER})")
_XCONNECT = re.compile(r"l2vpn xconnect context (\S+)")
_VFI = re.compile(r"l2vpn vfi context (\S+)")
_BRIDGE = re.compile(rf"bridge-domain ({_NUMBER})")
_VLAN = re.compile(rf"vlan (?:configuration )?({_NUMBER})")
_TAG = re.compile(rf"encapsulation dot1[qQ] ({_NUMBER})")
_MEMBER = re.compile(rf"member {_NATIVE_PORT}(?: service-instance ({_NUMBER}))?")
_BRIDGE_MEMBER = re.compile(rf"member {_NATIVE_PORT} service instance ({_NUMBER})")
_PW_MEMBER = re.compile(rf"member (?i:pseudowire) ?({_NUMBER})")
_INLINE_PW = re.compile(
    rf"member (?i:pseudowire) ?({_NUMBER}) (\S+) ({_NUMBER}) encapsulation mpls"
)
_LISTS = {
    "nx-l2vpn-pw",
    "nx-l2vpn-xconnect",
    "nx-l2vpn-vfi",
    "nx-l2vpn-efp",
    "nx-vpls-vlan",
    "nx-vpls-bridge-domain",
}


def _require(condition):
    if not condition:
        raise ConfigError("Invalid or unsupported Nexus Ethernet L2VPN service")


def _name(value):
    _require(isinstance(value, str) and _NAME.fullmatch(value) is not None)


def _bound(value, maximum, minimum=1):
    _require(type(value) is int and minimum <= value <= maximum)


def _port(value, *, physical=False):
    match = _PORT.fullmatch(value) if isinstance(value, str) else None
    _require(match is not None)
    path, _, subinterface = match[1].partition(".")
    _require(all(str(int(number)) == number for number in path.split("/")))
    _require(all(int(number) <= 253 for number in path.split("/")))
    _require(not physical or not subinterface)


def _peer(value):
    _require(isinstance(value, str))
    try:
        address = ipaddress.IPv4Address(value)
    except ValueError as exc:
        raise ConfigError("Invalid Nexus pseudowire peer") from exc
    _require(
        not (
            address.is_unspecified
            or address.is_multicast
            or address.is_loopback
            or address.is_reserved
            or address.is_link_local
        )
    )
    return address


def _once(row, key, value):
    _require(key not in row)
    row[key] = value


def _unique(seen, value):
    _require(value not in seen)
    seen.add(value)


def _description(row):
    if "description" in row:
        value = row["description"]
        _require(isinstance(value, str) and len(value) <= 254 and text_value(value) == value)


def _ac(row, *, physical=False):
    _require(isinstance(row, dict) and "interface" in row)
    _require(set(row) <= {"interface", "service-instance"})
    _port(row["interface"], physical=physical)
    if "service-instance" in row:
        _bound(row["service-instance"], 4000)
    if physical:
        _require("service-instance" in row)
    return (row["interface"], row.get("service-instance"))


def _reserve(value):
    _require(isinstance(value, str))
    values = expand(value)
    _require(values and min(values) >= 2 and max(values) <= 967)
    return values


def validate(data):
    _require(isinstance(data, dict) and data.get("profile") == "nxos")
    _require(
        set(data) <= _LISTS | {"profile", "l2vpn-enabled", "evc-command", "bridge-domain-range"}
        and len(data) > 1
    )
    for collection in _LISTS & set(data):
        _require(isinstance(data[collection], list) and data[collection])
    if "l2vpn-enabled" in data:
        _require(data["l2vpn-enabled"] is True)
    if "evc-command" in data:
        _require(data["evc-command"] in ("feature", "l2vpn-feature", "l2vpn-context"))
    if "bridge-domain-range" in data:
        reserved = _reserve(data["bridge-domain-range"])
        _require(compact(reserved) == data["bridge-domain-range"])
    else:
        reserved = None
    pws = {}
    pw_mtus = {}
    endpoints = set()
    for row in data.get("nx-l2vpn-pw", []):
        _require(
            isinstance(row, dict)
            and {"id", "encapsulation", "neighbor", "vc-id"} <= set(row)
            and set(row)
            <= {"id", "encapsulation", "neighbor", "vc-id", "control-word", "mtu", "description"}
        )
        _bound(row["id"], 8192)
        _require(row["id"] not in pws and row["encapsulation"] == "mpls")
        _bound(row["vc-id"], 4294967295)
        address = _peer(row["neighbor"])
        _unique(endpoints, (address, row["vc-id"]))
        pws[row["id"]] = address
        pw_mtus[row["id"]] = row.get("mtu", 1500)
        if "control-word" in row:
            _require(row["control-word"] in ("include", "exclude"))
        if "mtu" in row:
            _bound(row["mtu"], 9216, 576)
        _description(row)

    efps, efp_tags = {}, set()
    for row in data.get("nx-l2vpn-efp", []):
        _require(
            isinstance(row, dict)
            and {"interface", "service-instance", "vlan-id"} <= set(row)
            and set(row) <= {"interface", "service-instance", "vlan-id", "enabled"}
        )
        key = _ac({name: row[name] for name in ("interface", "service-instance")}, physical=True)
        _require(key not in efps)
        _bound(row["vlan-id"], 967, 2)
        _unique(efp_tags, (row["interface"], row["vlan-id"]))
        efps[key] = row["vlan-id"]
        if "enabled" in row:
            _require(type(row["enabled"]) is bool)

    used_ac, used_pw, circuits = set(), set(), set()
    for row in data.get("nx-l2vpn-xconnect", []):
        _require(
            isinstance(row, dict)
            and "name" in row
            and set(row) <= {"name", "internetworking", "attachment", "pw-id", "inline-pw"}
            and bool({"attachment", "pw-id"} & set(row))
        )
        _name(row["name"])
        _unique(circuits, row["name"])
        if "internetworking" in row:
            _require(row["internetworking"] in ("ethernet", "vlan"))
        if "attachment" in row:
            key = _ac(row["attachment"])
            # An entire subinterface can belong to only one circuit. For a
            # physical parent the explicit service-instance identifies its EFP.
            if "." in key[0]:
                key = (key[0], None)
            _unique(used_ac, key)
        if "pw-id" in row:
            _bound(row["pw-id"], 8192)
            _unique(used_pw, row["pw-id"])
        if "inline-pw" in row:
            peer = row["inline-pw"]
            _require(
                "pw-id" in row
                and row["pw-id"] not in pws
                and isinstance(peer, dict)
                and set(peer) == {"neighbor", "vc-id"}
            )
            _bound(peer["vc-id"], 4294967295)
            _unique(endpoints, (_peer(peer["neighbor"]), peer["vc-id"]))

    vfis, vpn_ids = set(), set()
    for row in data.get("nx-l2vpn-vfi", []):
        _require(
            isinstance(row, dict)
            and {"name", "vpn-id"} <= set(row)
            and set(row) <= {"name", "vpn-id", "vpn-id-keyword", "description", "pw-id", "peer"}
            and (row.get("pw-id") or row.get("peer"))
        )
        _name(row["name"])
        _unique(vfis, row["name"])
        _bound(row["vpn-id"], 4294967295)
        _unique(vpn_ids, row["vpn-id"])
        _description(row)
        if "vpn-id-keyword" in row:
            _require(row["vpn-id-keyword"] is True)
        vfi_peers = set()
        for key in ("pw-id", "peer"):
            if key in row:
                _require(isinstance(row[key], list) and row[key])
        service_mtus = set()
        for pw_id in row.get("pw-id", []):
            _bound(pw_id, 8192)
            _unique(used_pw, pw_id)
            if pw_id in pws:
                _unique(vfi_peers, pws[pw_id])
                service_mtus.add(pw_mtus[pw_id])
        _require(len(service_mtus) <= 1)
        for peer in row.get("peer", []):
            address = _peer(peer)
            _unique(vfi_peers, address)
            _unique(endpoints, (address, row["vpn-id"]))

    used_vfis, binding_ids = set(), set()
    for row in data.get("nx-vpls-vlan", []):
        _require(isinstance(row, dict) and set(row) == {"vlan-id", "vfi"})
        _bound(row["vlan-id"], 4094)
        _name(row["vfi"])
        _unique(used_vfis, row["vfi"])
        _unique(binding_ids, row["vlan-id"])
        if reserved is not None:
            _require(row["vlan-id"] not in reserved)
    for row in data.get("nx-vpls-bridge-domain", []):
        _require(
            isinstance(row, dict)
            and {"domain-id", "vfi"} <= set(row)
            and set(row) <= {"domain-id", "vfi", "nx-vpls-bridge-member"}
        )
        domain = row["domain-id"]
        _bound(domain, 967, 2)
        _name(row["vfi"])
        _unique(used_vfis, row["vfi"])
        _unique(binding_ids, domain)
        if reserved is not None:
            _require(domain in reserved)
        if "nx-vpls-bridge-member" in row:
            _require(
                isinstance(row["nx-vpls-bridge-member"], list) and row["nx-vpls-bridge-member"]
            )
        for member in row.get("nx-vpls-bridge-member", []):
            key = _ac(member, physical=True)
            _unique(used_ac, key)
            if key in efps:
                _require(efps[key] == domain)

    # Port-mode ACs own the full attachment, including any service instances.
    parent_claims = {name for name, si in used_ac if si is None and "." not in name}
    _require(not any(name.split(".")[0] in parent_claims for name, _ in efps))
    _require(
        not any(
            name.split(".")[0] in parent_claims and (si is not None or "." in name)
            for name, si in used_ac
        )
    )


def validate_device(device):
    data = device["nxos-l2vpn"]
    entries = device.get("interfaces", {}).get("interface", [])
    interfaces = {row["name"].casefold(): row["config"] for row in entries}
    _require(len(interfaces) == len(entries))
    _require(not any(name.startswith("pseudowire") for name in interfaces))
    local_efps = {
        (row["interface"], row["service-instance"]) for row in data.get("nx-l2vpn-efp", [])
    }
    tags = {(row["interface"].casefold(), row["vlan-id"]) for row in data.get("nx-l2vpn-efp", [])}
    bound_parents = {interface.casefold() for interface, _ in local_efps}
    port_mode_parents = set()
    simple = {"name", "description", "enabled", "mtu"}
    for interface, _ in local_efps:
        cfg = interfaces.get(interface.casefold())
        _require(cfg is not None and set(cfg) <= simple | {"routed"})
        _require("routed" not in cfg or cfg["routed"] is True)
    for row in data.get("nx-l2vpn-xconnect", []):
        member = row.get("attachment")
        if not member:
            continue
        interface = member["interface"]
        parent, _, subinterface = interface.casefold().partition(".")
        bound_parents.add(parent)
        if not subinterface and "service-instance" not in member:
            port_mode_parents.add(parent)
        cfg = interfaces.get(interface.casefold())
        if cfg is None:
            continue  # Separate fragment; checked by check_references().
        if "." in interface:
            _require(set(cfg) <= simple | {"dot1q"})
            tag = cfg.get("dot1q", {})
            _require(set(tag) == {"outer-id"} and 2 <= tag["outer-id"] <= 967)
            if "service-instance" in member:
                _require(member["service-instance"] == tag["outer-id"])
        else:
            _require(set(cfg) <= simple | {"routed"})
            _require("routed" not in cfg or cfg["routed"] is True)
    for bridge in data.get("nx-vpls-bridge-domain", []):
        for member in bridge.get("nx-vpls-bridge-member", []):
            cfg = interfaces.get(member["interface"].casefold())
            if cfg is not None:
                _require(set(cfg) <= simple | {"routed"})
                _require("routed" not in cfg or cfg["routed"] is True)

    for name, cfg in interfaces.items():
        parent, _, subinterface = name.partition(".")
        if not subinterface or parent not in bound_parents:
            continue
        _require(parent not in port_mode_parents)
        if "dot1q" in cfg:
            _unique(tags, (parent, cfg["dot1q"]["outer-id"]))
    # Cisco separates bridge-domain EFPs from VLAN switchports and VFI bindings.
    domains = {row["domain-id"] for row in data.get("nx-vpls-bridge-domain", [])}
    vpls_vlans = {row["vlan-id"] for row in data.get("nx-vpls-vlan", [])}
    for cfg in interfaces.values():
        _require(cfg.get("access-vlan") not in domains and cfg.get("native-vlan") not in domains)
        if "trunk-allowed" in cfg:
            _require(not domains.intersection(expand(cfg["trunk-allowed"])))
    vni_vlans = {row["vlan"] for row in device.get("cisco-nve", {}).get("cisco-vlan-vni", [])}
    _require(not (domains | vpls_vlans) & vni_vlans)


class Projection:
    def __init__(self, profile):
        _require(profile == "nxos")
        self.config = {"profile": profile}
        self.sections = {}
        self.efps = {}
        self._l2vpn_context = False

    def _section(self, path, collection, row):
        _require(path not in self.sections)
        self.sections[path] = (collection, row)
        self.config.setdefault(collection, []).append(row)

    def _pw(self, row, line):
        if line == "encapsulation mpls":
            _once(row, "encapsulation", "mpls")
        elif match := re.fullmatch(rf"neighbor (\S+) ({_NUMBER})", line):
            _once(row, "neighbor", match[1])
            _once(row, "vc-id", int(match[2]))
        elif match := re.fullmatch(r"control-word (include|exclude)", line):
            _once(row, "control-word", match[1])
        elif match := re.fullmatch(rf"mtu ({_NUMBER})", line):
            _once(row, "mtu", int(match[1]))
        elif line.startswith("description "):
            _once(row, "description", text_value(line[12:]))
        else:
            _require(False)
        return True

    def _xconnect(self, row, line):
        if match := re.fullmatch(r"internetworking (ethernet|vlan)", line):
            _once(row, "internetworking", match[1])
        elif match := _MEMBER.fullmatch(line):
            attachment = {"interface": "Ethernet" + match[1]}
            if match[2]:
                attachment["service-instance"] = int(match[2])
            _once(row, "attachment", attachment)
        elif match := _INLINE_PW.fullmatch(line):
            _once(row, "pw-id", int(match[1]))
            _once(row, "inline-pw", {"neighbor": match[2], "vc-id": int(match[3])})
        elif match := _PW_MEMBER.fullmatch(line):
            _once(row, "pw-id", int(match[1]))
        else:
            _require(False)
        return True

    def _vfi(self, row, line):
        if match := re.fullmatch(rf"vpn (id )?({_NUMBER})", line):
            _once(row, "vpn-id", int(match[2]))
            if match[1]:
                row["vpn-id-keyword"] = True
        elif match := _PW_MEMBER.fullmatch(line):
            row.setdefault("pw-id", []).append(int(match[1]))
        elif match := re.fullmatch(r"member (\S+) encapsulation mpls", line):
            row.setdefault("peer", []).append(match[1])
        elif line.startswith("description "):
            _once(row, "description", text_value(line[12:]))
        else:
            _require(False)
        return True

    def _bridge(self, row, line):
        if match := re.fullmatch(r"member vfi (\S+)", line):
            _once(row, "vfi", match[1])
        elif match := _BRIDGE_MEMBER.fullmatch(line):
            row.setdefault("nx-vpls-bridge-member", []).append(
                {"interface": "Ethernet" + match[1], "service-instance": int(match[2])}
            )
        else:
            _require(False)
        return True

    def consume(self, statement):
        parents, line = statement.parents, statement.command
        if not parents:
            if line == "l2vpn":
                _require(not self._l2vpn_context)
                self._l2vpn_context = True
            elif line == "feature mpls l2vpn":
                _once(self.config, "l2vpn-enabled", True)
            elif line in {"feature evc", "l2vpn feature evc"}:
                _once(
                    self.config,
                    "evc-command",
                    "feature" if line == "feature evc" else "l2vpn-feature",
                )
            elif match := re.fullmatch(r"system bridge-domain (\S+)", line):
                _once(self.config, "bridge-domain-range", compact(_reserve(match[1])))
            elif match := _PW.fullmatch(line):
                self._section((line,), "nx-l2vpn-pw", {"id": int(match[1])})
            elif line.lower().startswith("interface pseudowire"):
                _require(False)
            elif match := _XCONNECT.fullmatch(line):
                self._section((line,), "nx-l2vpn-xconnect", {"name": match[1]})
            elif match := _VFI.fullmatch(line):
                self._section((line,), "nx-l2vpn-vfi", {"name": match[1]})
            elif match := _BRIDGE.fullmatch(line):
                self._section((line,), "nx-vpls-bridge-domain", {"domain-id": int(match[1])})
            else:
                return False
            return True
        if parents == ("l2vpn",):
            _require(self._l2vpn_context and line == "feature evc")
            _once(self.config, "evc-command", "l2vpn-context")
            return True
        if parents in self.sections:
            collection, row = self.sections[parents]
            handler = {
                "nx-l2vpn-pw": self._pw,
                "nx-l2vpn-xconnect": self._xconnect,
                "nx-l2vpn-vfi": self._vfi,
                "nx-vpls-bridge-domain": self._bridge,
            }[collection]
            return handler(row, line)
        if len(parents) == 1:
            if (vlan := _VLAN.fullmatch(parents[0])) and (
                match := re.fullmatch(r"member vfi (\S+)", line)
            ):
                self.config.setdefault("nx-vpls-vlan", []).append(
                    {"vlan-id": int(vlan[1]), "vfi": match[1]}
                )
                return True
            if (interface := re.fullmatch(rf"interface {_NATIVE_PORT}", parents[0])) and (
                efp := _EFP.fullmatch(line)
            ):
                path = (*parents, line)
                _require(path not in self.efps)
                row = {"interface": "Ethernet" + interface[1], "service-instance": int(efp[1])}
                self.efps[path] = row
                self.config.setdefault("nx-l2vpn-efp", []).append(row)
                return True
        if parents in self.efps:
            row = self.efps[parents]
            if match := _TAG.fullmatch(line):
                _once(row, "vlan-id", int(match[1]))
            elif line in {"shutdown", "no shutdown"}:
                _once(row, "enabled", line == "no shutdown")
            else:
                _require(False)
            return True
        return False

    def data(self):
        if self._l2vpn_context:
            _require(self.config.get("evc-command") == "l2vpn-context")
        if len(self.config) == 1:
            return None
        validate(self.config)
        return self.config


def _attachment(member, keyword="service-instance"):
    reference = f"member {member['interface']}"
    if "service-instance" in member:
        reference += f" {keyword} {member['service-instance']}"
    return reference


def preserve_efp_interface_spelling(native, data, interfaces):
    """Use the already modeled generic port name for emitted EFP sections.

    EFP references use canonical Ethernet names, but the generic NX-OS port
    model preserves compact interface header case. Reuse that header spelling
    when emitting a service instance so it does not create a second port.
    """
    names = {row["name"].casefold(): row["name"] for row in interfaces}
    headers = {}
    for row in data.get("nx-l2vpn-efp", []):
        canonical = row["interface"]
        actual = names.get(canonical.casefold(), canonical)
        if actual != canonical:
            headers[f"interface {canonical}\n"] = f"interface {actual}\n"
    if not headers:
        return native
    lines = native.splitlines(keepends=True)
    for index, line in enumerate(lines[:-1]):
        if line in headers and _EFP.fullmatch(lines[index + 1].strip()):
            lines[index] = headers[line]
    return "".join(lines)


def render(profile, data):
    _require(profile == "nxos")
    validate(data)
    lines = []
    if data.get("l2vpn-enabled"):
        lines.append("feature mpls l2vpn")
    if "evc-command" in data:
        lines.extend(
            {
                "feature": ["feature evc"],
                "l2vpn-feature": ["l2vpn feature evc"],
                "l2vpn-context": ["l2vpn", " feature evc", "!"],
            }[data["evc-command"]]
        )
    if "bridge-domain-range" in data:
        lines.append(f"system bridge-domain {data['bridge-domain-range']}")
    for row in data.get("nx-l2vpn-pw", []):
        lines.append(f"interface pseudowire {row['id']}")
        for key in ("description", "control-word", "mtu"):
            if key in row:
                lines.append(f" {key} {row[key]}")
        lines.extend([f" neighbor {row['neighbor']} {row['vc-id']}", " encapsulation mpls", "!"])
    for row in data.get("nx-l2vpn-efp", []):
        lines.extend(
            [
                f"interface {row['interface']}",
                f" service instance {row['service-instance']} ethernet",
                f"  encapsulation dot1q {row['vlan-id']}",
            ]
        )
        if "enabled" in row:
            lines.append("  no shutdown" if row["enabled"] else "  shutdown")
        lines.append("!")
    for row in data.get("nx-l2vpn-xconnect", []):
        lines.append(f"l2vpn xconnect context {row['name']}")
        if "internetworking" in row:
            lines.append(f" internetworking {row['internetworking']}")
        if "attachment" in row:
            lines.append(" " + _attachment(row["attachment"]))
        if "pw-id" in row:
            line = f" member pseudowire {row['pw-id']}"
            if peer := row.get("inline-pw"):
                line += f" {peer['neighbor']} {peer['vc-id']} encapsulation mpls"
            lines.append(line)
        lines.append("!")
    for row in data.get("nx-l2vpn-vfi", []):
        lines.append(f"l2vpn vfi context {row['name']}")
        if "description" in row:
            lines.append(f" description {row['description']}")
        keyword = "vpn id" if row.get("vpn-id-keyword") else "vpn"
        lines.append(f" {keyword} {row['vpn-id']}")
        for pw_id in row.get("pw-id", []):
            lines.append(f" member pseudowire {pw_id}")
        for peer in row.get("peer", []):
            lines.append(f" member {peer} encapsulation mpls")
        lines.append("!")
    for row in data.get("nx-vpls-vlan", []):
        lines.extend([f"vlan configuration {row['vlan-id']}", f" member vfi {row['vfi']}", "!"])
    for row in data.get("nx-vpls-bridge-domain", []):
        lines.extend([f"bridge-domain {row['domain-id']}", f" member vfi {row['vfi']}"])
        for member in row.get("nx-vpls-bridge-member", []):
            lines.append(" " + _attachment(member, keyword="service instance"))
        lines.append("!")
    return "\n".join(lines) + "\n"
