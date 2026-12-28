"""Typed VyOS BGP VRF to VPN SAFI import and export configuration."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError

PROFILES = {"vyos"}
FAMILIES = {"ipv4-unicast", "ipv6-unicast"}
NAME = re.compile(r"[A-Za-z0-9_.-]{1,64}")


def _fail():
    raise ConfigError("Invalid or unsupported VyOS VPN policy")


def _name(value):
    if not isinstance(value, str) or not NAME.fullmatch(value):
        _fail()
    return value


def _rd_or_rt(value):
    if not isinstance(value, str) or value.count(":") != 1:
        _fail()
    administrator, local = value.split(":")
    if not re.fullmatch(r"0|[1-9][0-9]{0,9}", local):
        _fail()
    local_number = int(local)
    if re.fullmatch(r"[1-9][0-9]{0,9}", administrator):
        asn = int(administrator)
        if asn > 4294967295 or local_number > (4294967295 if asn <= 65535 else 65535):
            _fail()
    else:
        try:
            if ipaddress.ip_address(administrator).version != 4:
                _fail()
        except ValueError:
            _fail()
        if local_number > 65535:
            _fail()
    return value


def _row(rows, vrf, family):
    for row in rows:
        if (row["vrf"], row["family"]) == (vrf, family):
            return row
    row = {"vrf": vrf, "family": family}
    rows.append(row)
    return row


def _set(row, key, value):
    if key in row and row[key] != value:
        _fail()
    row[key] = value


def _targets(value):
    values = value.split()
    if not values or len(values) != len(set(values)):
        _fail()
    return [_rd_or_rt(item) for item in values]


class Projection:
    """Collect BGP VPN route distinguisher and route-target policy for VyOS."""

    def __init__(self, profile):
        if profile not in PROFILES:
            _fail()
        self.profile = profile
        self.settings = {"profile": profile, "vpn-family": []}

    def consume(self, stmt):
        fields = stmt.fields
        if (
            not isinstance(fields, tuple)
            or len(fields) < 9
            or fields[:3]
            != (
                "set",
                "vrf",
                "name",
            )
            or fields[4:7] != ("protocols", "bgp", "address-family")
        ):
            return False
        vrf, family = fields[3], fields[7]
        if family not in FAMILIES:
            return False
        tail = fields[8:]
        if tail in (("export", "vpn"), ("import", "vpn")):
            _set(_row(self.settings["vpn-family"], _name(vrf), family), tail[0] + "-vpn", True)
            return True
        if tail[:3] == ("rd", "vpn", "export") and len(tail) == 4:
            row = _row(self.settings["vpn-family"], _name(vrf), family)
            _set(row, "rd", _rd_or_rt(tail[3]))
            return True
        if tail[:3] == ("route-target", "vpn", "import") and len(tail) == 4:
            row = _row(self.settings["vpn-family"], _name(vrf), family)
            row.setdefault("route-target-import", [])
            for target in _targets(tail[3]):
                if target in row["route-target-import"]:
                    _fail()
                row["route-target-import"].append(target)
            return True
        if tail[:3] == ("route-target", "vpn", "export") and len(tail) == 4:
            row = _row(self.settings["vpn-family"], _name(vrf), family)
            row.setdefault("route-target-export", [])
            for target in _targets(tail[3]):
                if target in row["route-target-export"]:
                    _fail()
                row["route-target-export"].append(target)
            return True
        if tail[:3] == ("route-target", "vpn", "both") and len(tail) == 4:
            row = _row(self.settings["vpn-family"], _name(vrf), family)
            targets = _targets(tail[3])
            for key in ("route-target-import", "route-target-export"):
                row.setdefault(key, [])
                if set(row[key]) & set(targets):
                    _fail()
                row[key].extend(targets)
            return True
        if tail[:3] == ("label", "vpn", "export") and len(tail) == 4:
            row = _row(self.settings["vpn-family"], _name(vrf), family)
            label = tail[3]
            if label != "auto" and (
                not re.fullmatch(r"0|[1-9][0-9]{0,6}", label) or int(label) > 1048575
            ):
                _fail()
            _set(row, "export-label", label if label == "auto" else int(label))
            return True
        return False

    def data(self):
        if not self.settings["vpn-family"]:
            return None
        return validate(self.settings)


def validate(data):
    if (
        not isinstance(data, dict)
        or set(data) != {"profile", "vpn-family"}
        or data["profile"] not in PROFILES
        or not isinstance(data["vpn-family"], list)
        or not data["vpn-family"]
    ):
        _fail()
    seen = set()
    checked = []
    for row in data["vpn-family"]:
        allowed = {
            "vrf",
            "family",
            "rd",
            "import-vpn",
            "export-vpn",
            "route-target-import",
            "route-target-export",
            "export-label",
        }
        if not isinstance(row, dict) or set(row) - allowed or not {"vrf", "family"} <= set(row):
            _fail()
        vrf = _name(row["vrf"])
        family = row["family"]
        if family not in FAMILIES or (vrf, family) in seen:
            _fail()
        seen.add((vrf, family))
        if not set(row) & (allowed - {"vrf", "family"}):
            _fail()
        for key in ("import-vpn", "export-vpn"):
            if key in row and row[key] is not True:
                _fail()
        for key in ("route-target-import", "route-target-export"):
            if key in row:
                values = row[key]
                if not isinstance(values, list) or not values or len(values) != len(set(values)):
                    _fail()
                for value in values:
                    _rd_or_rt(value)
        if "rd" in row:
            _rd_or_rt(row["rd"])
        if "export-label" in row and row["export-label"] != "auto":
            if type(row["export-label"]) is not int or not 0 <= row["export-label"] <= 1048575:
                _fail()
        if row.get("export-vpn") and not {"rd", "route-target-export"} <= set(row):
            _fail()
        checked.append(row)
    return data


def render(profile, data):
    validate(data)
    if profile != "vyos" or data["profile"] != profile:
        _fail()
    lines = []
    for row in data["vpn-family"]:
        base = f"set vrf name '{row['vrf']}' protocols bgp address-family {row['family']}"
        for key in ("export-vpn", "import-vpn"):
            if row.get(key):
                lines.append(base + f" {key.removesuffix('-vpn')} vpn")
        if "rd" in row:
            lines.append(base + f" rd vpn export '{row['rd']}'")
        for key, direction in (
            ("route-target-import", "import"),
            ("route-target-export", "export"),
        ):
            if key in row:
                targets = " ".join(row[key])
                lines.append(base + f" route-target vpn {direction} '{targets}'")
        if "export-label" in row:
            lines.append(base + f" label vpn export '{row['export-label']}'")
    return "".join(line + "\n" for line in lines)
