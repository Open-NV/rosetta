"""Privilege-specific authorization and destination-aware accounting contract."""

from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import (
    ROOT,
    ConfigError,
    check_device,
    merge,
    parse,
    parse_cli_addon,
    render_cli_addon,
    translate,
    validate,
)
from opennv_rosetta.aaa_servers import from_candidate, from_data

MANAGED = "iosxe_sdwan"
IOS = ("ios", "iosxe", MANAGED)
CMD = "command-method-list"
POLICY = "aaa accounting commands 15 default start-stop group tacacs+\n"


def exercise(profile, text):
    model = parse(profile, text)
    rendered = translate(profile, model)
    assert parse(profile, rendered) == model
    if profile == MANAGED and "aaa group server" not in text:
        assert parse_cli_addon(render_cli_addon(model)) == model
    report = check_device(profile, text, readback=rendered)
    assert report.candidate.round_trip
    assert "aaa-access-review-required" in report.candidate.issues
    assert not report.passed_offline_checks
    return model[ROOT]["aaa-servers"], report.candidate


@pytest.mark.parametrize("profile", IOS)
@pytest.mark.parametrize("level", range(16))
def test_level_is_a_key_in_both_command_directions(profile, level):
    lines = [
        f"aaa authorization commands {level} default group tacacs+ local",
        f"aaa accounting commands {level} default stop-only group radius",
    ]
    aaa, report = exercise(profile, "\n".join(lines) + "\n")
    assert "method-list" not in aaa
    assert [(r["kind"], r["privilege-level"]) for r in aaa[CMD]] == [
        ("authorization-commands", level),
        ("accounting-commands", level),
    ]
    assert "aaa-command-privilege-and-bindings-review-required" in report.issues
    assert "aaa-accounting-delivery-review-required" in report.issues
    assert ("aaa-sdwan-manager-preview-review-required" in report.issues) == (profile == MANAGED)
    assert {r.code for r in report.unresolved} == (
        {"aaa-radius-servers", "aaa-tacacs-servers"}
        | (set() if profile == MANAGED else {"aaa-new-model"})
    )


@pytest.mark.parametrize("profile", IOS)
@pytest.mark.parametrize("scope", ["exec", "connection", "network", "system", "commands 0"])
@pytest.mark.parametrize("mode", ["start-stop", "stop-only"])
def test_group_order_and_default_keyword(profile, scope, mode):
    default = "" if profile == MANAGED else "default "
    text = f"aaa accounting {scope} {default}{mode} group radius group tacacs+\n"
    aaa, report = exercise(profile, text)
    row = aaa[CMD if "commands" in scope else "method-list"][0]
    assert row["method"] == ["group radius", "group tacacs+"]
    assert row["name"] == "default" and row["accounting-mode"] == mode
    assert ("implicit-default" in row) == (profile == MANAGED)
    assert "aaa-accounting-broadcast-review-required" not in report.issues
    assert translate(profile, parse(profile, text)) == text


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize("scope", ["exec", "network", "connection", "commands 15", "system"])
def test_explicitly_disabled_accounting_is_distinct_from_missing(profile, scope):
    text = f"aaa new-model\naaa accounting {scope} default none\n"
    aaa, report = exercise(profile, text)
    assert not report.unresolved
    assert "aaa-accounting-disabled-review-required" in report.issues
    assert "aaa-accounting-delivery-review-required" not in report.issues
    row = aaa[CMD if "commands" in scope else "method-list"][0]
    assert row["accounting-mode"] == "none" and "method" not in row
    assert translate(profile, parse(profile, text)) == text


@pytest.mark.parametrize("profile", IOS)
def test_allow_without_command_authorization_requires_manual_review(profile):
    _, report = exercise(profile, "aaa authorization commands 1 LAB group tacacs+ none\n")
    assert "aaa-command-authorization-fallback-review-required" in report.issues


def test_lab_plan_preserves_every_command_and_separate_list_identity():
    text = (Path(__file__).parents[2] / "lab/c8000v/accounting.cfg").read_text()
    aaa, report = exercise("iosxe", text)
    assert len(aaa[CMD]) == 9 and len(aaa["method-list"]) == 9
    assert [r["privilege-level"] for r in aaa[CMD]] == [0, 1, 5, 15, 0, 1, 5, 15, 15]
    assert {r.code for r in report.unresolved} == {"aaa-radius-servers", "aaa-tacacs-servers"}
    assert {
        "aaa-accounting-broadcast-review-required",
        "aaa-command-authorization-fallback-review-required",
    } <= set(report.issues)
    rendered = translate("iosxe", parse("iosxe", text))
    assert sorted(rendered.splitlines()) == sorted(text.splitlines())
    assert from_data(from_candidate(aaa).data()).candidate() == aaa


def test_named_group_resolves_once_and_no_servers_are_synthesized():
    text = (
        "aaa new-model\naaa group server tacacs+ OPS\n server 192.0.2.30\n!\n"
        "aaa authorization commands 15 ADMIN group OPS local\n"
        "aaa accounting exec ADMIN stop-only group OPS\n"
    )
    aaa, report = exercise("ios", text)
    assert not report.unresolved
    assert aaa[CMD][0]["method"] == ["group OPS", "local"]
    with pytest.raises(ConfigError):
        parse("ios", text.replace("tacacs+", "radius"))


def test_managed_broadcast_logger_keeps_both_groups_and_keyword_position():
    text = POLICY.rstrip() + " broadcast logger group radius\n"
    aaa, report = exercise(MANAGED, text)
    row = aaa[CMD][0]
    assert row["broadcast-logger"] is True and "broadcast" not in row
    assert row["method"] == ["group tacacs+", "group radius"]
    assert translate(MANAGED, parse(MANAGED, text)) == text
    assert "aaa-accounting-broadcast-review-required" in report.issues


