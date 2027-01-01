"""IOS XE SD-Routing enrollment context and device-side TLS proxy settings."""

import re
from ipaddress import IPv4Address

from .model import ConfigError

ROOT = "xe-sd-routing"
PROFILES = {"iosxe"}
HEADERS = {"sd-routing": "enrollment", "sslproxy": "ssl-proxy"}
TOKEN = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}"
DNS_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
IDENTITY = {
    "system-ip": r"[0-9.]{7,15}",
    "site-id": r"[1-9][0-9]{0,9}",
    "organization-name": r"[A-Za-z0-9][A-Za-z0-9_. -]{0,62}[A-Za-z0-9_.-]|[A-Za-z0-9]",
    "vbond-name": rf"{DNS_LABEL}(?:\.{DNS_LABEL})*",
    "vbond-ip": r"[0-9.]{7,15}",
    "vbond-port": r"[1-9][0-9]{0,4}",
    "wan-interface": r"(?:GigabitEthernet|TenGigabitEthernet)(?:0|[1-9][0-9]{0,3})(?:/(?:0|[1-9][0-9]{0,3})){0,3}",
    "config-template-name": TOKEN,
}
ATTRIBUTES = {
    "ca-cert-bundle": r"/bootflash/vmanage-admin/[A-Za-z0-9][A-Za-z0-9_-]{0,95}\.pem",
    "rsa-key-modulus": r"1024|2048|4096",
    "certificate-lifetime": r"[1-9][0-9]{0,9}",
    "eckey-type": r"P256|P384|P521",
    "ca-tp-label": TOKEN,
}
SETTINGS = {
    "expired-certificate": r"decrypt|drop",
    "untrusted-certificate": r"decrypt|drop",
    "certificate-revocation-check": r"none|ocsp",
    "unknown-status": r"decrypt|drop",
    "unsupported-protocol-versions": r"drop",
    "unsupported-cipher-suites": r"drop",
    "failure-mode": r"close|open",
    "minimum-tls-version": r"tlsv1(?:\.[12])?",
}
NUMBERS = {
    "rsa-key-modulus": 4096,
    "certificate-lifetime": 4294967295,
    "site-id": 4294967295,
    "vbond-port": 65535,
}


def _require(condition):
    if not condition:
        raise ConfigError("Invalid IOS XE SD-Routing settings")


def _check(key, value, fields):
    _require(key in fields and isinstance(value, str) and re.fullmatch(fields[key], value))
    if key in NUMBERS:
        _require(int(value) <= NUMBERS[key])
    elif key in {"system-ip", "vbond-ip"}:
        try:
            address = IPv4Address(value)
        except ValueError:
            raise ConfigError("Invalid SD-Routing IPv4 address") from None
        _require(not (address.is_multicast or address.is_unspecified or address.is_reserved))
    elif key == "vbond-name":
        _require(len(value) <= 253 and re.search("[A-Za-z]", value))


def validate(data):
    _require(isinstance(data, dict) and data.get("profile") == "iosxe")
    _require(len(data) > 1 and not data.keys() - {"profile", *HEADERS.values()})
    for section, fields in (("enrollment", IDENTITY), ("ssl-proxy", {**ATTRIBUTES, **SETTINGS})):
        if section not in data:
            continue
        block = data[section]
        _require(isinstance(block, dict) and block)
        _require(not {"vbond-name", "vbond-ip"} <= block.keys())
        for key, value in block.items():
            if key == "enabled":
                _require(value is True)
            elif key == "ipv6-strict-control" and section == "enrollment":
                _require(value is False)
            else:
                if key in NUMBERS:
                    _require(type(value) is int)
                    value = str(value)
                _check(key, value, fields)
    return data


def _field(header, line):
    if line == "enable":
        return "enabled", True
    if header == "sd-routing":
        if line == "no ipv6-strict-control":
            return "ipv6-strict-control", False
        if match := re.fullmatch(r'organization-name[ \t]+"([^"]+)"', line):
            return "organization-name", match[1]
        words = line.split()
        if len(words) == 3 and words[0] == "vbond":
            key, value = "vbond-" + words[1], words[2]
        else:
            _require(
                len(words) == 2
                and words[0] not in {"organization-name", "vbond-ip", "vbond-name", "vbond-port"}
            )
            key, value = words
        fields = IDENTITY
    else:
        words = line.split()
        if len(words) == 3 and words[0] == "settings":
            _, key, value = words
            _require(key != "minimum-tls-version")
            if key == "minimum-tls-ver":
                key, value = "minimum-tls-version", value.lower()
            fields = SETTINGS
        else:
            _require(len(words) == 2)
            key, value = words
            fields = ATTRIBUTES
    _check(key, value, fields)
    return key, int(value) if key in NUMBERS else value


