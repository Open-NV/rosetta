"""Cisco IOS XE and NX-OS NVE, VNI, anycast gateway, and ESI projections."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"iosxe", "nxos"}
_MAC = re.compile(r"(?:[0-9a-fA-F]{4}\.){2}[0-9a-fA-F]{4}")
_IFACE = re.compile(
    r"(?i:nve ?[1-9][0-9]{0,3}|port-channel ?[1-9][0-9]{0,4}|"
    r"vlan[1-9][0-9]{0,3}|loopback[0-9]+)"
)


def _canonical(name):
    _name(name)
    prefix, number = re.fullmatch(r"([A-Za-z-]+) ?([0-9]+)", name).groups()
    return {"nve": "nve", "port-channel": "Port-channel", "loopback": "Loopback", "vlan": "Vlan"}[
        prefix.lower()
    ] + number


def _fail(message="Unsupported or malformed Cisco fabric configuration"):
    raise ConfigError(message)


def _uint(text, low, high):
    if (
        not isinstance(text, str)
        or len(text) > len(str(high))
        or not re.fullmatch(r"(?:0|[1-9][0-9]*)", text)
    ):
        _fail("Invalid Cisco fabric numeric value")
    value = int(text)
    if not low <= value <= high:
        _fail("Cisco fabric numeric value out of range")
    return value


def _name(name):
    if not isinstance(name, str) or not _IFACE.fullmatch(name):
        _fail("Unsupported Cisco fabric interface")
    return name


def _find(rows, key, value):
    for row in rows:
        if row[key] == value:
            return row
    row = {key: value}
    rows.append(row)
    return row


def validate(data):
    if not isinstance(data, dict) or data.get("profile") not in PROFILES:
        _fail("Invalid Cisco fabric profile")
    profile = data["profile"]
    allowed = {
        "profile",
        "nve-interface",
        "cisco-vlan-vni",
        "anycast-gateway-mac",
        "cisco-anycast-interface",
        "iosxe-ethernet-segment",
        "feature",
        "evpn-multihoming",
        "multisite-site-id",
        "esi-system-mac",
        "cisco-esi-interface",
        "cisco-no-ip-interface",
    }
    if set(data) - allowed or len(data) == 1:
        _fail("Unsupported Cisco fabric data")
    if profile == "iosxe" and any(
        key in data
        for key in (
            "cisco-vlan-vni",
            "anycast-gateway-mac",
            "cisco-anycast-interface",
            "feature",
            "evpn-multihoming",
            "multisite-site-id",
            "esi-system-mac",
            "cisco-esi-interface",
        )
    ):
        _fail("NX-OS VLAN and anycast controls cannot be rendered on IOS XE")
    if profile == "nxos" and "iosxe-ethernet-segment" in data:
        _fail("IOS XE Ethernet segment definitions cannot be rendered on NX-OS")
    if profile == "nxos" and "evpn-multihoming" in data and data["evpn-multihoming"] != [None]:
        _fail("Invalid NX-OS EVPN multihoming activation")
    if "multisite-site-id" in data and (
        profile != "nxos"
        or not isinstance(data["multisite-site-id"], str)
        or not re.fullmatch(r"[1-9][0-9]{0,14}", data["multisite-site-id"])
        or int(data["multisite-site-id"]) > 281474976710655
    ):
        _fail("Invalid NX-OS EVPN Multi-Site site ID")
    if (
        profile == "nxos"
        and data.get("evpn-multihoming") == [None]
        and "esi-system-mac" not in data
    ):
        _fail("NX-OS EVPN multihoming requires a global system MAC")
    if "esi-system-mac" in data and (
        profile != "nxos"
        or data.get("evpn-multihoming") != [None]
        or not isinstance(data["esi-system-mac"], str)
        or not _MAC.fullmatch(data["esi-system-mac"])
    ):
        _fail("NX-OS ESI system MAC requires EVPN multihoming")
    if "feature" in data:
        features = data["feature"]
        if (
            profile != "nxos"
            or not isinstance(features, list)
            or not features
            or any(not isinstance(value, str) for value in features)
            or len(features) != len(set(features))
            or set(features) - {"nv-overlay", "vn-segment-vlan-based"}
        ):
            _fail("Invalid NX-OS fabric feature activation")
    if "anycast-gateway-mac" in data and (
        profile != "nxos"
        or not isinstance(data["anycast-gateway-mac"], str)
        or not _MAC.fullmatch(data["anycast-gateway-mac"])
    ):
        _fail("Invalid NX-OS anycast gateway MAC")
    nves = data.get("nve-interface", [])
    if not isinstance(nves, list) or ("nve-interface" in data and not nves):
        _fail("Invalid NVE list")
    seen_nve = set()
    for row in nves:
        if (
            not isinstance(row, dict)
            or set(row)
            - {
                "name",
                "source-interface",
                "host-reachability",
                "member-vni",
                "no-ip-address",
                "multisite-border-gateway-interface",
            }
            or not {"name", "source-interface", "host-reachability", "member-vni"} <= set(row)
        ):
            _fail("Incomplete NVE interface")
        if "no-ip-address" in row and (profile != "iosxe" or row["no-ip-address"] != [None]):
            _fail("Invalid empty marker for NVE no-ip-address")
        name = _name(row["name"])
        if not name.lower().startswith("nve") or name in seen_nve:
            _fail("Duplicate or invalid NVE interface")
        seen_nve.add(name)
        if not _canonical(_name(row["source-interface"])).startswith("Loopback"):
            _fail("NVE source-interface must be a loopback")
        if row["host-reachability"] != "bgp":
            _fail("NVE requires BGP host reachability")
        if "multisite-border-gateway-interface" in row:
            border_gateway = _canonical(_name(row["multisite-border-gateway-interface"]))
            if (
                profile != "nxos"
                or "multisite-site-id" not in data
                or not border_gateway.startswith("Loopback")
                or border_gateway == _canonical(row["source-interface"])
            ):
                _fail("NX-OS Multi-Site BGW requires a distinct loopback and site ID")
        members = row["member-vni"]
        if not isinstance(members, list) or not members:
            _fail("NVE requires at least one VNI member")
        seen_vni = set()
        minimum = 4096 if profile == "iosxe" else 1
        for member in members:
            if (
                not isinstance(member, dict)
                or not {"vni", "replication"} <= member.keys()
                or member.keys() - {"vni", "replication", "multisite-ingress-replication"}
            ):
                _fail("Invalid NVE member")
            if "multisite-ingress-replication" in member and (
                member["multisite-ingress-replication"] is not True
                or profile != "nxos"
                or "multisite-border-gateway-interface" not in row
            ):
                _fail("Multi-Site replication requires an NX-OS border gateway")
            vni = member["vni"]
            maximum = 16777214 if "multisite-site-id" in data else 16777215
            if type(vni) is not int or not minimum <= vni <= maximum or vni in seen_vni:
                _fail("Duplicate or invalid VNI")
            seen_vni.add(vni)
            if member["replication"] != ("ingress-bgp" if profile == "nxos" else "ingress"):
                _fail("Unsupported or cross-profile VNI replication")
    if profile == "nxos" and nves and "nv-overlay" not in data.get("feature", []):
        _fail("NX-OS NVE requires feature nv overlay")
    multisite_nves = [row for row in nves if "multisite-border-gateway-interface" in row]
    if "multisite-site-id" in data and (
        len(nves) != 1 or len(multisite_nves) != 1 or not nves[0]["member-vni"]
    ):
        _fail("NX-OS Multi-Site BGW requires exactly one complete NVE interface")
    mappings = data.get("cisco-vlan-vni", [])
    if not isinstance(mappings, list) or ("cisco-vlan-vni" in data and not mappings):
        _fail("Invalid VLAN to VNI mappings")
    seen_vlan, seen_map_vni = set(), set()
    for row in mappings:
        if not isinstance(row, dict) or set(row) != {"vlan", "vni"}:
            _fail("Invalid VLAN to VNI mapping")
        if (
            type(row["vlan"]) is not int
            or not 1 <= row["vlan"] <= 4094
            or type(row["vni"]) is not int
            or not 1 <= row["vni"] <= 16777215
        ):
            _fail("VLAN or VNI out of range")
        if row["vlan"] in seen_vlan or row["vni"] in seen_map_vni:
            _fail("Duplicate VLAN or VNI mapping")
        seen_vlan.add(row["vlan"])
        seen_map_vni.add(row["vni"])
    if profile == "nxos" and mappings and "vn-segment-vlan-based" not in data.get("feature", []):
        _fail("NX-OS VLAN to VNI mappings require feature vn-segment-vlan-based")
    anycast = data.get("cisco-anycast-interface", [])
    if not isinstance(anycast, list) or ("cisco-anycast-interface" in data and not anycast):
        _fail("Invalid anycast gateway interface list")
    if (
        any(not isinstance(name, str) for name in anycast)
        or len(anycast) != len(set(anycast))
        or any(not _name(name).lower().startswith("vlan") for name in anycast)
    ):
        _fail("Anycast gateway mode is supported only on NX-OS SVIs")
    esi_interfaces = data.get("cisco-esi-interface", [])
    if not isinstance(esi_interfaces, list) or (
        "cisco-esi-interface" in data and not esi_interfaces
    ):
        _fail("Invalid NX-OS ESI port-channel list")
    seen_esi_ports = set()
    for row in esi_interfaces:
        if not isinstance(row, dict) or set(row) != {"name", "discriminator"}:
            _fail("Invalid NX-OS ESI port-channel")
        name = _canonical(_name(row["name"]))
        if not name.startswith("Port-channel") or name in seen_esi_ports:
            _fail("NX-OS ESI requires unique port-channel interfaces")
        if type(row["discriminator"]) is not int or not 0 <= row["discriminator"] <= 16777215:
            _fail("NX-OS ESI discriminator out of range")
        seen_esi_ports.add(name)
    if esi_interfaces and (data.get("evpn-multihoming") != [None] or "esi-system-mac" not in data):
        _fail("NX-OS ESI bindings require global EVPN multihoming and system MAC")
    no_ip_interfaces = data.get("cisco-no-ip-interface", [])
    if not isinstance(no_ip_interfaces, list) or (
        "cisco-no-ip-interface" in data and not no_ip_interfaces
    ):
        _fail("Invalid Cisco no-IP interface list")
    seen_no_ip = set()
    for row in no_ip_interfaces:
        if not isinstance(row, dict) or set(row) != {"name", "no-ip-address"}:
            _fail("Invalid Cisco no-IP interface")
        name = _canonical(_name(row["name"]))
        if (
            name in seen_no_ip
            or not name.startswith("Port-channel")
            or row["no-ip-address"] != [None]
        ):
            _fail("Invalid or duplicate Cisco port-channel no-IP marker")
        seen_no_ip.add(name)
    segments = data.get("iosxe-ethernet-segment", [])
    if not isinstance(segments, list) or ("iosxe-ethernet-segment" in data and not segments):
        _fail("Invalid Ethernet segment list")
    ids, bound = set(), set()
    for row in segments:
        if (
            not isinstance(row, dict)
            or set(row) - {"id", "system-mac", "interface", "redundancy", "no-ip-address"}
            or not {"id", "system-mac", "interface", "redundancy"} <= set(row)
        ):
            _fail("Incomplete IOS XE Ethernet segment")
        if "no-ip-address" in row and row["no-ip-address"] != [None]:
            _fail("Invalid empty marker for Ethernet segment no-ip-address")
        if type(row["id"]) is not int or not 1 <= row["id"] <= 65535 or row["id"] in ids:
            _fail("Duplicate or invalid Ethernet segment ID")
        ids.add(row["id"])
        if not isinstance(row["system-mac"], str) or not _MAC.fullmatch(row["system-mac"]):
            _fail("Invalid Ethernet segment system MAC")
        if row["redundancy"] not in {"all-active", "single-active"}:
            _fail("Invalid IOS XE Ethernet segment redundancy mode")
        name = _name(row["interface"])
        if not name.startswith("Port-channel") or name in bound:
            _fail("IOS XE ESI requires a unique port-channel interface")
        bound.add(name)


class Projection:
    def __init__(self, profile):
        if profile not in PROFILES:
            _fail("Unsupported Cisco fabric profile")
        self.profile = profile
        self.row = {"profile": profile}
        self.no_ip_interfaces = []
        self.pending_segments = set()

    def consume(self, stmt):
        cmd, parents = stmt.command, stmt.parents
        if (
            self.profile == "nxos"
            and not parents
            and cmd in {"feature nv overlay", "feature vn-segment-vlan-based"}
        ):
            features = self.row.setdefault("feature", [])
            feature = cmd[8:].replace(" ", "-")
            if feature in features:
                _fail("Duplicate NX-OS feature activation")
            features.append(feature)
            return True
        if (
            self.profile == "nxos"
            and not parents
            and (site_id := re.fullmatch(r"evpn multisite border-gateway ([0-9]+)", cmd))
        ):
            if "multisite-site-id" in self.row:
                _fail("Duplicate NX-OS Multi-Site site ID")
            self.row["multisite-site-id"] = str(_uint(site_id[1], 1, 281474976710655))
            return True
        if (
            self.profile == "nxos"
            and not parents
            and (m := re.fullmatch(r"fabric forwarding anycast-gateway-mac (\S+)", cmd))
        ):
            if "anycast-gateway-mac" in self.row:
                _fail("Duplicate anycast gateway MAC")
            self.row["anycast-gateway-mac"] = m[1]
            return True
        if (
            self.profile == "nxos"
            and len(parents) == 1
            and (m := re.fullmatch(r"vlan ([1-9][0-9]{0,3})", parents[0]))
            and (vni := re.fullmatch(r"vn-segment ([1-9][0-9]{0,7})", cmd))
        ):
            self.row.setdefault("cisco-vlan-vni", []).append(
                {"vlan": _uint(m[1], 1, 4094), "vni": _uint(vni[1], 1, 16777215)}
            )
            return True
        if (
            self.profile == "nxos"
            and len(parents) == 1
            and (m := re.fullmatch(r"(?i:interface vlan ?)([1-9][0-9]{0,3})", parents[0]))
            and cmd == "fabric forwarding mode anycast-gateway"
        ):
            self.row.setdefault("cisco-anycast-interface", []).append(
                "Vlan" + str(_uint(m[1], 1, 4094))
            )
            return True
        if (
            self.profile == "iosxe"
            and len(parents) == 1
            and re.fullmatch(r"(?i:interface nve) ?[1-9][0-9]{0,3}", parents[0])
            and cmd == "no ip address"
        ):
            nve_name = _canonical(parents[0].removeprefix("interface "))
            row = _find(self.row.setdefault("nve-interface", []), "name", nve_name)
            if "no-ip-address" in row:
                _fail("Duplicate NVE no-ip-address")
            row["no-ip-address"] = [None]
            row.setdefault("member-vni", [])
            return True
        if (
            len(parents) == 1
            and (m := re.fullmatch(r"(?i:interface port-channel) ?([1-9][0-9]{0,4})", parents[0]))
            and cmd == "no ip address"
        ):
            name = ("port-channel" if self.profile == "nxos" else "Port-channel") + m[1]
            if name in self.no_ip_interfaces:
                _fail("Duplicate port-channel no-ip-address")
            self.no_ip_interfaces.append(name)
            return True
        if m := re.fullmatch(
            r"interface ((?i:nve) ?[1-9][0-9]{0,3})", parents[0] if parents else ""
        ):
            name = _canonical(m[1])
            nves = self.row.setdefault("nve-interface", [])
            row = next((item for item in nves if item["name"] == name), None)
            if row is None:
                row = {"name": name, "member-vni": []}
                nves.append(row)
            if len(parents) == 1 and (
                source := re.fullmatch(r"source-interface ((?i:loopback) ?[0-9]{1,9})", cmd)
            ):
                source_name = source[1].replace(" ", "")
                if "source-interface" in row:
                    _fail("Duplicate NVE source interface")
                row["source-interface"] = _canonical(source_name)
                return True
            if len(parents) == 1 and cmd == "host-reachability protocol bgp":
                if row.get("host-reachability"):
                    _fail("Duplicate NVE host reachability")
                row["host-reachability"] = "bgp"
                return True
            if len(parents) == 1 and (
                bgw := re.fullmatch(
                    r"multisite border-gateway interface ((?i:loopback) ?[0-9]{1,9})", cmd
                )
            ):
                if "multisite-border-gateway-interface" in row:
                    _fail("Duplicate NX-OS Multi-Site border-gateway interface")
                row["multisite-border-gateway-interface"] = _canonical(bgw[1].replace(" ", ""))
                return True
            if self.profile == "nxos":
                if len(parents) == 1 and (
                    member := re.fullmatch(r"member vni ([1-9][0-9]{0,7})", cmd)
                ):
                    row["member-vni"].append({"vni": _uint(member[1], 1, 16777215)})
                    return True
                if len(parents) == 2 and (
                    member := re.fullmatch(r"member vni ([1-9][0-9]{0,7})", parents[1])
                ):
                    if not row["member-vni"] or row["member-vni"][-1]["vni"] != int(member[1]):
                        _fail("Unexpected VNI context")
                    item = row["member-vni"][-1]
                    if cmd == "ingress-replication protocol bgp" and "replication" not in item:
                        item["replication"] = "ingress-bgp"
                    elif (
                        cmd == "multisite ingress-replication"
                        and "multisite-ingress-replication" not in item
                    ):
                        item["multisite-ingress-replication"] = True
                    else:
                        _fail("Unsupported or repeated VNI command")
                    return True
            if len(parents) == 1 and (
                member := re.fullmatch(
                    r"member vni ([1-9][0-9]{0,7}) ingress-replication(?: protocol bgp)?", cmd
                )
            ):
                replication = (
                    "ingress-bgp"
                    if self.profile == "nxos" and cmd.endswith("protocol bgp")
                    else "ingress"
                    if self.profile == "iosxe" and not cmd.endswith("protocol bgp")
                    else None
                )
                if replication is None:
                    _fail("Invalid profile-specific ingress replication syntax")
                row["member-vni"].append(
                    {"vni": _uint(member[1], 1, 16777215), "replication": replication}
                )
                return True
            if len(parents) == 1 and (
                cmd.startswith(
                    (
                        "source-interface ",
                        "host-reachability ",
                        "member vni ",
                        "multisite border-gateway ",
                    )
                )
            ):
                _fail("Unsupported NVE interface command")
            return False
        if (
            self.profile == "iosxe"
            and len(parents) == 1
            and (m := re.fullmatch(r"(?i:interface port-channel) ?([1-9][0-9]{0,4})", parents[0]))
            and (bind := re.fullmatch(r"evpn ethernet-segment ([1-9][0-9]{0,4})", cmd))
        ):
            row = _find(
                self.row.setdefault("iosxe-ethernet-segment", []), "id", _uint(bind[1], 1, 65535)
            )
            if "interface" in row:
                _fail("Duplicate ESI interface binding")
            row["interface"] = "Port-channel" + m[1]
            return True
        if (
            self.profile == "iosxe"
            and len(parents) == 2
            and (m := re.fullmatch(r"(?i:interface port-channel) ?([1-9][0-9]{0,4})", parents[0]))
            and (bind := re.fullmatch(r"evpn ethernet-segment ([1-9][0-9]{0,4})", parents[1]))
        ):
            row = _find(
                self.row.setdefault("iosxe-ethernet-segment", []), "id", _uint(bind[1], 1, 65535)
            )
            if row.get("interface") not in (None, "Port-channel" + m[1]):
                _fail("Ethernet segment is attached to multiple port-channels")
            row["interface"] = "Port-channel" + m[1]
            if identifier := re.fullmatch(r"identifier type 3 system-mac (\S+)", cmd):
                if "system-mac" in row:
                    _fail("Duplicate ESI identifier")
                row["system-mac"] = identifier[1]
                return True
            if cmd in {"redundancy all-active", "redundancy single-active"}:
                if "redundancy" in row:
                    _fail("Duplicate ESI redundancy mode")
                row["redundancy"] = cmd.split()[1]
                return True
            if cmd.startswith(("identifier ", "redundancy ")):
                _fail("Unsupported IOS XE ESI command")
        if self.profile == "nxos" and not parents and cmd == "evpn multihoming":
            if "evpn-multihoming" in self.row:
                _fail("Duplicate NX-OS EVPN multihoming activation")
            self.row["evpn-multihoming"] = [None]
            return True
        if (
            self.profile == "nxos"
            and parents == ("evpn multihoming",)
            and (system_mac := re.fullmatch(r"system-mac (\S+)", cmd))
        ):
            if "esi-system-mac" in self.row:
                _fail("Duplicate NX-OS EVPN system MAC")
            self.row["esi-system-mac"] = system_mac[1]
            return True
        if (
            self.profile == "nxos"
            and len(parents) == 1
            and (m := re.fullmatch(r"(?i:interface port-channel) ?([1-9][0-9]{0,4})", parents[0]))
            and cmd == "ethernet-segment"
        ):
            if m[1] in self.pending_segments:
                _fail("Repeated Ethernet segment header")
            self.pending_segments.add(m[1])
            return True
        if (
            self.profile == "nxos"
            and len(parents) == 2
            and parents[1] == "ethernet-segment"
            and (m := re.fullmatch(r"(?i:interface port-channel) ?([1-9][0-9]{0,4})", parents[0]))
            and (esi := re.fullmatch(r"esi system-mac ([0-9]+)", cmd))
        ):
            if m[1] not in self.pending_segments:
                _fail("Missing Ethernet segment header")
            self.pending_segments.remove(m[1])
            self.row.setdefault("cisco-esi-interface", []).append(
                {"name": "port-channel" + m[1], "discriminator": _uint(esi[1], 0, 16777215)}
            )
            return True
        return False

    def data(self):
        if self.pending_segments:
            _fail("Missing NX-OS ESI discriminator")
        if len(self.row) == 1 and not self.no_ip_interfaces:
            return None
        for nve in self.row.get("nve-interface", []):
            if "source-interface" not in nve or "host-reachability" not in nve:
                _fail("NVE requires source-interface and BGP host reachability")
        if self.no_ip_interfaces:
            self.row["cisco-no-ip-interface"] = [
                {"name": name, "no-ip-address": [None]} for name in self.no_ip_interfaces
            ]
        validate(self.row)
        return self.row


def render_definitions(profile, data):
    validate(data)
    if profile != data["profile"]:
        _fail("Cisco fabric configuration cannot change profiles")
    lines = []
    if profile == "nxos":
        feature_commands = {
            "nv-overlay": "nv overlay",
            "vn-segment-vlan-based": "vn-segment-vlan-based",
        }
        lines.extend("feature " + feature_commands[value] for value in data.get("feature", []))
        if "anycast-gateway-mac" in data:
            lines.append("fabric forwarding anycast-gateway-mac " + data["anycast-gateway-mac"])
        if data.get("evpn-multihoming") == [None]:
            lines.extend(["evpn multihoming", " system-mac " + data["esi-system-mac"]])
        if "multisite-site-id" in data:
            lines.append(f"evpn multisite border-gateway {data['multisite-site-id']}")
    return "".join(line + "\n" for line in lines)


def render(profile, data):
    return render_definitions(profile, data)


def interface_names(data):
    names = set()
    for row in data.get("nve-interface", []):
        names.add(row["name"])
    for row in data.get("iosxe-ethernet-segment", []):
        names.add(row["interface"])
    names.update(data.get("cisco-anycast-interface", []))
    names.update(row["name"] for row in data.get("cisco-esi-interface", []))
    names.update(row["name"] for row in data.get("cisco-no-ip-interface", []))
    return names


def interface_lines(profile, name, data):
    validate(data)
    if profile != data["profile"]:
        _fail("Cisco fabric configuration cannot change profiles")
    lines = []
    for row in data.get("nve-interface", []):
        if row["name"] == name:
            if row.get("no-ip-address") == [None]:
                lines.append("no ip address")
            lines.append("source-interface " + row["source-interface"])
            lines.append("host-reachability protocol bgp")
            if "multisite-border-gateway-interface" in row:
                lines.append(
                    "multisite border-gateway interface "
                    + row["multisite-border-gateway-interface"]
                )
            for member in row["member-vni"]:
                if profile == "nxos":
                    lines.extend(
                        [f"member vni {member['vni']}", " ingress-replication protocol bgp"]
                    )
                    if member.get("multisite-ingress-replication"):
                        lines.append(" multisite ingress-replication")
                else:
                    lines.append(f"member vni {member['vni']} ingress-replication")
    for row in data.get("cisco-no-ip-interface", []):
        if row["name"] == name:
            lines.append("no ip address")
    for row in data.get("iosxe-ethernet-segment", []):
        if row["interface"] == name:
            if row.get("no-ip-address") == [None]:
                lines.append("no ip address")
            lines.extend(
                [
                    f"evpn ethernet-segment {row['id']}",
                    f" identifier type 3 system-mac {row['system-mac']}",
                    f" redundancy {row['redundancy']}",
                ]
            )
    for row in data.get("cisco-esi-interface", []):
        if row["name"] == name:
            if row.get("no-ip-address") == [None]:
                lines.append("no ip address")
            lines.extend(["ethernet-segment", f" esi system-mac {row['discriminator']}"])
    if name in data.get("cisco-anycast-interface", []):
        lines.append("fabric forwarding mode anycast-gateway")
    return lines


def vlan_lines(profile, vlan, data):
    validate(data)
    if profile != data["profile"]:
        _fail("Cisco fabric configuration cannot change profiles")
    if profile != "nxos":
        return []
    return [
        f"vn-segment {row['vni']}" for row in data.get("cisco-vlan-vni", []) if row["vlan"] == vlan
    ]
