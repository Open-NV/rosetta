"""Strict parsers for selected SONiC host-side configuration files.

These profiles are deliberately separate from CONFIG_DB: RADIUS NSS identity
mapping text belongs in ``/etc/radius_nss.conf`` and the ZTP feature flag
belongs in ``/host/ztp/ztp_cfg.json``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .model import ConfigError
from .native import decode_json

_USER = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]{0,31}\Z")
_GROUP = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]{0,31}\Z")
_SHELL = re.compile(r"/[A-Za-z0-9_./+-]{1,126}\Z")
_RADIUS_FIELDS = ("user_priv", "pw_info", "gid", "group", "shell")


@dataclass(frozen=True)
class RadiusPrivilegeMapping:
    privilege: int
    user: str
    gid: int
    groups: tuple[str, ...]
    shell: str


@dataclass(frozen=True)
class RadiusNssConfig:
    mappings: tuple[RadiusPrivilegeMapping, ...]


@dataclass(frozen=True)
class ZtpServiceConfig:
    feat_inband: bool


def validate_radius_nss(config: RadiusNssConfig) -> RadiusNssConfig:
    if not isinstance(config, RadiusNssConfig) or not isinstance(config.mappings, tuple):
        raise ConfigError("Expected typed SONiC RADIUS NSS configuration")
    if not config.mappings:
        raise ConfigError("Empty privilege mappings")
    seen: set[int] = set()
    for item in config.mappings:
        if (
            not isinstance(item, RadiusPrivilegeMapping)
            or isinstance(item.privilege, bool)
            or not isinstance(item.privilege, int)
            or not 1 <= item.privilege <= 15
            or item.privilege in seen
            or not isinstance(item.user, str)
            or not _USER.fullmatch(item.user)
            or isinstance(item.gid, bool)
            or not isinstance(item.gid, int)
            or not 1 <= item.gid <= 2_147_483_647
            or not isinstance(item.groups, tuple)
            or not item.groups
            or any(
                not isinstance(group, str) or not _GROUP.fullmatch(group) for group in item.groups
            )
            or len(set(item.groups)) != len(item.groups)
            or not isinstance(item.shell, str)
            or not _SHELL.fullmatch(item.shell)
            or {"", ".", ".."}.intersection(item.shell[1:].split("/"))
        ):
            raise ConfigError("Invalid SONiC RADIUS NSS privilege mapping")
        seen.add(item.privilege)
    return config


def parse_radius_nss(text: str) -> RadiusNssConfig:
    """Parse the documented semicolon-delimited user privilege mapping lines."""
    if not isinstance(text, str) or "\x00" in text:
        raise ConfigError("Expected SONiC RADIUS NSS text")
    rows: list[RadiusPrivilegeMapping] = []
    for raw in text.splitlines():
        if not raw:
            continue
        pieces = raw.split(";")
        if len(pieces) != len(_RADIUS_FIELDS):
            raise ConfigError("Unsupported SONiC RADIUS NSS line format")
        values: dict[str, str] = {}
        for piece in pieces:
            key, sep, value = piece.partition("=")
            if not sep or key not in _RADIUS_FIELDS or key in values or not value:
                raise ConfigError("Unsupported SONiC RADIUS NSS line format")
            values[key] = value
        if set(values) != set(_RADIUS_FIELDS):
            raise ConfigError("SONiC RADIUS NSS fields are incomplete")
        privilege_text = values["user_priv"]
        gid_text = values["gid"]
        if not re.fullmatch(r"(?:[1-9]|1[0-5])", privilege_text):
            raise ConfigError("Invalid SONiC RADIUS privilege level")
        if not re.fullmatch(r"[1-9][0-9]{0,9}", gid_text):
            raise ConfigError("Invalid SONiC RADIUS NSS group identifier")
        groups = tuple(values["group"].split(","))
        rows.append(
            RadiusPrivilegeMapping(
                privilege=int(privilege_text),
                user=values["pw_info"],
                gid=int(gid_text),
                groups=groups,
                shell=values["shell"],
            )
        )
    if not rows:
        raise ConfigError("SONiC RADIUS NSS mapping is empty")
    return validate_radius_nss(RadiusNssConfig(tuple(rows)))


def render_radius_nss(config: RadiusNssConfig) -> str:
    """Render only the documented RADIUS privilege mapping subset."""
    validate_radius_nss(config)
    return "".join(
        f"user_priv={row.privilege};pw_info={row.user};gid={row.gid};"
        f"group={','.join(row.groups)};shell={row.shell}\n"
        for row in config.mappings
    )


def validate_ztp_cfg(config: ZtpServiceConfig) -> ZtpServiceConfig:
    if not isinstance(config, ZtpServiceConfig) or type(config.feat_inband) is not bool:
        raise ConfigError("Expected typed SONiC ZTP in-band setting")
    return config


def parse_ztp_cfg(text: str) -> ZtpServiceConfig:
    """Parse the one documented ZTP service option supported by this profile."""
    data = decode_json(text)
    if not isinstance(data, dict) or set(data) != {"feat-inband"}:
        raise ConfigError("Unsupported SONiC ZTP configuration shape")
    return validate_ztp_cfg(ZtpServiceConfig(data["feat-inband"]))


def render_ztp_cfg(config: ZtpServiceConfig) -> str:
    validate_ztp_cfg(config)
    return json.dumps({"feat-inband": config.feat_inband}, indent=2) + "\n"
