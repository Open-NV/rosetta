import copy

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.dot1x import consume, lines

PORT = "GigabitEthernet1/0/10"


def native(profile, commands):
    return (
        "dot1x system-auth-control\ninterface " + PORT + "\n"
        " switchport mode access\n switchport access vlan 10\n"
        " authentication port-control auto\n dot1x pae authenticator\n"
        + "\n".join(" " + command for command in commands)
        + "\n"
    )


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_event_combinations_round_trip_and_separate_retry_count(profile):
    commands = [
        "authentication event fail retry 2 action next-method",
        "authentication event no-response action authorize vlan 20",
        "authentication event server dead action authorize vlan 30",
        "authentication event server dead action authorize voice",
        "authentication event server alive action reinitialize",
        "authentication violation restrict",
    ]
    candidate = parse(profile, native(profile, commands))
    rendered = translate(profile, candidate)
    assert all(command in rendered for command in commands)
    assert parse(profile, rendered) == candidate

    separate = parse(
        profile,
        native(
            profile,
            [
                "authentication event fail action authorize vlan 20",
                "authentication event fail retry 3",
            ],
        ),
    )
    assert "authentication event fail action authorize vlan 20" in translate(profile, separate)
    assert "authentication event fail retry 3" in translate(profile, separate)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_voice_and_server_dead_data_policy(profile):
    candidate = parse(
        profile,
        native(
            profile,
            [
                "authentication host-mode multi-auth",
                "authentication event server dead action authorize voice",
                "switchport voice vlan 40",
            ],
        ),
    )
    rendered = translate(profile, candidate)
    assert "authentication event server dead action authorize voice" in rendered
    assert "switchport voice vlan 40" in rendered


def test_voice_name_is_iosxe_only_and_access_port_required():
    assert "switchport voice vlan name VOICE" in translate(
        "iosxe", parse("iosxe", native("iosxe", ["switchport voice vlan name VOICE"]))
    )
    with pytest.raises(ConfigError):
        parse("ios", native("ios", ["switchport voice vlan name VOICE"]))
    with pytest.raises(ConfigError):
        parse("iosxe", native("iosxe", ["switchport mode trunk", "switchport voice vlan 40"]))


def test_soft_missing_vlan_references_are_reported():
    result = check_device(
        "iosxe",
        native(
            "iosxe",
            [
                "authentication event no-response action authorize vlan 20",
                "authentication event server dead action authorize vlan 30",
            ],
        ),
    ).candidate
    assert {item.code for item in result.unresolved} >= {
        "dot1x-guest-vlan",
        "dot1x-critical-vlan",
        "dot1x-default-authentication",
    }


@pytest.mark.parametrize(
    "command",
    [
        "authentication event fail action next-method",
        "authentication event fail retry 1 action authorize vlan 22",
        "authentication event no-response action authorize vlan 23",
        "authentication event server dead action reinitialize vlan 24",
        "authentication violation shutdown",
    ],
)
def test_event_commands_consume_and_render(command):
    config = {"dot1x": {"profile": "iosxe", "port-control": "auto", "pae": "authenticator"}}
    assert consume("iosxe", PORT, command, config)
    assert command in lines("iosxe", PORT, config)


@pytest.mark.parametrize(
    "commands",
    [
        [
            "authentication event fail action next-method",
            "authentication event fail action authorize vlan 20",
        ],
        ["authentication violation protect", "authentication violation restrict"],
        ["authentication event fail retry 1", "authentication event fail retry 2"],
    ],
)
def test_duplicate_or_conflicting_commands_rejected(commands):
    with pytest.raises(ConfigError):
        parse("iosxe", native("iosxe", commands))


def test_profile_isolation_and_tampered_model_validation():
    config = {"dot1x": {"profile": "ios", "port-control": "auto", "pae": "authenticator"}}
    with pytest.raises(ConfigError):
        consume("iosxe", PORT, "authentication event fail action next-method", config)
    candidate = parse("iosxe", native("iosxe", ["authentication event fail action next-method"]))
    altered = copy.deepcopy(candidate)
    # Keep the candidate well shaped while changing the stored profile.
    device = altered["opennv-rosetta:device"]
    device["interfaces"]["interface"][0]["config"]["dot1x"]["profile"] = "ios"
    with pytest.raises(ConfigError):
        translate("iosxe", altered)


