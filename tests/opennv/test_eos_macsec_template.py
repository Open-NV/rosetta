from dataclasses import replace

import pytest

from opennv_rosetta.eos_macsec_template import (
    MKA_ID,
    STATIC_ID,
    parse_template,
    render_template,
)
from opennv_rosetta.model import ConfigError

MKA = """mac security
   profile LAB-MACSEC
      cipher aes256-gcm-xpn
      key ${LAB_CKN_HEX} 0 ${LAB_CAK_128_HEX}
      mka key-server priority 10
interface Ethernet10
   mac security profile LAB-MACSEC
"""

STATIC = """mac security
   profile LAB-STATIC
      cipher aes128gcm-xpn
      key source sak static
      secure channel tx
         identifier 02:00:00:00:00:01::10
         an 0 key 0 ${LAB_SAK_128_HEX}
interface Ethernet10
   mac security profile LAB-STATIC
"""


def test_mka_profile_is_placeholder_only_and_round_trips():
    template = parse_template(MKA_ID, MKA)
    assert template.kind == "mka"
    assert template.key_markers == ("${LAB_CKN_HEX}", "${LAB_CAK_128_HEX}")
    assert template.deployment_blocked is True
    assert template.public_model["mka"]["key-server-priority"] == 10
    assert render_template(template) == MKA
    assert parse_template(MKA_ID, render_template(template)) == template
    assert "fallback-key-markers" not in template.public_model["mka"]
    assert "replay-policy" not in template.public_model["mka"]


@pytest.mark.parametrize(
    "fallback,replay",
    [
        (
            "      key ${LAB_FALLBACK_CKN_HEX} 0 ${LAB_FALLBACK_CAK_256_HEX} fallback\n",
            "      replay protection window 0\n",
        ),
        (
            "      key ${LAB_FALLBACK_CKN_HEX} 0 ${LAB_FALLBACK_CAK_128_HEX} fallback\n",
            "      replay protection window 4294967295\n",
        ),
        ("", "      replay protection disabled\n"),
    ],
)
def test_mka_fallback_and_replay_options_round_trip_in_original_order(fallback, replay):
    source = MKA.replace(
        "      mka key-server priority 10\n",
        replay + "      mka key-server priority 10\n" + fallback,
    )
    template = parse_template(MKA_ID, source)
    assert render_template(template) == source
    assert parse_template(MKA_ID, render_template(template)) == template
    assert template.deployment_blocked
    assert template.public_model["deployment-blocked"] is True
    if fallback:
        fallback_markers = template.public_model["mka"]["fallback-key-markers"]
        assert fallback_markers[0] == "${LAB_FALLBACK_CKN_HEX}"
        assert fallback_markers[1] in (
            "${LAB_FALLBACK_CAK_128_HEX}",
            "${LAB_FALLBACK_CAK_256_HEX}",
        )
        assert "eos-macsec-fallback-marker-provisioning-required" in template.review_reasons
    if replay:
        assert any("replay-" in reason for reason in template.review_reasons)


@pytest.mark.parametrize(
    "line",
    [
        "      key ${LAB_CKN_HEX} 0 ${LAB_CAK_128_HEX} fallback",
        "      key ${LAB_FALLBACK_CKN_HEX} 0 real-key fallback",
        "      key ${LAB_FALLBACK_CKN_HEX} 0 ${LAB_CAK_128_HEX} fallback",
        "      replay protection window 4294967296",
        "      replay protection window -1",
        "      replay protection window 42949672960",
        "      replay protection allow",
    ],
)
def test_mka_rejects_unapproved_fallback_and_replay_forms(line):
    native = MKA.replace("interface Ethernet10", line + "\ninterface Ethernet10")
    with pytest.raises(ConfigError) as error:
        parse_template(MKA_ID, native)
    assert str(error.value) == "Invalid or unapproved EOS MACsec template"


def test_mka_rejects_duplicate_fallback_and_replay_options():
    duplicate_fallback = MKA.replace(
        "interface Ethernet10",
        "      key ${LAB_FALLBACK_CKN_HEX} 0 ${LAB_FALLBACK_CAK_128_HEX} fallback\n"
        "      key ${LAB_FALLBACK_CKN_HEX} 0 ${LAB_FALLBACK_CAK_256_HEX} fallback\ninterface Ethernet10",
    )
    duplicate_replay = MKA.replace(
        "interface Ethernet10",
        "      replay protection disabled\n      replay protection window 10\ninterface Ethernet10",
    )
    for native in (duplicate_fallback, duplicate_replay):
        with pytest.raises(ConfigError):
            parse_template(MKA_ID, native)


