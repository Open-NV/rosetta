"""Check offline placeholders without returning identifiers, key material or source commands."""

from . import eos_macsec_template, macsec_template
from .model import ConfigError

PROFILES = {
    "iosxe-macsec-policy": "iosxe",
    "nxos-macsec-enable": "nxos",
    "nxos-macsec-keychain-rotation": "nxos",
    "nxos-macsec-keychain-scheduled": "nxos",
    eos_macsec_template.MKA_ID: "eos",
    eos_macsec_template.STATIC_ID: "eos",
}


def audit_template(template_id, native):
    """Verify the marker grammar and its round trip. Never certify a deployable device."""
    if not isinstance(template_id, str) or template_id not in PROFILES:
        raise ConfigError("Unsupported MACsec template")
    platform = PROFILES[template_id]
    if platform == "eos":
        template = eos_macsec_template.parse_template(template_id, native)
        output = eos_macsec_template.render_template(template)
        replay = eos_macsec_template.parse_template(template_id, output)
        reasons = template.review_reasons
    else:
        template = macsec_template.parse_template(template_id, native)
        rendered = macsec_template.render_template(template)
        if rendered.deployment_blocked is not True:
            raise ConfigError("Missing MACsec template deployment block")
        replay = macsec_template.parse_template(template_id, rendered.native)
        reasons = (
            "cisco-macsec-external-key-provisioning-required",
            "cisco-macsec-port-platform-peer-and-forwarding-review-required",
        )
    if template.deployment_blocked is not True or replay != template:
        raise ConfigError("Invalid MACsec template round trip")
    return {
        "platform": platform,
        "template_id": template_id,
        "round_trip": True,
        "deployment_blocked": True,
        "review_reasons": list(reasons),
    }