class Projection:
    def __init__(self, profile):
        _require(profile in PROFILES)
        self.value = {"profile": profile}

    def consume(self, stmt):
        parents, line = stmt.parents, stmt.command
        if line in HEADERS:
            section = HEADERS[line]
            _require(not parents and section not in self.value)
            self.value[section] = {}
        elif parents and parents[0] in HEADERS:
            _require(len(parents) == 1)
            block = self.value[HEADERS[parents[0]]]
            key, value = _field(parents[0], line)
            _require(key not in block)
            block[key] = value
        else:
            return False
        return True

    def data(self):
        return validate(self.value) if len(self.value) > 1 else None


def render(profile, data):
    _require(profile in PROFILES)
    validate(data)
    lines = []
    if enrollment := data.get("enrollment"):
        lines.append("sd-routing")
        if enrollment.get("enabled"):
            lines.append(" enable")
        if "ipv6-strict-control" in enrollment:
            lines.append(" no ipv6-strict-control")
        for key in IDENTITY:
            if key not in enrollment:
                continue
            value = enrollment[key]
            if key == "organization-name":
                value = f'"{value}"'
            lines.append(f" {key.replace('vbond-', 'vbond ')} {value}")
            if key == "wan-interface":
                lines.append(" !")
        lines.append("!")
    if proxy := data.get("ssl-proxy"):
        lines.append("sslproxy")
        if proxy.get("enabled"):
            lines.append(" enable")
        for key in ATTRIBUTES:
            if key in proxy:
                lines.append(f" {key} {proxy[key]}")
        for key in SETTINGS:
            if key in proxy:
                value = proxy[key]
                if key == "minimum-tls-version":
                    key, value = "minimum-tls-ver", value.replace("tls", "TLS")
                lines.append(f" settings {key} {value}")
        lines.append("!")
    return "\n".join(lines) + "\n"


def review(device):
    if ROOT not in device:
        return set()
    settings = device[ROOT]
    issues = {"sd-routing-manager-enrollment-and-release-review-required"}
    enrollment = settings.get("enrollment", {})
    if enrollment and not {"site-id", "system-ip"} <= enrollment.keys():
        issues.add("sd-routing-enrollment-identity-incomplete")
    if wan := enrollment.get("wan-interface"):
        ports = device.get("interfaces", {}).get("interface", [])
        port = next((p["config"] for p in ports if p["name"] == wan), None)
        if port is not None and port.get("enabled") is False:
            issues.add("sd-routing-wan-interface-shutdown")
    if proxy := settings.get("ssl-proxy"):
        issues.add("sd-routing-tls-policy-consent-and-certificate-review-required")
        if not enrollment.get("enabled"):
            issues.add("sd-routing-activation-not-shown")
        if not proxy.get("enabled"):
            issues.add("sd-routing-tls-activation-not-shown")
        if "ca-tp-label" not in proxy:
            issues.add("sd-routing-tls-signing-trustpoint-not-shown")
        if "unknown-status" in proxy and proxy.get("certificate-revocation-check") != "ocsp":
            issues.add("sd-routing-tls-unknown-status-without-ocsp")
        if proxy.get("failure-mode") == "open":
            issues.add("sd-routing-tls-failure-may-bypass-inspection")
        if proxy.get("failure-mode") == "close":
            issues.add("sd-routing-tls-failure-may-drop-traffic")
        if proxy.get("certificate-revocation-check") == "none" or "decrypt" in proxy.values():
            issues.add("sd-routing-tls-certificate-exception-review-required")
        if (
            proxy.get("minimum-tls-version") in {"tlsv1", "tlsv1.1"}
            or proxy.get("rsa-key-modulus") == 1024
        ):
            issues.add("sd-routing-tls-legacy-parameters-review-required")
    return issues