@pytest.mark.parametrize(
    "cipher,priority,rekey",
    [("aes128-gcm-xpn", 0, 30), ("aes256-gcm-xpn", 255, 100000), ("aes128-gcm-xpn", 16, 600)],
)
def test_mka_documented_cipher_priority_and_rekey_variations(cipher, priority, rekey):
    native = MKA.replace("aes256-gcm-xpn", cipher).replace("priority 10", f"priority {priority}")
    native = native.replace(
        "interface Ethernet10", f"      mka session rekey-period {rekey}\ninterface Ethernet10"
    )
    template = parse_template(MKA_ID, native)
    assert template.key_server_priority == priority
    assert template.rekey_period_seconds == rekey
    assert parse_template(MKA_ID, render_template(template)) == template


def test_static_sak_xpn_template_accepts_one_tx_or_up_to_four_rx_associations():
    tx = parse_template(STATIC_ID, STATIC)
    assert tx.kind == "static-sak"
    assert tx.channels == (("tx", "02:00:00:00:00:01::10", 0, "${LAB_SAK_128_HEX}"),)
    rx = STATIC.replace("cipher aes128gcm-xpn", "cipher aes256gcm-xpn").replace(
        "secure channel tx\n         identifier 02:00:00:00:00:01::10\n         an 0 key 0 ${LAB_SAK_128_HEX}",
        "secure channel rx\n         identifier 02:00:00:00:00:02::10\n"
        "         an 0 key 0 ${LAB_SAK_128_HEX}\n"
        "         an 1 key 0 ${LAB_SAK_128_HEX}\n"
        "         an 2 key 0 ${LAB_SAK_128_HEX}\n"
        "         an 3 key 0 ${LAB_SAK_128_HEX}",
    )
    receive = parse_template(STATIC_ID, rx)
    assert [row[2] for row in receive.channels] == [0, 1, 2, 3]
    assert parse_template(STATIC_ID, render_template(receive)) == receive


@pytest.mark.parametrize(
    "template_id,native",
    [
        (MKA_ID, MKA.replace("${LAB_CAK_128_HEX}", "unsafe-key-value")),
        (MKA_ID, MKA.replace("${LAB_CKN_HEX}", "0011223344556677")),
        (MKA_ID, MKA.replace("priority 10", "priority 256")),
        (MKA_ID, MKA.replace("priority 10", "priority 10\n      mka key-server priority 11")),
        (MKA_ID, MKA.replace("aes256-gcm-xpn", "aes256-cbc")),
        (
            MKA_ID,
            MKA.replace(
                "interface Ethernet10", "      mka session rekey-period 20\ninterface Ethernet10"
            ),
        ),
        (STATIC_ID, STATIC.replace("aes128gcm-xpn", "aes128-gcm")),
        (STATIC_ID, STATIC.replace("${LAB_SAK_128_HEX}", "1" * 32)),
        (STATIC_ID, STATIC.replace("an 0", "an 4")),
        (STATIC_ID, STATIC.replace("02:00:00:00:00:01::10", "02:00:00:00:00:01::0")),
        (STATIC_ID, STATIC.replace("key source sak static", "key source mka")),
        (
            STATIC_ID,
            STATIC.replace("mac security profile LAB-STATIC", "mac security profile OTHER"),
        ),
    ],
)
def test_invalid_or_secret_bearing_forms_fail_without_echo(template_id, native):
    marker = "unsafe-key-value"
    with pytest.raises(ConfigError) as error:
        parse_template(template_id, native)
    assert marker not in str(error.value)
    assert str(error.value) == "Invalid or unapproved EOS MACsec template"


def test_unknown_template_and_mutated_dataclass_fail_closed():
    with pytest.raises(ConfigError):
        parse_template("eos-unbounded-macsec", MKA)
    template = parse_template(MKA_ID, MKA)
    bad = replace(template, key_markers=("actual-secret", "${LAB_CAK_128_HEX}"))
    with pytest.raises(ConfigError) as error:
        render_template(bad)
    assert "actual-secret" not in str(error.value)
    with pytest.raises(ConfigError) as error:
        _ = bad.public_model
    assert "actual-secret" not in str(error.value)


def test_static_sak_duplicate_tx_and_more_than_four_rx_fail():
    duplicate_tx = STATIC.replace(
        "interface Ethernet10",
        "      secure channel tx\n         identifier 02:00:00:00:00:02::10\n"
        "         an 0 key 0 ${LAB_SAK_128_HEX}\ninterface Ethernet10",
    )
    with pytest.raises(ConfigError):
        parse_template(STATIC_ID, duplicate_tx)
    too_many = STATIC.replace(
        "secure channel tx\n         identifier 02:00:00:00:00:01::10\n"
        "         an 0 key 0 ${LAB_SAK_128_HEX}",
        "secure channel rx\n         identifier 02:00:00:00:00:01::10\n"
        "         an 0 key 0 ${LAB_SAK_128_HEX}\n"
        "         an 1 key 0 ${LAB_SAK_128_HEX}\n"
        "         an 2 key 0 ${LAB_SAK_128_HEX}\n"
        "         an 3 key 0 ${LAB_SAK_128_HEX}\n"
        "         an 0 key 0 ${LAB_SAK_128_HEX}",
    )
    with pytest.raises(ConfigError):
        parse_template(STATIC_ID, too_many)
    tx_an_one = STATIC.replace("an 0 key", "an 1 key")
    with pytest.raises(ConfigError):
        parse_template(STATIC_ID, tx_an_one)