def test_webauth_must_be_last_in_order_and_priority():
    for command in ("authentication order webauth mab", "authentication priority webauth dot1x"):
        with pytest.raises(ConfigError):
            parse("iosxe", native("iosxe", [command]))
    candidate = parse("iosxe", native("iosxe", ["mab", "authentication order dot1x mab webauth"]))
    assert "authentication order dot1x mab webauth" in translate("iosxe", candidate)


@pytest.mark.parametrize("host", ["single-host", "multi-host", "multi-auth", "multi-domain"])
def test_inactive_critical_voice_setting_is_visible_even_with_identical_readback(host):
    txt = "vlan 40\n name PHONE\n!\n" + native(
        "iosxe",
        [
            "switchport voice vlan name PHONE",
            "authentication host-mode " + host,
            "authentication event server dead action authorize voice",
            "authentication event server alive action reinitialize",
        ],
    )
    report = check_device("iosxe", txt, readback=txt)
    assert not report.passed_offline_checks
    assert ("dot1x-critical-voice-host-mode-review-required" in report.candidate.issues) is (
        host in {"single-host", "multi-host"}
    )
    assert "dot1x-server-outage-admission-review-required" in report.candidate.issues
    assert not any("voice" in r.code for r in report.candidate.unresolved)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "reset,positive",
    [
        ("event fail", "event fail action next-method"),
        ("event no-response", "event no-response action authorize vlan 12"),
        ("event server dead", "event server dead action authorize voice"),
        ("event server alive", "event server alive action reinitialize"),
        ("violation", "violation shutdown"),
        ("violation replace", "violation restrict"),
    ],
)
def test_resets_keep_their_scope_and_do_not_silently_replace_actions(profile, reset, positive):
    txt = native(profile, ["no authentication " + reset])
    assert "no authentication " + reset + "\n" in translate(profile, parse(profile, txt))
    assert (
        "catalyst-access-default-reset-review-required"
        in check_device(profile, txt).candidate.issues
    )
    with pytest.raises(ConfigError):
        parse(profile, txt + " authentication " + positive + "\n")


@pytest.mark.parametrize(
    "commands",
    [
        ["authentication event fail retry 6 action next-method"],
        [
            "authentication event fail retry 5 action next-method",
            "authentication event fail retry 0",
        ],
        ["authentication event fail action authorize vlan 4095"],
        ["authentication event no-response action authorize vlan 0"],
        ["authentication event server dead action authorize vlan 4095"],
        [
            "authentication event server dead action authorize voice",
            "switchport voice vlan untagged",
        ],
        [
            "authentication event fail action authorize vlan 70",
            "authentication host-mode multi-auth",
        ],
        ["authentication event fail action authorize vlan 70", "switchport voice vlan 70"],
        ["authentication event server alive action authorize vlan 50"],
        ["authentication event no-response action next-method"],
        ["authentication event fail action next-method", "switchport mode trunk"],
    ],
)
def test_invalid_event_and_port_combinations(commands):
    with pytest.raises(ConfigError):
        parse("iosxe", native("iosxe", commands))


def test_named_phone_vlan_cannot_be_the_guest_network_on_another_port():
    text = "vlan 90\n name PHONES\n!\n" + native(
        "iosxe", ["authentication event no-response action authorize vlan 90"]
    )
    text += "!\ninterface GigabitEthernet1/0/20\n switchport mode access\n switchport voice vlan name PHONES\n"
    with pytest.raises(ConfigError):
        parse("iosxe", text)


def test_switch_family_specific_reinitialize_and_web_portal_review():
    text = native(
        "iosxe",
        [
            "authentication event server dead action reinitialize",
            "authentication order dot1x webauth",
        ],
    )
    assert (
        "dot1x-webauth-portal-and-policy-review-required"
        in check_device("iosxe", text).candidate.issues
    )
    assert parse("iosxe", translate("iosxe", parse("iosxe", text))) == parse("iosxe", text)
    with pytest.raises(ConfigError):
        parse("ios", text)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_documented_voice_port_matches_complete_aaa_fixture(profile):
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    fixtures = json.loads((root / "fixtures/research" / (profile + ".json")).read_text())
    sample = next(r["native"] for r in fixtures if r["id"] == profile + "-campus-critical-phone")
    port = (root / "docs/dot1x.md").read_text().split("```text\n", 1)[1].split("```", 1)[0]
    assert sample.endswith(port)
    check = check_device(profile, sample, readback=translate(profile, parse(profile, sample)))
    assert not check.candidate.unresolved
    assert "dot1x-server-outage-admission-review-required" in check.candidate.issues
    assert not check.passed_offline_checks