@pytest.mark.parametrize("profile", ("iosxr", "nxos", "eos", "sonic", "vyos"))
def test_unsupported_profiles_do_not_inherit_ios_command_policy(profile):
    with pytest.raises(ConfigError):
        parse(profile, POLICY)
    with pytest.raises(ConfigError):
        translate(profile, parse("ios", POLICY))


@pytest.mark.parametrize("profile", IOS)
@pytest.mark.parametrize(
    "body",
    [
        "authorization commands 016 default local",
        "authorization commands -1 default local",
        "authorization commands 01 default local",
        "authorization commands ١ default local",
        "authorization commands 16 default group tacacs+",
        "authorization commands 1 local",
        "authorization commands 1 default none group tacacs+",
        "authorization commands 1 default local group radius",
        "authorization commands 1 default group radius",
        "authorization commands 1 default group ABSENT",
        "authorization commands 1 default group tacacs+ local none",
        "authorization commands 1 default if-authenticated local",
        "accounting exec default start-stop group radius group radius",
        "accounting exec default stop-only group",
        "accounting exec default none group radius",
        "accounting exec default start-stop local",
        "accounting connection default start-stop group tacacs+ key dummy",
        "accounting commands 15 default start-stop broadcast",
        "accounting commands 5 default stop-only group tacacs+ broadcast logger group radius",
        "accounting commands 5 default start-stop group tacacs+ broadcast logger",
        "accounting system LAB start-stop group radius",
        "accounting network default stop-only none",
        "accounting dot1x default stop-only group radius",
        "accounting dot1x default none",
        "authentication login default none",
    ],
)
def test_invalid_methods_and_privileges(profile, body):
    with pytest.raises(ConfigError):
        parse(profile, "aaa " + body + "\n")


@pytest.mark.parametrize(
    "text",
    [
        "aaa new-model\n" + POLICY,
        POLICY.replace("default", "OPS"),
        POLICY.replace("start-stop", "start-stop broadcast"),
        POLICY + "aaa accounting commands 15 stop-only group radius\n",
        "aaa accounting exec default none\n",
        "aaa authorization commands 15 default group tacacs+ if-authenticated\n",
        "interface GigabitEthernet1\n " + POLICY,
    ],
)
def test_managed_mode_cannot_imply_unqualified_options_or_duplicate_defaults(text):
    with pytest.raises(ConfigError):
        parse(MANAGED, text)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_autonomous_mode_rejects_managed_syntax_and_partial_overlay(profile):
    original = parse(profile, POLICY)
    with pytest.raises(ConfigError):
        parse(profile, POLICY.replace(" default", ""))
    with pytest.raises(ConfigError):
        parse(profile, POLICY.rstrip() + " broadcast logger group radius\n")
    with pytest.raises(ConfigError):
        merge(parse(profile, POLICY.replace("15", "5")), original)
    assert merge(original, original) == original


@pytest.mark.parametrize(
    "updates",
    [
        {"privilege-level": False},
        {"privilege-level": 16},
        {"privilege-level": None},
        {"privilege-level": "15"},
        {"kind": "accounting-exec"},
        {"kind": "accounting-dot1x"},
        {"accounting-mode": None},
        {"accounting-mode": "none"},
        {"broadcast": 1},
        {"broadcast": False},
        {"implicit-default": True},
        {"broadcast-logger": True},
        {"method": ["local"]},
        {"method": []},
        {"profile": "eos"},
        {"key": "dummy"},
    ],
)
def test_injected_command_fields_fail_direct_and_public_validation(updates):
    model = deepcopy(parse("iosxe", POLICY))
    aaa = model[ROOT]["aaa-servers"]
    aaa[CMD][0].update(updates)
    with pytest.raises(ConfigError):
        from_candidate(aaa)
    with pytest.raises(ConfigError):
        validate(model)
    with pytest.raises(ConfigError):
        translate("iosxe", model)


def test_command_rows_cannot_escape_the_privilege_key():
    model = parse("ios", POLICY)
    aaa = model[ROOT]["aaa-servers"]
    aaa["method-list"] = aaa.pop(CMD)
    aaa["method-list"][0].pop("privilege-level")
    with pytest.raises(ConfigError):
        from_candidate(aaa)
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize("profile", IOS)
def test_accounting_reviews_follow_the_actual_event_and_transport(profile):
    for command, reviewed in [
        ("commands 15 default start-stop group radius", True),
        ("commands 15 default stop-only group tacacs+ group radius", True),
        ("commands 15 default stop-only group tacacs+", False),
        ("exec default start-stop group radius", False),
        ("system default stop-only group radius", False),
    ]:
        report = check_device(profile, "aaa accounting " + command + "\n").candidate
        assert report.round_trip
        assert (
            "aaa-command-accounting-radius-support-review-required" in report.issues
        ) == reviewed
        assert (
            "aaa-system-accounting-startup-review-required" in report.issues
        ) == command.startswith("system ")


def test_locally_defined_radius_group_is_still_a_command_accounting_dependency():
    native = "aaa new-model\nradius server LAB-A\n address ipv4 192.0.2.31 auth-port 1812 acct-port 1813\n!\naaa group server radius RAD\n server name LAB-A\n!\naaa accounting commands 15 ADMIN start-stop group RAD\n"
    report = check_device("ios", native).candidate
    assert report.round_trip
    assert "aaa-command-accounting-radius-support-review-required" in report.issues
