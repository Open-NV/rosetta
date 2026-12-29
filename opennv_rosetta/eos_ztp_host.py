"""Strict offline projection of the documented EOS USB ZTP YAML subset."""

from __future__ import annotations

import re
from dataclasses import dataclass
from ipaddress import ip_address

from .model import ConfigError

_FIELDS = ("bootstrapUrl", "serverCaCertificate", "enrollmentToken", "version")
_BASENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,126}\Z")
_URL = re.compile(r"https://(\[[0-9A-Fa-f:.]+\]|[a-zA-Z0-9.-]+)(?::([1-9][0-9]{0,4}))?/(.+)")
_LABEL = re.compile(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?")


def _valid_bootstrap(value: str) -> bool:
    if not isinstance(value, str) or len(value) > 2048 or not (parts := _URL.fullmatch(value)):
        return False
    host, port, path = parts.groups()
    if len(host) > 253 or (port and int(port) > 65535):
        return False
    if host.startswith("[") or re.fullmatch("[0-9.]+", host):
        try:
            if ip_address(host.strip("[]")).version != (6 if host.startswith("[") else 4):
                return False
        except ValueError:
            return False
    elif not all(_LABEL.fullmatch(label) for label in host.split(".")):
        return False
    return all(_valid_basename(segment) for segment in path.split("/"))


@dataclass(frozen=True)
class EosUsbZtpConfig:
    bootstrap_url: str | None = None
    server_ca_certificate: str | None = None
    enrollment_token: str | None = None
    version: str | None = None


def _valid_basename(value: object) -> bool:
    return (
        isinstance(value, str)
        and bool(_BASENAME.fullmatch(value))
        and value not in {".", ".."}
        and ".." not in value
    )


def validate_usb_ztp(config: EosUsbZtpConfig) -> EosUsbZtpConfig:
    if not isinstance(config, EosUsbZtpConfig):
        raise ConfigError("Expected typed EOS USB ZTP profile")
    if config.bootstrap_url is not None and not _valid_bootstrap(config.bootstrap_url):
        raise ConfigError("Expected a plain EOS USB ZTP HTTPS bootstrap file URL")
    for value in (config.server_ca_certificate, config.enrollment_token):
        if value is not None and not _valid_basename(value):
            raise ConfigError("EOS USB ZTP references must be safe file basenames")
    if config.version is not None and config.version != "1.0":
        raise ConfigError("Unsupported EOS USB ZTP version")
    return config


def parse_usb_ztp(text: str) -> EosUsbZtpConfig:
    """Parse only documented keys with quoted, plain YAML scalar values.

    This intentionally does not implement general YAML, quoting escapes,
    aliases, tags, comments, nesting, or implicit scalar conversion.
    """
    if (
        not isinstance(text, str)
        or len(text) > 4096
        or not re.fullmatch(r"(?:[ -~]|\r?\n)+", text)
        or not text.strip()
    ):
        raise ConfigError("Expected ASCII EOS USB ZTP YAML text")
    if text.rstrip("\r\n") == "{}":
        return EosUsbZtpConfig()
    values: dict[str, str] = {}
    for raw in text.splitlines():
        if not raw:
            continue
        if raw != raw.strip() or ": " not in raw:
            raise ConfigError("Ambiguous EOS USB ZTP YAML line")
        key, scalar_value = raw.split(": ", 1)
        if key.startswith('"') and key.endswith('"'):
            key = key[1:-1]
        if key not in _FIELDS or key in values:
            raise ConfigError("Unknown or duplicate EOS USB ZTP field")
        if len(scalar_value) < 2 or scalar_value[0] != '"' or scalar_value[-1] != '"':
            raise ConfigError("EOS USB ZTP values must be quoted plain scalars")
        value = scalar_value[1:-1]
        if not value or any(char in value for char in ('"', "\\", "\t", "\r", "\n")):
            raise ConfigError("Unsupported EOS USB ZTP scalar")
        values[key] = value
    config = EosUsbZtpConfig(
        bootstrap_url=values.get("bootstrapUrl"),
        server_ca_certificate=values.get("serverCaCertificate"),
        enrollment_token=values.get("enrollmentToken"),
        version=values.get("version"),
    )
    return validate_usb_ztp(config)


def render_usb_ztp(config: EosUsbZtpConfig) -> str:
    """Render the supported quoted-scalar keys, preserving omitted fields."""
    validate_usb_ztp(config)
    values = (
        ("bootstrapUrl", config.bootstrap_url),
        ("serverCaCertificate", config.server_ca_certificate),
        ("enrollmentToken", config.enrollment_token),
        ("version", config.version),
    )
    return "".join(f'{key}: "{value}"\n' for key, value in values if value is not None) or "{}\n"
