"""Bounded VyOS Ethernet 802.1X supplicant certificate references."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"vyos"}
_IFACE = re.compile(r"eth(?:0|[1-9][0-9]{0,4})")
_PKI_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")


def _fail():
    raise ConfigError("Invalid or unsupported VyOS Ethernet EAPOL setting")


def _put(row, key, value):
    if key in row:
        _fail()
    row[key] = value


def _valid(data):
    if (
        not isinstance(data, dict)
        or data.get("profile") != "vyos"
        or set(data) != {"profile", "ethernet-eapol"}
    ):
        _fail()
    rows = data["ethernet-eapol"]
    if not isinstance(rows, list) or not rows:
        _fail()
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) - {"interface", "ca-certificate", "certificate"}:
            _fail()
        interface = row.get("interface")
        if not isinstance(interface, str) or not _IFACE.fullmatch(interface) or interface in seen:
            _fail()
        seen.add(interface)
        if not ("ca-certificate" in row or "certificate" in row):
            _fail()
        if "ca-certificate" in row:
            refs = row["ca-certificate"]
            if (
                not isinstance(refs, list)
                or not refs
                or any(not isinstance(ref, str) or not _PKI_NAME.fullmatch(ref) for ref in refs)
                or len(refs) != len(set(refs))
            ):
                _fail()
        if "certificate" in row and (
            not isinstance(row["certificate"], str) or not _PKI_NAME.fullmatch(row["certificate"])
        ):
            _fail()


class Projection:
    """Collect Ethernet EAPOL fields that contain only public PKI names."""

    def __init__(self, profile):
        if profile not in PROFILES:
            _fail()
        self.settings = {"profile": profile, "ethernet-eapol": []}
        self.interfaces = {}

    def consume(self, stmt):
        fields = stmt.fields
        if not isinstance(fields, tuple) or fields[:3] != ("set", "interfaces", "ethernet"):
            return False
        # Once an interface EAPOL subtree is reached, unknown leaves (including
        # password/passphrase inputs) are owned by this projection and rejected.
        if len(fields) < 5 or fields[4] != "eapol":
            return False
        if fields[0] != "set" or not _IFACE.fullmatch(fields[3]):
            _fail()
        if fields[5:6] == ("passphrase",):
            _fail()
        if len(fields) != 7 or fields[5] not in {"ca-certificate", "certificate"}:
            _fail()
        value = fields[6]
        row = self.interfaces.setdefault(fields[3], {"interface": fields[3]})
        if fields[5] == "ca-certificate":
            refs = row.setdefault("ca-certificate", [])
            if value in refs:
                _fail()
            refs.append(value)
        else:
            _put(row, fields[5], value)
        return True

    def data(self):
        if not self.interfaces:
            return None
        self.settings["ethernet-eapol"] = [
            self.interfaces[name] for name in sorted(self.interfaces)
        ]
        _valid(self.settings)
        return self.settings


def validate(data):
    _valid(data)


def render(profile, data):
    if profile != "vyos":
        _fail()
    _valid(data)
    commands = []
    for row in sorted(data["ethernet-eapol"], key=lambda item: item["interface"]):
        base = f"set interfaces ethernet {row['interface']} eapol"
        for reference in row.get("ca-certificate", []):
            commands.append(f"{base} ca-certificate {reference}")
        if "certificate" in row:
            commands.append(f"{base} certificate {row['certificate']}")
    return "\n".join(commands) + "\n"
