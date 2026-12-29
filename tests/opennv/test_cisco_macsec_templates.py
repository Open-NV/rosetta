"""Offline-only, placeholder-safe Cisco MACsec key-chain templates."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse
from opennv_rosetta.macsec_template import parse_template, render_template

ROOT = Path(__file__).parents[2]


def research_case(platform, case_id):
    path = ROOT / "fixtures/research" / f"{platform}.json"
    return next(row for row in json.loads(path.read_text(encoding="utf-8")) if row["id"] == case_id)


@pytest.mark.parametrize(
    "platform,case_id",
    [
        ("iosxe", "iosxe-macsec-policy"),
        ("nxos", "nxos-macsec-enable"),
        ("nxos", "nxos-macsec-keychain-rotation"),
    ],
)
def test_existing_fixture_templates_retain_public_fields_and_render_offline(platform, case_id):
    case = research_case(platform, case_id)
    template = parse_template(case_id, case["native"])
    artifact = render_template(template)
    assert template.profile == platform
    assert template.deployment_blocked is True
    assert artifact.deployment_blocked is True
    assert artifact.artifact_kind == "offline-placeholder-template"
    assert "LAB-PSK-HEX" in artifact.native
    assert parse_template(case_id, artifact.native) == template
    public = template.public_model["opennv-rosetta:device"]
    assert "macsec" in public or case_id == "nxos-macsec-keychain-rotation"
    assert "LAB-PSK-HEX" not in template.public_model_json
    with pytest.raises(ConfigError):
        parse(platform, case["native"])


def test_iosxe_template_normalizes_public_policy_and_binding_separately():
    case = research_case("iosxe", "iosxe-macsec-policy")
    template = parse_template(case["id"], case["native"])
    model = template.public_model["opennv-rosetta:device"]
    policy = model["macsec"]["policy"][0]["config"]
    binding = model["interfaces"]["interface"][0]["config"]["macsec"]
    assert policy["cipher-suite"] == "GCM-AES-128"
    assert binding == {
        "policy": "LAB-MKA-POLICY",
        "key-chain": "LAB-MKA",
        "network-link": True,
    }
    assert (template.keys[0].key_id, template.keys[0].placeholder) == (
        "01",
        "<LAB-PSK-HEX>",
    )


def test_nxos_rotation_fixture_is_multi_key_but_has_no_lifetime():
    case = research_case("nxos", "nxos-macsec-keychain-rotation")
    template = parse_template(case["id"], case["native"])
    assert [key.key_id for key in template.keys] == ["1000", "2000"]
    assert [key.placeholder for key in template.keys] == [
        "<LAB-PSK-HEX-1>",
        "<LAB-PSK-HEX-2>",
    ]
    assert not template.lifetime_overlap_validated
    assert all(key.send_lifetime_start_utc is None for key in template.keys)


def test_scheduled_nxos_template_requires_and_validates_finite_overlap():
    path = ROOT / "fixtures/macsec-templates/nxos-keychain-overlap.cfg"
    native = path.read_text(encoding="ascii")
    template = parse_template("nxos-macsec-keychain-scheduled", native)
    assert template.lifetime_overlap_validated
    assert [key.send_lifetime_duration_seconds for key in template.keys] == [
        63_072_000,
        63_072_000,
    ]
    artifact = render_template(template)
    assert "send-lifetime 00:00:00 Jan 01 2030 duration 63072000" in artifact.native
    assert "send-lifetime 00:00:00 Dec 31 2030 duration 63072000" in artifact.native
    assert parse_template("nxos-macsec-keychain-scheduled", artifact.native) == template


@pytest.mark.parametrize(
    "case_id,native,secret",
    [
        (
            "iosxe-macsec-policy",
            research_case("iosxe", "iosxe-macsec-policy")["native"].replace(
                "<LAB-PSK-HEX>", "00112233445566778899AABBCCDDEEFF"
            ),
            "00112233445566778899AABBCCDDEEFF",
        ),
        (
            "nxos-macsec-enable",
            research_case("nxos", "nxos-macsec-enable")["native"].replace(
                "<LAB-PSK-HEX>", "0" * 64
            ),
            "0" * 64,
        ),
        (
            "nxos-macsec-keychain-rotation",
            research_case("nxos", "nxos-macsec-keychain-rotation")["native"].replace(
                "<LAB-PSK-HEX-2>", "<LAB-PSK-HEX>"
            ),
            "LAB-PSK-HEX",
        ),
        (
            "nxos-macsec-keychain-rotation",
            research_case("nxos", "nxos-macsec-keychain-rotation")["native"].replace(
                "<LAB-PSK-HEX-1>", "<LAB-PSK-HEX-01>"
            ),
            "LAB-PSK-HEX-01",
        ),
    ],
)
def test_supplied_key_material_and_unapproved_placeholders_fail_without_echo(
    case_id, native, secret
):
    with pytest.raises(ConfigError) as error:
        parse_template(case_id, native)
    assert secret not in str(error.value)


@pytest.mark.parametrize(
    "rewrite",
    [
        lambda text: text.replace("AES_128_CMAC", "AES_256_CMAC"),
        lambda text: text.replace("key 2000", "key 2001"),
        lambda text: text.replace(
            "send-lifetime 00:00:00 Dec 31 2030",
            "send-lifetime 00:00:00 Jan 02 2032",
        ),
        lambda text: text.replace("duration 63072000", "duration 0", 1),
        lambda text: text.replace("  send-lifetime", "send-lifetime"),
        lambda text: text + "interface Ethernet1/10\n macsec keychain LAB-MKA\n",
    ],
)
def test_scheduled_nxos_template_rejects_invalid_or_nonoverlapping_forms(rewrite):
    native = (ROOT / "fixtures/macsec-templates/nxos-keychain-overlap.cfg").read_text(
        encoding="ascii"
    )
    with pytest.raises(ConfigError):
        parse_template("nxos-macsec-keychain-scheduled", rewrite(native))


def test_unknown_templates_and_public_commands_are_not_stored_or_echoed():
    native = research_case("nxos", "nxos-macsec-enable")["native"]
    with pytest.raises(ConfigError) as unknown:
        parse_template("nxos-unbounded-template", native)
    assert "nxos-unbounded-template" not in str(unknown.value)
    with pytest.raises(ConfigError) as extra:
        parse_template("nxos-macsec-enable", native + "username root secret PRIVATE-CANARY\n")
    assert "PRIVATE-CANARY" not in str(extra.value)


def test_renderer_revalidates_manually_constructed_template_objects():
    case = research_case("nxos", "nxos-macsec-enable")
    template = parse_template(case["id"], case["native"])
    bad_key = replace(template.keys[0], placeholder="00112233445566778899AABBCCDDEEFF")
    bad_template = replace(template, keys=(bad_key,))
    with pytest.raises(ConfigError) as error:
        render_template(bad_template)
    assert "00112233445566778899AABBCCDDEEFF" not in str(error.value)


def test_impossible_utc_window_and_malformed_model_fail_with_a_safe_error():
    text = Path("fixtures/macsec-templates/nxos-keychain-overlap.cfg").read_text()
    for wrong in [text.replace("2030", "9999"), text.replace("00:00:00", "25:00:00")]:
        with pytest.raises(ConfigError):
            parse_template("nxos-macsec-keychain-scheduled", wrong)
    template = parse_template("nxos-macsec-keychain-scheduled", text)
    for bad in (
        replace(template, keys=(None,)),
        replace(template, public_model_json="[]"),
        replace(template, public_model_json="private-canary"),
        replace(template, lifetime_overlap_validated=1),
    ):
        with pytest.raises(ConfigError) as caught:
            render_template(bad)
        assert "private-canary" not in str(caught.value)