@pytest.mark.parametrize("priority", [None, 0, 16, 255])
def test_mka_preserves_absent_and_explicit_priority_and_reports_marker_width(priority):
    source = MKA.replace(
        "      mka key-server priority 10\n",
        "" if priority is None else f"      mka key-server priority {priority}\n",
    )
    old = parse_template(MKA_ID, source)
    assert old.key_server_priority == priority
    flag = "eos-macsec-key-size-and-cipher-review-required"
    assert flag in old.review_reasons
    assert render_template(old) == source
    candidate = source.replace("LAB_CAK_128_HEX", "LAB_CAK_256_HEX")
    matching = parse_template(MKA_ID, candidate)
    assert flag not in matching.review_reasons
    assert matching.deployment_blocked
    assert render_template(matching) == candidate


def test_receive_and_transmit_channels_preserve_order_and_reject_malformed_metadata():
    rx = (
        "      secure channel rx\n         identifier 02:00:00:00:00:02::10\n"
        "         an 2 key 0 ${LAB_SAK_256_HEX}\n"
    )
    source = (
        STATIC.replace("interface Ethernet10", rx + "interface Ethernet10")
        .replace("aes128gcm-xpn", "aes256gcm-xpn")
        .replace("SAK_128", "SAK_256")
    )
    model = parse_template(STATIC_ID, source)
    assert render_template(model) == source
    assert len(model.channels) == 2
    for broken in (((),), ((True, "bad", 0, "secret"),), (("tx", None, 0, "secret"),)):
        with pytest.raises(ConfigError):
            render_template(replace(model, channels=broken))


def test_mka_canonical_order_preserves_existing_constructor_and_adds_no_defaults():
    parsed = parse_template(MKA_ID, MKA)
    assert parsed.mka_option_order == ()
    assert render_template(replace(parsed, mka_option_order=())) == MKA
    assert "fallback-key-markers" not in parsed.public_model["mka"]
    assert "replay-policy" not in parsed.public_model["mka"]
    with pytest.raises(ConfigError):
        render_template(replace(parsed, mka_option_order=("fallback",)))
    with pytest.raises(ConfigError):
        render_template(replace(parsed, replay_policy=True))


@pytest.mark.parametrize(
    "commands,expected",
    [
        ("", (None, None)),
        ("      sci\n", (True, None)),
        ("      no sci\n", (False, None)),
        ("      traffic unprotected allow\n", (None, True)),
        ("      no traffic unprotected allow\n", (None, False)),
        (
            "      no traffic unprotected allow\n      sci\n",
            (True, False),
        ),
        (
            "      no sci\n      traffic unprotected allow\n",
            (False, True),
        ),
    ],
)
def test_mka_sci_and_unprotected_traffic_flags_round_trip_in_optional_order(commands, expected):
    source = MKA.replace("interface Ethernet10", commands + "interface Ethernet10")
    template = parse_template(MKA_ID, source)
    assert (template.sci, template.traffic_unprotected_allow) == expected
    assert render_template(template) == source
    assert parse_template(MKA_ID, render_template(template)) == template
    if expected[1] is True:
        assert "eos-macsec-unprotected-traffic-allowed" in template.review_reasons
    else:
        assert "eos-macsec-unprotected-traffic-allowed" not in template.review_reasons


@pytest.mark.parametrize(
    "commands",
    [
        "      sci\n      no sci\n",
        "      no sci\n      sci\n",
        "      traffic unprotected allow\n      no traffic unprotected allow\n",
        "      no traffic unprotected allow\n      traffic unprotected allow\n",
    ],
)
def test_mka_rejects_duplicate_or_contradictory_sci_and_unprotected_flags(commands):
    with pytest.raises(ConfigError):
        parse_template(
            MKA_ID, MKA.replace("interface Ethernet10", commands + "interface Ethernet10")
        )


@pytest.mark.parametrize("field", ["sci", "traffic_unprotected_allow"])
@pytest.mark.parametrize("value", [0, 1, "yes", "secret-value"])
def test_mka_rejects_invalid_typed_sci_and_traffic_flags_without_echo(field, value):
    template = parse_template(MKA_ID, MKA)
    with pytest.raises(ConfigError) as error:
        render_template(replace(template, **{field: value}))
    assert "secret-value" not in str(error.value)


def test_static_sak_rejects_mka_sci_and_unprotected_traffic_commands():
    for command in ("sci", "no sci", "traffic unprotected allow", "no traffic unprotected allow"):
        native = STATIC.replace("interface Ethernet10", f"      {command}\ninterface Ethernet10")
        with pytest.raises(ConfigError):
            parse_template(STATIC_ID, native)
    template = parse_template(STATIC_ID, STATIC)
    with pytest.raises(ConfigError):
        render_template(replace(template, sci=True))
