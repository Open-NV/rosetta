"""Typed declarative TLS and trust settings for a reviewed CLI subset.

The projection carries trustpoint metadata, NX-API TLS policy, EOS HTTPS
client-certificate request behavior, and VyOS TLS remote-syslog peer naming.
Certificate/key contents, enrollment actions, API reachability, and live trust
validation are outside this module.
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from .model import ConfigError
from .native import Statement

PROFILES = {"ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "eos", "vyos"}
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,62}")
_DOMAIN = re.compile(
    r"(?=.{1,253}\Z)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)*[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\Z"
)
_SUBJECT = re.compile(
    r"[A-Za-z][A-Za-z0-9-]{0,15}=[A-Za-z0-9][A-Za-z0-9 ._@+/-]{0,127}(?:,[A-Za-z][A-Za-z0-9-]{0,15}=[A-Za-z0-9][A-Za-z0-9 ._@+/-]{0,127})*\Z"
)
_PROTOCOLS = ("TLSv1.2", "TLSv1.3")


def _require(ok: bool, message: str = "Invalid TLS or trust configuration") -> None:
    if not ok:
        raise ConfigError(message)


def _name(value: str) -> str:
    _require(isinstance(value, str) and _NAME.fullmatch(value) is not None)
    return value


def _host(value: str) -> str:
    _require(isinstance(value, str) and value and len(value) <= 253)
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        _require(_DOMAIN.fullmatch(value) is not None)
        return value.lower()


def _url(value: str) -> str:
    _require(isinstance(value, str) and len(value) <= 512 and value.isprintable())
    try:
        parsed = urlsplit(value)
        _require(parsed.scheme in {"http", "https"} and parsed.hostname is not None)
        _require(parsed.username is None and parsed.password is None)
        _require(parsed.query == "" and parsed.fragment == "")
        _host(parsed.hostname)
        if parsed.port is not None:
            _require(1 <= parsed.port <= 65535)
    except ValueError:
        raise ConfigError("Invalid enrollment URL") from None
    _require("\\" not in value and not any(ch.isspace() for ch in value))
    return value


def _once(row: dict, key: str, value) -> None:
    _require(key not in row, "Duplicate TLS or trust setting")
    row[key] = value


def _trustpoint_header(profile: str, line: str) -> str | None:
    prefix = "crypto ca trustpoint " if profile == "iosxr" else "crypto pki trustpoint "
    if not line.startswith(prefix):
        return None
    match = re.fullmatch(re.escape(prefix) + r"(\S+)", line)
    _require(match is not None)
    return _name(match[1])


def _validate_trustpoint(profile: str, row: dict) -> None:
    if profile == "iosxe_sdwan":
        _require(
            isinstance(row, dict)
            and {"name"}
            < row.keys()
            <= {"name", "enrollment", "ca-check-strict", "revocation-check"}
        )
        _name(row["name"])
        if "ca-check-strict" in row:
            _require(row["ca-check-strict"] is True)
        if "enrollment" in row:
            _require(row["enrollment"] in ("self", "selfsigned"))
        if "revocation-check" in row:
            _require(row["revocation-check"] in ("none", "crl"))
        return
    allowed = {"name", "enrollment", "url", "subject-name", "revocation-check"}
    _require(isinstance(row, dict) and set(row) <= allowed)
    _require(set(row) >= {"name", "enrollment"})
    _name(row["name"])
    _require(isinstance(row["enrollment"], str) and row["enrollment"] in {"terminal", "url"})
    if row["enrollment"] == "url":
        _require(set(row) >= {"name", "enrollment", "url"})
        _url(row["url"])
    else:
        _require("url" not in row)
    if "subject-name" in row:
        _require(isinstance(row["subject-name"], str) and _SUBJECT.fullmatch(row["subject-name"]))
    if "revocation-check" in row:
        value = row["revocation-check"]
        _require(isinstance(value, str) and value in {"none", "crl", "ocsp"})
    _require(profile in {"ios", "iosxe", "iosxr"})


def validate(data: dict) -> None:
    _require(isinstance(data, dict) and isinstance(data.get("profile"), str))
    profile = data["profile"]
    _require(profile in PROFILES)
    if profile in {"ios", "iosxe", "iosxr", "iosxe_sdwan"}:
        _require(set(data) <= {"profile", "trustpoint"})
        rows = data.get("trustpoint")
        _require(isinstance(rows, list) and bool(rows))
        names = set()
        for row in rows:
            _validate_trustpoint(profile, row)
            _require(row["name"] not in names)
            names.add(row["name"])
        return
    if profile == "nxos":
        _require(set(data) <= {"profile", "nxapi"})
        row = data.get("nxapi")
        _require(isinstance(row, dict) and row and set(row) <= {"certificate", "protocols"})
        if "certificate" in row:
            _require(row["certificate"] == "sudi")
        if "protocols" in row:
            versions = row["protocols"]
            _require(
                isinstance(versions, list)
                and bool(versions)
                and all(isinstance(value, str) for value in versions)
            )
            _require(all(value in _PROTOCOLS for value in versions))
            _require(len(versions) == len(set(versions)))
            _require(versions == [value for value in _PROTOCOLS if value in versions])
        if row.get("certificate") == "sudi" and "TLSv1.3" in row.get("protocols", []):
            raise ConfigError("NX-API SUDI is incompatible with TLS 1.3")
        return
    if profile == "eos":
        _require(set(data) <= {"profile", "http-commands"})
        row = data.get("http-commands")
        _require(
            isinstance(row, dict)
            and row
            and set(row)
            <= {"request-client-certificate", "enabled", "https-enabled", "https-port", "vrf"}
        )
        if "request-client-certificate" in row:
            _require(
                row["request-client-certificate"] is True and row.get("https-enabled") is not False
            )
        for key in ("enabled", "https-enabled"):
            if key in row:
                _require(type(row[key]) is bool)
        if "https-port" in row:
            _require(row.get("https-enabled") is True and type(row["https-port"]) is int)
            _require(1 <= row["https-port"] <= 65535)
        if "vrf" in row:
            _require(isinstance(row["vrf"], list) and bool(row["vrf"]))
            seen = set()
            for vrf in row["vrf"]:
                _require(
                    isinstance(vrf, dict)
                    and set(vrf) <= {"name", "enabled", "ipv4-access-list", "ipv6-access-list"}
                )
                name = _name(vrf.get("name"))
                _require(name not in seen)
                seen.add(name)
                if "enabled" in vrf:
                    _require(type(vrf["enabled"]) is bool)
                for key in ("ipv4-access-list", "ipv6-access-list"):
                    if key in vrf:
                        _name(vrf[key])
        return
    if profile == "vyos":
        _require(set(data) <= {"profile", "remote-syslog"})
        rows = data.get("remote-syslog")
        _require(isinstance(rows, list) and bool(rows))
        seen = set()
        for row in rows:
            _require(isinstance(row, dict) and set(row) == {"address", "protocol", "tls"})
            address = _host(row["address"])
            _require(address == row["address"] and address not in seen)
            seen.add(address)
            _require(row["protocol"] == "tcp")
            tls = row["tls"]
            _require(
                isinstance(tls, dict)
                and set(tls) == {"auth-mode", "ca-certificate", "permitted-peer"}
            )
            _require(tls["auth-mode"] == "name")
            _name(tls["ca-certificate"])
            _require(_host(tls["permitted-peer"]) == tls["permitted-peer"])
        return
    _require(False)


@dataclass
class Projection:
    """Collect only the exact reviewed TLS/trust command scopes."""

    profile: str
    config: dict = field(init=False)
    _headers: set[str] = field(default_factory=set)
    _vyos_protocols: dict[str, str] = field(default_factory=dict)
    _eos_http_header_seen: bool = False

    def __post_init__(self) -> None:
        _require(
            isinstance(self.profile, str) and self.profile in PROFILES, "Unsupported trust profile"
        )
        self.config = {"profile": self.profile}

    def _trustpoint(self, statement: Statement) -> bool:
        line, parents = statement.command, statement.parents
        header = _trustpoint_header(self.profile, line) if not parents else None
        if header is not None:
            _require(header not in self._headers, "Duplicate trustpoint header")
            self._headers.add(header)
            self.config.setdefault("trustpoint", []).append({"name": header})
            return True
        if parents and (header := _trustpoint_header(self.profile, parents[0])) is not None:
            _require(len(parents) == 1, "Unsupported nested trustpoint configuration")
            row = next(
                (item for item in self.config.get("trustpoint", []) if item["name"] == header), None
            )
            _require(row is not None, "Trustpoint child has no declared parent")
            if self.profile == "iosxe_sdwan" and line == "ca-check-strict":
                _once(row, "ca-check-strict", True)
                return True
            if self.profile == "iosxe_sdwan" and line in {
                "enrollment self",
                "enrollment selfsigned",
            }:
                _once(row, "enrollment", line.split()[1])
                return True
            if line == "enrollment terminal":
                _once(row, "enrollment", "terminal")
                return True
            if match := re.fullmatch(r"enrollment url (\S+)", line):
                _once(row, "enrollment", "url")
                _once(row, "url", _url(match[1]))
                return True
            if match := re.fullmatch(r"subject-name (.+)", line):
                _once(row, "subject-name", match[1])
                return True
            if match := re.fullmatch(r"revocation-check (none|crl|ocsp)", line):
                _once(row, "revocation-check", match[1])
                return True
            raise ConfigError("Unsupported trustpoint child")
        if line.startswith(("crypto pki trustpoint ", "crypto ca trustpoint ")):
            raise ConfigError("Trustpoint command is outside its supported profile")
        if not parents and line.startswith(
            (
                "crypto pki enroll ",
                "crypto pki authenticate ",
                "crypto ca enroll ",
                "crypto ca authenticate ",
            )
        ):
            raise ConfigError("Certificate enrollment actions are not modeled")
        return False

    def _nxos(self, statement: Statement) -> bool:
        if statement.parents:
            return False
        line = statement.command
        if line != "nxapi certificate sudi" and not line.startswith(
            ("nxapi ssl protocols ", "nxapi ssl-protocols ")
        ):
            if line.startswith(("nxapi certificate ", "nxapi ssl ", "nxapi ssl-protocols ")):
                raise ConfigError("Unsupported NX-API TLS command")
            return False
        row = self.config.setdefault("nxapi", {})
        if line == "nxapi certificate sudi":
            _once(row, "certificate", "sudi")
            return True
        match = re.fullmatch(r"nxapi ssl protocols ((?:TLSv1\.[23](?: TLSv1\.[23])?))", line)
        if match is None:
            # The older research spelling is accepted as input, but output uses
            # the documented NX-OS 10.4 command form with a space.
            match = re.fullmatch(r"nxapi ssl-protocols ((?:TLSv1\.[23](?: TLSv1\.[23])?))", line)
        if match is not None:
            versions = match[1].split()
            _require(len(versions) == len(set(versions)))
            _once(row, "protocols", versions)
            return True
        raise ConfigError("Unsupported NX-API TLS command")

    def _eos(self, statement: Statement) -> bool:
        line, parents = statement.command, statement.parents
        header = "management api http-commands"
        if not parents and line == header:
            _require(not self._eos_http_header_seen, "Duplicate EOS HTTP Commands API header")
            self._eos_http_header_seen = True
            return True
        if not parents or parents[0] != header:
            if line.startswith("protocol https"):
                raise ConfigError("HTTPS setting is outside HTTP Commands API scope")
            return False
        _require(self._eos_http_header_seen, "HTTP API setting has no parent")
        row = self.config.setdefault("http-commands", {})
        if parents == (header,):
            if line in {"shutdown", "no shutdown"}:
                _once(row, "enabled", line == "no shutdown")
            elif line == "protocol https certificate":
                _once(row, "request-client-certificate", True)
            elif line == "no protocol https":
                _once(row, "https-enabled", False)
            elif match := re.fullmatch(r"protocol https(?: port ([0-9]{1,5}))?", line):
                _once(row, "https-enabled", True)
                if match[1] is not None:
                    _once(row, "https-port", int(match[1]))
            elif match := re.fullmatch(r"vrf (\S+)", line):
                name = _name(match[1])
                vrfs = row.setdefault("vrf", [])
                _require(not any(vrf["name"] == name for vrf in vrfs), "Duplicate EOS HTTP API VRF")
                vrfs.append({"name": name})
            else:
                raise ConfigError("Unsupported HTTP Commands API setting")
            return True
        if len(parents) == 2 and (match := re.fullmatch(r"vrf (\S+)", parents[1])):
            name = _name(match[1])
            vrf = next((item for item in row.get("vrf", []) if item["name"] == name), None)
            _require(vrf is not None, "HTTP API VRF child has no parent")
            if line in {"shutdown", "no shutdown"}:
                _once(vrf, "enabled", line == "no shutdown")
                return True
            if match := re.fullmatch(r"(ip|ipv6) access-group (\S+)", line):
                key = "ipv4-access-list" if match[1] == "ip" else "ipv6-access-list"
                _once(vrf, key, _name(match[2]))
                return True
        raise ConfigError("Unsupported nested HTTP Commands API setting")

    def _vyos(self, statement: Statement) -> bool:
        words = statement.fields
        if not isinstance(words, tuple) or len(words) < 4 or words[1:3] != ("system", "syslog"):
            return False
        if words[0] not in {"set", "delete"} or len(words) < 5 or words[3] != "remote":
            return False
        if words[0] == "delete":
            if "tls" in words[5:] or "protocol" in words[5:]:
                raise ConfigError("TLS syslog deletion is not modeled")
            return False
        address = _host(words[4])
        path = words[5:]
        if not path:
            return False
        if path[0] == "protocol":
            _require(len(path) == 2 and path[1] == "tcp", "TLS syslog requires TCP")
            _require(address not in self._vyos_protocols, "Duplicate TLS syslog protocol")
            self._vyos_protocols[address] = "tcp"
            return True
        if path[0] != "tls":
            return False
        rows = self.config.setdefault("remote-syslog", [])
        row = next((item for item in rows if item["address"] == address), None)
        if row is None:
            row = {"address": address, "protocol": "tcp", "tls": {}}
            rows.append(row)
        tls = row["tls"]
        if len(path) == 2 and path[1] == "auth-mode":
            raise ConfigError("TLS syslog auth mode is incomplete")
        if len(path) == 3 and path[1] == "auth-mode":
            _once(tls, "auth-mode", path[2])
            return True
        if len(path) == 3 and path[1] == "ca-certificate":
            _once(tls, "ca-certificate", _name(path[2]))
            return True
        if len(path) == 3 and path[1] == "permitted-peer":
            _once(tls, "permitted-peer", _host(path[2]))
            return True
        if len(path) < 2:
            raise ConfigError("TLS syslog setting is incomplete")
        if path[1] in {"certificate", "permitted-peers"} or path[1] == "tls":
            raise ConfigError("Unsupported TLS syslog material or syntax")
        raise ConfigError("Unsupported TLS syslog setting")

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement):
            return False
        if self.profile in {"ios", "iosxe", "iosxr", "iosxe_sdwan"}:
            return self._trustpoint(statement)
        if self.profile == "nxos":
            return self._nxos(statement)
        if self.profile == "eos":
            return self._eos(statement)
        return self._vyos(statement)

    def data(self) -> dict | None:
        if self._eos_http_header_seen and "http-commands" not in self.config:
            raise ConfigError("Incomplete EOS HTTPS client certificate setting")
        if set(self._vyos_protocols) != {
            row["address"] for row in self.config.get("remote-syslog", [])
        }:
            raise ConfigError(
                "Each TLS syslog host needs an explicit TCP protocol and TLS settings"
            )
        candidate = {key: value for key, value in self.config.items() if key != "profile"}
        if not candidate:
            return None
        result = {"profile": self.profile, **candidate}
        validate(result)
        return result


def render(profile: str, data: dict) -> str:
    validate(data)
    _require(
        profile == data["profile"], "Profile-bound trust configuration cannot change platforms"
    )
    lines: list[str] = []
    if profile in {"ios", "iosxe", "iosxr", "iosxe_sdwan"}:
        header = "crypto ca trustpoint" if profile == "iosxr" else "crypto pki trustpoint"
        for row in data["trustpoint"]:
            lines.append(f"{header} {row['name']}\n")
            if "enrollment" in row:
                lines.append(
                    f" enrollment {row['enrollment']}"
                    + (f" {row['url']}" if row["enrollment"] == "url" else "")
                    + "\n"
                )
            if row.get("ca-check-strict"):
                lines.append(" ca-check-strict\n")
            if "subject-name" in row:
                lines.append(f" subject-name {row['subject-name']}\n")
            if "revocation-check" in row:
                lines.append(f" revocation-check {row['revocation-check']}\n")
    elif profile == "nxos":
        row = data["nxapi"]
        if row.get("certificate") == "sudi":
            lines.append("nxapi certificate sudi\n")
        if "protocols" in row:
            lines.append("nxapi ssl protocols " + " ".join(row["protocols"]) + "\n")
    elif profile == "eos":
        row = data["http-commands"]
        lines.append("management api http-commands\n")
        if "https-enabled" in row:
            command = "protocol https" if row["https-enabled"] else "no protocol https"
            if "https-port" in row:
                command += f" port {row['https-port']}"
            lines.append("   " + command + "\n")
        if row.get("request-client-certificate"):
            lines.append("   protocol https certificate\n")
        if "enabled" in row:
            lines.append("   no shutdown\n" if row["enabled"] else "   shutdown\n")
        for vrf in row.get("vrf", []):
            lines.append(f"   vrf {vrf['name']}\n")
            if "enabled" in vrf:
                lines.append("      no shutdown\n" if vrf["enabled"] else "      shutdown\n")
            for key, keyword in (("ipv4-access-list", "ip"), ("ipv6-access-list", "ipv6")):
                if key in vrf:
                    lines.append(f"      {keyword} access-group {vrf[key]}\n")
    elif profile == "vyos":
        for row in data["remote-syslog"]:
            prefix = f"set system syslog remote {row['address']}"
            lines.append(f"{prefix} protocol tcp\n")
            tls = row["tls"]
            lines.append(f"{prefix} tls ca-certificate {tls['ca-certificate']}\n")
            lines.append(f"{prefix} tls auth-mode {tls['auth-mode']}\n")
            lines.append(f"{prefix} tls permitted-peer {tls['permitted-peer']}\n")
    return "".join(lines)
