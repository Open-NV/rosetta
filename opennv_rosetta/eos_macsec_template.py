"""Offline EOS MACsec template validation with fixed non-secret markers.

The returned object records only exact marker names in key positions. It does
not retain, hash, echo, or accept CAK/CKN/SAK material.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Literal

from .model import ConfigError

MKA_ID = "eos-macsec-mka-profile"
STATIC_ID = "eos-macsec-static-sak-xpn"
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}", re.ASCII)
_INTERFACE = re.compile(r"Ethernet[0-9]+(?:/[0-9]+){0,2}", re.ASCII)
_MKA_OPTION_ORDER = (
    "fallback",
    "priority",
    "rekey",
    "replay",
    "sci",
    "traffic-unprotected-allow",
)
_MKA_CKN = "${LAB_CKN_HEX}"
_MKA_CAK = "${LAB_CAK_128_HEX}"
_MKA_FALLBACK_CKN = "${LAB_FALLBACK_CKN_HEX}"
_MKA_FALLBACK_CAK = "${LAB_FALLBACK_CAK_128_HEX}"
_STATIC_SAK = "${LAB_SAK_128_HEX}"
_MKA_CIPHERS = {"aes128-gcm-xpn", "aes256-gcm-xpn"}
_STATIC_CIPHERS = {"aes128gcm-xpn", "aes256gcm-xpn"}


_CAK_MARKERS = (_MKA_CAK, "${LAB_CAK_256_HEX}")
_FALLBACK_CAK_MARKERS = (_MKA_FALLBACK_CAK, "${LAB_FALLBACK_CAK_256_HEX}")
_SAK_MARKERS = (_STATIC_SAK, "${LAB_SAK_256_HEX}")


def _fail() -> None:
    raise ConfigError("Invalid or unapproved EOS MACsec template") from None


@dataclass(frozen=True)
class EosMacsecTemplate:
    template_id: Literal["eos-macsec-mka-profile", "eos-macsec-static-sak-xpn"]
    kind: Literal["mka", "static-sak"]
    profile: str
    interface: str
    cipher: str
    key_markers: tuple[str, ...]
    key_server_priority: int | None = None
    rekey_period_seconds: int | None = None
    channels: tuple[tuple[str, str, int, str], ...] = ()
    fallback_key_markers: tuple[str, str] | None = None
    replay_policy: str | int | None = None
    mka_option_order: tuple[str, ...] = ()
    sci: bool | None = None
    traffic_unprotected_allow: bool | None = None

    @property
    def deployment_blocked(self) -> Literal[True]:
        return True

    @property
    def review_reasons(self) -> tuple[str, ...]:
        # A marker describes the requested size only. Never infer actual key length.
        expected = "256" if self.cipher.startswith("aes256") else "128"
        size_markers = tuple(marker for marker in self.key_markers if marker != _MKA_CKN)
        if self.kind == "mka" and self.fallback_key_markers is not None:
            size_markers += (self.fallback_key_markers[1],)
        warnings = (
            ("eos-macsec-key-size-and-cipher-review-required",)
            if any(expected not in marker for marker in size_markers)
            else ()
        )
        if self.kind == "mka":
            extra = ()
            if self.fallback_key_markers is not None:
                extra += ("eos-macsec-fallback-marker-provisioning-required",)
            if self.replay_policy == "disabled":
                extra += ("eos-macsec-replay-disabled-review-required",)
            elif type(self.replay_policy) is int:
                extra += ("eos-macsec-replay-window-review-required",)
            if self.traffic_unprotected_allow is True:
                extra += ("eos-macsec-unprotected-traffic-allowed",)
            return (
                warnings
                + extra
                + (
                    "eos-macsec-marker-provisioning-required",
                    "eos-macsec-license-platform-peer-and-forwarding-review-required",
                )
            )
        return warnings + (
            "eos-macsec-static-sak-marker-provisioning-required",
            "eos-macsec-static-sak-reciprocal-rx-tx-channel-review-required",
            "eos-macsec-license-platform-and-forwarding-review-required",
        )

    @property
    def public_model(self) -> dict:
        """Return the canonical secret-free projection used for audit/integration."""
        checked = parse_template(self.template_id, render_template(self))
        return checked._public_model()

    def _public_model(self) -> dict:
        result = {
            "template-id": self.template_id,
            "kind": self.kind,
            "profile": self.profile,
            "interface": self.interface,
            "cipher": self.cipher,
            "deployment-blocked": True,
            "review-reasons": list(self.review_reasons),
        }
        if self.kind == "mka":
            result["mka"] = {
                "key-markers": list(self.key_markers),
                "key-server-priority": self.key_server_priority,
                "rekey-period-seconds": self.rekey_period_seconds,
            }
            if self.fallback_key_markers is not None:
                result["mka"]["fallback-key-markers"] = list(self.fallback_key_markers)
            if self.replay_policy is not None:
                result["mka"]["replay-policy"] = self.replay_policy
            if self.sci is not None:
                result["mka"]["sci"] = self.sci
            if self.traffic_unprotected_allow is not None:
                result["mka"]["traffic-unprotected-allow"] = self.traffic_unprotected_allow
        else:
            result["static-sak"] = {
                "key-markers": list(self.key_markers),
                "channels": [
                    {
                        "direction": direction,
                        "identifier": identifier,
                        "an": an,
                        "key-marker": marker,
                    }
                    for direction, identifier, an, marker in self.channels
                ],
            }
        return json.loads(json.dumps(result, sort_keys=True))


def _lines(native: str) -> list[str]:
    if (
        not isinstance(native, str)
        or not native
        or len(native) > 8192
        or not native.isascii()
        or "\x00" in native
        or any(ord(ch) < 32 and ch not in "\r\n\t" for ch in native)
    ):
        _fail()
    lines = native.splitlines()
    if any(not line or line.rstrip() != line or "\t" in line for line in lines):
        _fail()
    return lines


def _valid_name(value: str) -> bool:
    return isinstance(value, str) and _NAME.fullmatch(value) is not None


def _sci(value: str) -> bool:
    match = re.fullmatch(r"([0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5})::([0-9]{1,5})", value, re.ASCII)
    return match is not None and 1 <= int(match[2]) <= 65535


def parse_template(template_id: str, native: str) -> EosMacsecTemplate:
    """Parse one EOS profile template using only exact key marker tokens."""
    if not isinstance(template_id, str) or template_id not in {MKA_ID, STATIC_ID}:
        _fail()
    lines = _lines(native)
    if (
        len(lines) < (6 if template_id == MKA_ID else 9)
        or lines[0] != "mac security"
        or not lines[1].startswith("   profile ")
    ):
        _fail()
    profile = lines[1][11:]
    if not _valid_name(profile):
        _fail()
    if template_id == MKA_ID:
        interface_match = re.fullmatch(r"interface (.+)", lines[-2], re.ASCII)
        if not interface_match or lines[-1] != "   mac security profile " + profile:
            _fail()
        interface = interface_match[1]
        if not _INTERFACE.fullmatch(interface):
            _fail()
        body = lines[2:-2]
        if len(body) < 2 or not body[0].startswith("      cipher "):
            _fail()
        cipher = body[0][13:]
        if cipher not in _MKA_CIPHERS:
            _fail()
        key_match = re.fullmatch(r"      key (\$\{[^}]+\}) 0 (\$\{[^}]+\})", body[1], re.ASCII)
        if not key_match or key_match[1] != _MKA_CKN or key_match[2] not in _CAK_MARKERS:
            _fail()
        priority = None
        rekey = None
        fallback = None
        replay = None
        sci = None
        traffic_unprotected_allow = None
        order = []
        seen = set()
        for line in body[2:]:
            fallback_match = re.fullmatch(
                r"      key (\$\{[^}]+\}) 0 (\$\{[^}]+\}) fallback", line, re.ASCII
            )
            priority_match = re.fullmatch(
                r"      mka key-server priority ([0-9]{1,3})", line, re.ASCII
            )
            rekey_match = re.fullmatch(
                r"      mka session rekey-period ([0-9]{1,6})", line, re.ASCII
            )
            replay_match = re.fullmatch(
                r"      replay protection (disabled|window ([0-9]{1,10}))", line, re.ASCII
            )
            sci_match = re.fullmatch(r"      (no )?sci", line, re.ASCII)
            unprotected_match = re.fullmatch(
                r"      (no )?traffic unprotected allow", line, re.ASCII
            )
            if fallback_match and "fallback" not in seen:
                if (
                    fallback_match[1] != _MKA_FALLBACK_CKN
                    or fallback_match[2] not in _FALLBACK_CAK_MARKERS
                ):
                    _fail()
                fallback = (fallback_match[1], fallback_match[2])
                seen.add("fallback")
                order.append("fallback")
            elif priority_match and "priority" not in seen:
                priority = int(priority_match[1])
                if priority > 255:
                    _fail()
                seen.add("priority")
                order.append("priority")
            elif rekey_match and "rekey" not in seen:
                rekey = int(rekey_match[1])
                if not 30 <= rekey <= 100000:
                    _fail()
                seen.add("rekey")
                order.append("rekey")
            elif replay_match and "replay" not in seen:
                replay = replay_match[1] if replay_match[1] == "disabled" else int(replay_match[2])
                if type(replay) is int and replay > 4294967295:
                    _fail()
                seen.add("replay")
                order.append("replay")
            elif sci_match and "sci" not in seen:
                sci = sci_match[1] is None
                seen.add("sci")
                order.append("sci")
            elif unprotected_match and "traffic-unprotected-allow" not in seen:
                traffic_unprotected_allow = unprotected_match[1] is None
                seen.add("traffic-unprotected-allow")
                order.append("traffic-unprotected-allow")
            else:
                _fail()
        return EosMacsecTemplate(
            template_id,
            "mka",
            profile,
            interface,
            cipher,
            (_MKA_CKN, key_match[2]),
            priority,
            rekey,
            fallback_key_markers=fallback,
            replay_policy=replay,
            sci=sci,
            traffic_unprotected_allow=traffic_unprotected_allow,
            mka_option_order=()
            if order == [name for name in _MKA_OPTION_ORDER if name in seen]
            else tuple(order),
        )

    interface_match = re.fullmatch(r"interface (.+)", lines[-2], re.ASCII)
    if not interface_match or lines[-1] != "   mac security profile " + profile:
        _fail()
    interface = interface_match[1]
    if not _INTERFACE.fullmatch(interface):
        _fail()
    body = lines[2:-2]
    if len(body) < 5 or not body[0].startswith("      cipher "):
        _fail()
    cipher = body[0][13:]
    if cipher not in _STATIC_CIPHERS or body[1] != "      key source sak static":
        _fail()
    channels: list[tuple[str, str, int, str]] = []
    cursor = 2
    directions = set()
    markers = []
    while cursor < len(body):
        channel = re.fullmatch(r"      secure channel (rx|tx)", body[cursor], re.ASCII)
        if not channel:
            _fail()
        direction = channel[1]
        if direction in directions:
            _fail()
        directions.add(direction)
        cursor += 1
        identifier_match = (
            re.fullmatch(r"         identifier (.+)", body[cursor], re.ASCII)
            if cursor < len(body)
            else None
        )
        if not identifier_match:
            _fail()
        identifier = identifier_match[1]
        if not _sci(identifier):
            _fail()
        cursor += 1
        associations = 0
        while cursor < len(body) and body[cursor].startswith("         an "):
            key = re.fullmatch(r"         an ([0-3]) key 0 (\$\{[^}]+\})", body[cursor], re.ASCII)
            if not key or key[2] not in _SAK_MARKERS:
                _fail()
            an = int(key[1])
            # The pinned EOS transmit example uses AN 0. Accept only that
            # shape until other transmit values have direct evidence.
            if direction == "tx" and an != 0:
                _fail()
            if any(row[0] == direction and row[2] == an for row in channels):
                _fail()
            if direction == "tx" and associations:
                _fail()
            channels.append((direction, identifier, an, key[2]))
            markers.append(key[2])
            associations += 1
            cursor += 1
        if (
            not associations
            or (direction == "tx" and associations != 1)
            or (direction == "rx" and associations > 4)
        ):
            _fail()
    if not directions:
        _fail()
    return EosMacsecTemplate(
        template_id,
        "static-sak",
        profile,
        interface,
        cipher,
        tuple(markers),
        channels=tuple(channels),
    )


def render_template(template: EosMacsecTemplate) -> str:
    """Render only a validated template; malformed objects fail without echo."""
    if (
        not isinstance(template, EosMacsecTemplate)
        or not _valid_name(template.profile)
        or not isinstance(template.interface, str)
        or not _INTERFACE.fullmatch(template.interface)
        or not isinstance(template.cipher, str)
        or any(
            v is not None and type(v) is not int
            for v in (template.key_server_priority, template.rekey_period_seconds)
        )
        or (template.sci is not None and type(template.sci) is not bool)
        or (
            template.traffic_unprotected_allow is not None
            and type(template.traffic_unprotected_allow) is not bool
        )
    ):
        _fail()
    lines = ["mac security", f"   profile {template.profile}", f"      cipher {template.cipher}"]
    if template.kind == "mka" and template.template_id == MKA_ID:
        if (
            not isinstance(template.key_markers, tuple)
            or template.key_markers not in tuple((_MKA_CKN, marker) for marker in _CAK_MARKERS)
            or (
                template.fallback_key_markers is not None
                and (
                    not isinstance(template.fallback_key_markers, tuple)
                    or template.fallback_key_markers
                    not in tuple((_MKA_FALLBACK_CKN, marker) for marker in _FALLBACK_CAK_MARKERS)
                )
            )
            or (
                template.replay_policy is not None
                and template.replay_policy != "disabled"
                and (
                    type(template.replay_policy) is not int
                    or not 0 <= template.replay_policy <= 4294967295
                )
            )
            or not isinstance(template.mka_option_order, tuple)
            or any(
                not isinstance(item, str) or item not in _MKA_OPTION_ORDER
                for item in template.mka_option_order
            )
            or len(set(template.mka_option_order)) != len(template.mka_option_order)
        ):
            _fail()
        lines.append(f"      key {_MKA_CKN} 0 {template.key_markers[1]}")
        available = {
            "fallback": template.fallback_key_markers is not None,
            "priority": template.key_server_priority is not None,
            "rekey": template.rekey_period_seconds is not None,
            "replay": template.replay_policy is not None,
            "sci": template.sci is not None,
            "traffic-unprotected-allow": template.traffic_unprotected_allow is not None,
        }
        order = list(template.mka_option_order)
        order.extend(item for item in _MKA_OPTION_ORDER if available[item] and item not in order)
        if any(not available[item] for item in order):
            _fail()
        for item in order:
            if item == "fallback":
                lines.append(
                    f"      key {template.fallback_key_markers[0]} 0 {template.fallback_key_markers[1]} fallback"
                )
            elif item == "priority":
                if not 0 <= template.key_server_priority <= 255:
                    _fail()
                lines.append(f"      mka key-server priority {template.key_server_priority}")
            elif item == "rekey":
                if not 30 <= template.rekey_period_seconds <= 100000:
                    _fail()
                lines.append(f"      mka session rekey-period {template.rekey_period_seconds}")
            elif item == "replay":
                lines.append(
                    "      replay protection disabled"
                    if template.replay_policy == "disabled"
                    else f"      replay protection window {template.replay_policy}"
                )
            elif item == "sci":
                lines.append("      sci" if template.sci else "      no sci")
            else:
                lines.append(
                    "      traffic unprotected allow"
                    if template.traffic_unprotected_allow
                    else "      no traffic unprotected allow"
                )
    elif template.kind == "static-sak" and template.template_id == STATIC_ID:
        if (
            template.sci is not None
            or template.traffic_unprotected_allow is not None
            or not isinstance(template.channels, tuple)
            or not template.channels
            or any(
                not isinstance(row, tuple)
                or len(row) != 4
                or row[0] not in ("rx", "tx")
                or not isinstance(row[1], str)
                or not _sci(row[1])
                or type(row[2]) is not int
                or row[3] not in _SAK_MARKERS
                for row in template.channels
            )
        ):
            _fail()
        lines.append("      key source sak static")
        for direction in dict.fromkeys(row[0] for row in template.channels):
            rows = [row for row in template.channels if row[0] == direction]
            if not rows:
                continue
            lines.append(f"      secure channel {direction}")
            identifiers = {row[1] for row in rows}
            if len(identifiers) != 1:
                _fail()
            lines.append(f"         identifier {rows[0][1]}")
            for _, _identifier, an, _marker in rows:
                lines.append(f"         an {an} key 0 {_marker}")
    else:
        _fail()
    lines.extend((f"interface {template.interface}", f"   mac security profile {template.profile}"))
    rendered = "\n".join(lines) + "\n"
    if parse_template(template.template_id, rendered) != template:
        _fail()
    return rendered
