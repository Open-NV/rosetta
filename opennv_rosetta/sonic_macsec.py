"""SONiC MACSEC_PROFILE policy metadata for offline, redacted templates only."""

from __future__ import annotations

import re

from .model import ConfigError

INTEGER = {"priority": 255, "replay_window": 4294967295, "rekey_period": 4294967295}
BOOLEAN = {"send_sci", "enable_replay_protect"}
ENUM = {
    "cipher_suite": {"GCM-AES-128", "GCM-AES-256", "GCM-AES-XPN-128", "GCM-AES-XPN-256"},
    "policy": {"security", "integrity_only"},
}
PRIMARY = {"primary_cak", "primary_ckn"}
FALLBACK = {"fallback_cak", "fallback_ckn"}
SUPPORTED = PRIMARY | FALLBACK | BOOLEAN | INTEGER.keys() | ENUM.keys()


def require(ok):
    if not ok:
        # No field values, JSON excerpts, port labels or supplied secrets in errors.
        raise ConfigError("Expected a redacted offline SONiC MACsec policy template")


def markers(style, cipher, fallback):
    """The spellings are finite public fixture labels. No user-defined key strings."""
    size = cipher.rsplit("-", 1)[-1]
    if style == "hardware-example":
        require(not fallback)
        return {
            "primary_cak": "LAB_PLACEHOLDER_REPLACE_WITH_SECURE_CAK",
            "primary_ckn": "LAB_PLACEHOLDER_REPLACE_WITH_SECURE_CKN",
        }
    require(style == "lab-template")
    values = {
        "primary_cak": "${LAB_CAK_" + size + "_HEX}",
        "primary_ckn": "${LAB_CKN_HEX}",
    }
    if fallback:
        values.update(
            fallback_cak="${LAB_FALLBACK_CAK_" + size + "_HEX}",
            fallback_ckn="${LAB_FALLBACK_CKN_HEX}",
        )
    return values


def parse_row(name, fields):
    require(isinstance(fields, dict) and PRIMARY <= fields.keys() <= SUPPORTED)
    require(all(type(v) is str for v in fields.values()))
    row = {"name": name}
    for key, value in fields.items():
        if key in PRIMARY or key in FALLBACK:
            continue
        if key in INTEGER:
            require(re.fullmatch(r"0|[1-9][0-9]{0,9}", value) and int(value) <= INTEGER[key])
            value = int(value)
        elif key in BOOLEAN:
            require(value in {"true", "false"})
            value = value == "true"
        else:
            require(value in ENUM[key])
        row[key.replace("_", "-")] = value
    style = (
        "hardware-example"
        if fields["primary_cak"].startswith("LAB_PLACEHOLDER_")
        else "lab-template"
    )
    secondary = bool(FALLBACK & fields.keys())
    observed = {k: fields[k] for k in (PRIMARY | FALLBACK) & fields.keys()}
    require(observed == markers(style, fields.get("cipher_suite", "GCM-AES-128"), secondary))
    row["template"] = style
    if secondary:
        row["fallback"] = True
    return row


def validate(device):
    profiles = device["sonic-macsec-profile"]
    require(profiles and "macsec" not in device)
    for row in profiles:
        require(row.get("template") in {"lab-template", "hardware-example"})
        if "fallback" in row:
            require(row["fallback"] is True and row["template"] == "lab-template")
        if "replay-window" in row:
            require(row.get("enable-replay-protect") is True)
        for key in INTEGER:
            leaf = key.replace("_", "-")
            if leaf in row:
                require(type(row[leaf]) is int and 0 <= row[leaf] <= INTEGER[key])
    for port in device.get("interfaces", {}).get("interface", []):
        binding = port["config"].get("macsec")
        if binding is not None:
            require(re.fullmatch(r"Ethernet[0-9]+", port["name"]) and set(binding) == {"policy"})


def render(rows):
    result = {}
    for row in rows:
        fields = markers(
            row["template"], row.get("cipher-suite", "GCM-AES-128"), row.get("fallback", False)
        )
        for key in (*INTEGER, *sorted(BOOLEAN), *ENUM):
            leaf = key.replace("_", "-")
            if leaf in row:
                fields[key] = str(row[leaf]).lower() if key in BOOLEAN else str(row[leaf])
        result[row["name"]] = fields
    return result


def issues(rows):
    yield "sonic-macsec-placeholder-provisioning-required"
    yield "sonic-macsec-physical-port-peer-and-forwarding-review-required"
    if any(r.get("policy") == "integrity_only" for r in rows):
        yield "macsec-authentication-only-review-required"
    if any(not r.get("enable-replay-protect", False) for r in rows):
        yield "sonic-macsec-replay-disabled-or-default-review-required"
