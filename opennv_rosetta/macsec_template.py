"""Offline-only Cisco MACsec template parsing with fixed non-key placeholders.

Use these objects for offline regression tests only. Real key material is
never accepted or retained by this module. Public policy and interface
configuration is delegated to the ordinary IOS XE / NX-OS parser and renderer.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal

from . import ConfigError, parse, translate

Placeholder = Literal["<LAB-PSK-HEX>", "<LAB-PSK-HEX-1>", "<LAB-PSK-HEX-2>"]
ALGORITHM = "aes-128-cmac"
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}", re.ASCII)
LIFETIME = re.compile(
    r"send-lifetime ([0-2][0-9]:[0-5][0-9]:[0-5][0-9]) "
    r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) "
    r"([0-3][0-9]) ([0-9]{4}) duration ([0-9]{1,10})",
    re.ASCII,
)
MAX_SEND_LIFETIME = 2_147_483_646


@dataclass(frozen=True)
class TemplateKey:
    """Public key metadata plus an approved marker, never a key value."""

    key_id: str
    algorithm: Literal["aes-128-cmac"]
    placeholder: Placeholder
    send_lifetime_start_utc: str | None = None
    send_lifetime_duration_seconds: int | None = None


@dataclass(frozen=True)
class CiscoMacsecTemplate:
    """Normalized public fields and fixed placeholder slots for offline use."""

    template_id: str
    profile: Literal["iosxe", "nxos"]
    key_chain: str
    keys: tuple[TemplateKey, ...]
    public_model_json: str
    feature_macsec_present: bool
    lifetime_overlap_validated: bool

    @property
    def public_model(self) -> dict:
        """Return a fresh, validated public-only standard device model."""
        return json.loads(self.public_model_json)

    @property
    def deployment_blocked(self) -> Literal[True]:
        return True


@dataclass(frozen=True)
class RenderedMacsecTemplate:
    """Placeholder-bearing offline example with an explicit deployment block."""

    template_id: str
    profile: Literal["iosxe", "nxos"]
    native: str
    deployment_blocked: Literal[True] = True
    artifact_kind: Literal["offline-placeholder-template"] = "offline-placeholder-template"


def _fail() -> None:
    # Do not include source lines, tokens, or parsed values in errors.
    raise ConfigError("Invalid or unapproved Cisco MACsec template") from None


def _text_lines(native: str) -> list[str]:
    if (
        not isinstance(native, str)
        or not native
        or len(native) > 16_384
        or not native.isascii()
        or "\x00" in native
        or any(ord(ch) < 32 and ch not in "\r\n\t" for ch in native)
    ):
        _fail()
    lines = native.splitlines()
    if not lines or any(not line or line.rstrip() != line for line in lines):
        _fail()
    return lines


def _name(value: str) -> str:
    if not NAME.fullmatch(value):
        _fail()
    return value


def _parse_lifetime(command: str) -> tuple[datetime, int]:
    match = LIFETIME.fullmatch(command)
    if not match:
        _fail()
    clock, month, day, year, duration_text = match.groups()
    try:
        # Parse the English CLI month independently of the workstation locale.
        start = datetime(
            int(year),
            MONTHS.index(month) + 1,
            int(day),
            *map(int, clock.split(":")),
            tzinfo=timezone.utc,
        )
        duration = int(duration_text)
    except ValueError:
        _fail()
    if not 1 <= duration <= MAX_SEND_LIFETIME:
        _fail()
    return start, duration


def _lifetime_text(start: datetime, duration: int) -> str:
    return (
        f"send-lifetime {start:%H:%M:%S} {MONTHS[start.month - 1]} "
        f"{start.day:02d} {start.year:04d} duration {duration}"
    )


def _check_schedule(keys: list[TemplateKey]) -> bool:
    if len(keys) != 2 or any(key.send_lifetime_start_utc is None for key in keys):
        _fail()
    first_start = datetime.fromisoformat(keys[0].send_lifetime_start_utc)
    second_start = datetime.fromisoformat(keys[1].send_lifetime_start_utc)
    try:
        first_end = first_start + timedelta(seconds=keys[0].send_lifetime_duration_seconds)
        second_end = second_start + timedelta(seconds=keys[1].send_lifetime_duration_seconds)
    except OverflowError:
        _fail()
    if not first_start < second_start < first_end or second_end <= first_end:
        _fail()
    return True


def _public_model(profile: Literal["iosxe", "nxos"], lines: list[str]) -> str:
    """Parse and round-trip only the allowlisted public native fragment."""
    try:
        model = parse(profile, "\n".join(lines) + ("\n" if lines else ""))
        canonical = translate(profile, model)
        if parse(profile, canonical) != model:
            _fail()
        return json.dumps(model, sort_keys=True, separators=(",", ":"))
    except ConfigError:
        _fail()
    raise AssertionError("unreachable")


def parse_template(template_id: str, native: str) -> CiscoMacsecTemplate:
    """Parse a fixed Cisco fixture form with public placeholders only.

    Supported IDs are the existing IOS XE/NX-OS fixture templates and one
    synthetic NX-OS scheduled-overlap sample. Command structure is fixed while
    public names and the IOS XE interface identifier are validated and retained.
    """
    if not isinstance(template_id, str) or template_id not in {
        "iosxe-macsec-policy",
        "nxos-macsec-enable",
        "nxos-macsec-keychain-rotation",
        "nxos-macsec-keychain-scheduled",
    }:
        _fail()
    lines = _text_lines(native)
    profile: Literal["iosxe", "nxos"] = "iosxe" if template_id == "iosxe-macsec-policy" else "nxos"
    feature = False
    if profile == "nxos" and lines and lines[0] == "feature macsec":
        feature = True
        lines = lines[1:]
    if len(lines) < 3:
        _fail()
    header = re.fullmatch(r"key chain ([A-Za-z0-9][A-Za-z0-9_.-]{0,31}) macsec", lines[0], re.ASCII)
    if not header:
        _fail()
    key_chain = _name(header[1])

    keys: list[TemplateKey] = []
    public_lines: list[str] = []
    cursor = 1
    expected_ids = {
        "iosxe-macsec-policy": ["01"],
        "nxos-macsec-enable": ["1000"],
        "nxos-macsec-keychain-rotation": ["1000", "2000"],
        "nxos-macsec-keychain-scheduled": ["1000", "2000"],
    }[template_id]
    expected_placeholders: list[Placeholder] = {
        "iosxe-macsec-policy": ["<LAB-PSK-HEX>"],
        "nxos-macsec-enable": ["<LAB-PSK-HEX>"],
        "nxos-macsec-keychain-rotation": ["<LAB-PSK-HEX-1>", "<LAB-PSK-HEX-2>"],
        "nxos-macsec-keychain-scheduled": ["<LAB-PSK-HEX-1>", "<LAB-PSK-HEX-2>"],
    }[template_id]
    for key_id, placeholder in zip(expected_ids, expected_placeholders, strict=True):
        if cursor >= len(lines) or lines[cursor] != f" key {key_id}":
            _fail()
        cursor += 1
        if profile == "iosxe":
            if cursor + 1 >= len(lines):
                _fail()
            algorithm_line = lines[cursor]
            key_line = lines[cursor + 1]
            if algorithm_line != "  cryptographic-algorithm aes-128-cmac":
                _fail()
            key_match = re.fullmatch(r"  key-string (<[^<> ]+>)", key_line)
            if not key_match or key_match[1] != placeholder:
                _fail()
            keys.append(TemplateKey(key_id, ALGORITHM, placeholder))
            cursor += 2
        else:
            if cursor >= len(lines):
                _fail()
            key_match = re.fullmatch(
                r"  key-octet-string (<[^<> ]+>) cryptographic-algorithm AES_128_CMAC",
                lines[cursor],
            )
            if not key_match or key_match[1] != placeholder:
                _fail()
            cursor += 1
            start = None
            duration = None
            if template_id == "nxos-macsec-keychain-scheduled":
                if cursor >= len(lines):
                    _fail()
                if not lines[cursor].startswith("  ") or lines[cursor].startswith("   "):
                    _fail()
                start_dt, duration = _parse_lifetime(lines[cursor][2:])
                start = start_dt.isoformat()
                cursor += 1
            keys.append(
                TemplateKey(
                    key_id,
                    ALGORITHM,
                    placeholder,
                    start,
                    duration,
                )
            )

    public_lines = lines[cursor:]
    if profile == "iosxe":
        if len(public_lines) == 8 and public_lines[2] == "!" and public_lines[7] == "!":
            public_lines = public_lines[:2] + public_lines[3:7]
        elif len(public_lines) != 6:
            _fail()
    elif public_lines and public_lines[-1] == "!":
        public_lines = public_lines[:-1]
    if profile == "iosxe":
        match = (
            re.fullmatch(r"mka policy ([A-Za-z0-9][A-Za-z0-9_.-]{0,31})", public_lines[0])
            if public_lines
            else None
        )
        if not match or len(public_lines) != 6:
            _fail()
        policy = _name(match[1])
        interface_match = re.fullmatch(
            r"interface ((?:GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|FortyGigabitEthernet|HundredGigE)[0-9]+(?:/[0-9]+){1,3})",
            public_lines[2],
        )
        if (
            public_lines[1] != " macsec-cipher-suite gcm-aes-128"
            or not interface_match
            or public_lines[3] != f" mka policy {policy}"
            or public_lines[4] != f" mka pre-shared-key key-chain {key_chain}"
            or public_lines[5] != " macsec network-link"
        ):
            _fail()
    elif template_id == "nxos-macsec-enable":
        match = (
            re.fullmatch(r"macsec policy ([A-Za-z0-9][A-Za-z0-9_.-]{0,31})", public_lines[0])
            if public_lines
            else None
        )
        if (
            not match
            or len(public_lines) != 3
            or public_lines[1] != " cipher-suite GCM-AES-128"
            or public_lines[2] != " security-policy must-secure"
            or not feature
        ):
            _fail()
    elif public_lines or feature != (template_id == "nxos-macsec-keychain-scheduled"):
        _fail()

    public_fragment = (["feature macsec"] if feature else []) + public_lines
    try:
        public_model_json = _public_model(profile, public_fragment)
    except (IndexError, TypeError, ValueError):
        _fail()
    if template_id == "iosxe-macsec-policy":
        public_model = json.loads(public_model_json)
        try:
            binding = public_model["opennv-rosetta:device"]["interfaces"]["interface"][0]["config"][
                "macsec"
            ]
            policies = public_model["opennv-rosetta:device"]["macsec"]["policy"]
        except (KeyError, IndexError, TypeError):
            _fail()
        if binding.get("key-chain") != key_chain or not policies or policies[0]["name"] != policy:
            _fail()
    elif template_id == "nxos-macsec-enable":
        public_model = json.loads(public_model_json)
        if not public_model["opennv-rosetta:device"].get("macsec", {}).get("policy"):
            _fail()

    overlap = False
    if template_id == "nxos-macsec-keychain-scheduled":
        overlap = _check_schedule(keys)
    elif any(key.send_lifetime_start_utc is not None for key in keys):
        _fail()
    return CiscoMacsecTemplate(
        template_id=template_id,
        profile=profile,
        key_chain=key_chain,
        keys=tuple(keys),
        public_model_json=public_model_json,
        feature_macsec_present=feature,
        lifetime_overlap_validated=overlap,
    )


def render_template(template: CiscoMacsecTemplate) -> RenderedMacsecTemplate:
    """Render only an offline, placeholder-bearing artifact.

    The result carries a deployment blocker. The standard
    ``translate`` output contributes public policy/interface settings only.
    """
    if (
        not isinstance(template, CiscoMacsecTemplate)
        or type(template.keys) is not tuple
        or not 1 <= len(template.keys) <= 2
        or any(type(k) is not TemplateKey for k in template.keys)
        or not isinstance(template.key_chain, str)
        or not NAME.fullmatch(template.key_chain)
        or type(template.feature_macsec_present) is not bool
        or type(template.lifetime_overlap_validated) is not bool
        or type(template.public_model_json) is not str
        or len(template.public_model_json) > 16_384
    ):
        _fail()
    try:
        public_model = template.public_model
        public_native = translate(template.profile, public_model)
    except (
        ConfigError,
        TypeError,
        ValueError,
        KeyError,
        AttributeError,
        RecursionError,
        IndexError,
    ):
        _fail()
    public_lines = public_native.splitlines()
    lines: list[str] = []
    if template.profile == "nxos" and template.feature_macsec_present:
        lines.append("feature macsec")
    lines.append(f"key chain {template.key_chain} macsec")
    for key in template.keys:
        lines.extend(
            [
                f" key {key.key_id}",
                f"  key-octet-string {key.placeholder} cryptographic-algorithm AES_128_CMAC",
            ]
            if template.profile == "nxos"
            else [
                f" key {key.key_id}",
                "  cryptographic-algorithm aes-128-cmac",
                f"  key-string {key.placeholder}",
            ]
        )
        if key.send_lifetime_start_utc is not None:
            if type(key.send_lifetime_duration_seconds) is not int:
                _fail()
            try:
                start = datetime.fromisoformat(key.send_lifetime_start_utc)
            except (TypeError, ValueError):
                _fail()
            lines.append("  " + _lifetime_text(start, key.send_lifetime_duration_seconds))
    if template.profile == "nxos" and public_lines and public_lines[0] == "feature macsec":
        public_lines = public_lines[1:]
    lines.extend(public_lines)
    native = "\n".join(lines) + "\n"
    try:
        if parse_template(template.template_id, native) != template:
            _fail()
    except ConfigError:
        _fail()
    return RenderedMacsecTemplate(template.template_id, template.profile, native)
