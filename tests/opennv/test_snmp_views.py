from __future__ import annotations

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
)
from opennv_rosetta.native import inspect
from opennv_rosetta.snmp_views import Projection, render, validate


def consume(profile, native):
    projection = Projection(profile)
    for statement in inspect(profile, native).statements:
        projection.consume(statement)
    return projection


@pytest.mark.parametrize(
    "profile,native,expected",
    [
        (
            "ios",
            "snmp-server view LAB-RO system included\n"
            "snmp-server view LAB-RO 1.3.6.1.2.1.2.2 included\n",
            {
                "profile": "ios",
                "view-rule": [
                    {"name": "LAB-RO", "subtree": "system", "action": "include"},
                    {"name": "LAB-RO", "subtree": "1.3.6.1.2.1.2.2", "action": "include"},
                ],
            },
        ),
        (
            "iosxe",
            "snmp-server view ops ifEntry.*.1 included\nsnmp-server view ops 1.3.*.4 excluded\n",
            {
                "profile": "iosxe",
                "view-rule": [
                    {"name": "ops", "subtree": "ifEntry.*.1", "action": "include"},
                    {"name": "ops", "subtree": "1.3.*.4", "action": "exclude"},
                ],
            },
        ),
        (
            "iosxe_sdwan",
            "snmp-server view sdwan 1.3.6.1.4.1.41916 included\n",
            {
                "profile": "iosxe_sdwan",
                "view-rule": [
                    {"name": "sdwan", "subtree": "1.3.6.1.4.1.41916", "action": "include"}
                ],
            },
        ),
        (
            "eos",
            "snmp-server view sys-view system include\n"
            "snmp-server view sys-view system.2 exclude\n",
            {
                "profile": "eos",
                "view-rule": [
                    {"name": "sys-view", "subtree": "system", "action": "include"},
                    {"name": "sys-view", "subtree": "system.2", "action": "exclude"},
                ],
            },
        ),
    ],
)
def test_documented_profile_forms_round_trip_in_order(profile, native, expected):
    projection = consume(profile, native)
    assert projection.data() == expected
    output = render(profile, expected)
    assert consume(profile, output).data() == expected


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", "snmp-server view LAB-RO system included mask ff\n"),
        ("ios", "snmp-server view LAB-RO system\n"),
        ("ios", "snmp-server view LAB-RO system include\n"),
        ("iosxe_sdwan", "snmp-server view LAB-RO system excluded\n"),
        ("eos", "snmp-server view LAB-RO system inclusive\n"),
        ("eos", "snmp-server view LAB-RO ifEntry.*.1 include\n"),
        ("iosxe", "no snmp-server view LAB-RO system included\n"),
        (
            "ios",
            "snmp-server view LAB-RO system included\nsnmp-server view lab-ro SYSTEM excluded\n",
        ),
    ],
)
def test_unsupported_or_ambiguous_native_forms_fail_closed(profile, native):
    with pytest.raises(ConfigError):
        consume(profile, native)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "ios", "view-rule": []},
        {"profile": "nxos", "view-rule": [{"name": "v", "subtree": "system", "action": "include"}]},
        {
            "profile": "ios",
            "view-rule": [{"name": "x bad", "subtree": "system", "action": "include"}],
        },
        {"profile": "ios", "view-rule": [{"name": "v", "subtree": "1.40.1", "action": "include"}]},
        {"profile": "ios", "view-rule": [{"name": "v", "subtree": "1.3.-1", "action": "include"}]},
        {
            "profile": "ios",
            "view-rule": [{"name": "v", "subtree": "1.3.4294967296", "action": "include"}],
        },
        {"profile": "eos", "view-rule": [{"name": "v", "subtree": "1.3.*.4", "action": "include"}]},
        {"profile": "ios", "view-rule": [{"name": "v", "subtree": "system", "action": []}]},
        {
            "profile": "iosxe_sdwan",
            "view-rule": [{"name": "v", "subtree": "system", "action": "exclude"}],
        },
        {
            "profile": "ios",
            "view-rule": [
                {"name": "v", "subtree": "system", "action": "include"},
                {"name": "V", "subtree": "SYSTEM", "action": "exclude"},
            ],
        },
    ],
)
def test_invalid_typed_data_fails_closed(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_render_rejects_profile_rebinding():
    data = {
        "profile": "ios",
        "view-rule": [{"name": "v", "subtree": "system", "action": "include"}],
    }
    with pytest.raises(ConfigError):
        render("eos", data)


def test_renderer_preserves_original_oid_spelling():
    data = {
        "profile": "ios",
        "view-rule": [{"name": "v", "subtree": "system.2", "action": "include"}],
    }
    assert render("ios", data) == "snmp-server view v system.2 included\n"


@pytest.mark.parametrize("profile", ["ios", "iosxe", "iosxe_sdwan", "eos"])
def test_public_view_scope_and_review_survive_metadata(profile):
    action = "include" if profile == "eos" else "included"
    body = (
        f"snmp-server view LAB-RO system {action}\nsnmp-server view LAB-RO 1.3.6.1.2.1.2 {action}\n"
    )
    native = "snmp-server location LAB\n" + body
    model = parse(profile, native)
    assert model[ROOT]["snmp-views"]["view-rule"][0]["action"] == "include"
    rendered = translate(profile, model)
    assert body.replace(" include\n", " included\n") in rendered
    assert parse(profile, rendered) == model
    checked = check_device(profile, native, readback=rendered)
    assert checked.candidate.round_trip and not checked.passed_offline_checks
    assert "snmp-view-access-and-mib-review-required" in checked.candidate.issues
    assert ("sdwan-snmp-view-manager-review-required" in checked.candidate.issues) == (
        profile == "iosxe_sdwan"
    )
    if profile == "iosxe_sdwan":
        assert parse_cli_addon(render_cli_addon(model)) == model
    with pytest.raises(ConfigError):
        merge(parse(profile, body.replace("system", "interfaces")), model)
    assert merge(model, model) == model
    for target in ("ios", "iosxe", "iosxe_sdwan", "eos", "nxos", "iosxr", "sonic", "vyos"):
        if target != profile:
            with pytest.raises(ConfigError):
                translate(target, model)


@pytest.mark.parametrize("profile", ["ios", "iosxe", "iosxe_sdwan"])
def test_wildcard_requires_view_review(profile):
    text = "snmp-server view LAB ifEntry.*.1 included\n"
    result = check_device(profile, text)
    assert result.candidate.round_trip
    assert "snmp-view-wildcard-review-required" in result.candidate.issues


@pytest.mark.parametrize(
    "profile,body",
    [
        ("iosxe_sdwan", "snmp-server view LAB system excluded"),
        ("ios", "snmp-server view LAB system include"),
        ("iosxe", "snmp-server view LAB 1.3.6 excluded ff"),
        ("eos", "snmp-server view LAB system.2 denied"),
        ("eos", "snmp-server view LAB 1.3.*.4 include"),
        ("eos", "interface Ethernet1\n snmp-server view LAB system include"),
        ("ios", "snmp-server view LAB 1.40 included"),
        ("iosxe", "snmp-server view LAB 2.4294967296.0 included"),
        ("ios", "snmp-server view LAB system included\nsnmp-server view LAB system excluded"),
        ("ios", "snmp-server view LAB 1.03.6 included"),
        ("ios", "snmp-server view LAB system included\nno snmp-server view LAB system"),
        ("ios", "snmp-server view LAB ifEntry..1 included"),
    ],
)
def test_bad_view_configuration_is_never_silently_consumed(profile, body):
    with pytest.raises(ConfigError):
        parse(profile, body + "\n")


def test_view_capacity_and_name_bounds():
    name = "A" * 32
    body = "".join(f"snmp-server view {name} 1.3.6.1.4.1.64512.{i} included\n" for i in range(256))
    model = parse("ios", body)
    assert translate("ios", model) == body
    for invalid in (
        body + f"snmp-server view {name} system included\n",
        body.replace(name, name + "B", 1),
    ):
        with pytest.raises(ConfigError):
            parse("ios", invalid)


def test_eos_short_and_readback_actions_select_the_same_key():
    short = "snmp-server view LAB system include\nsnmp-server view LAB system.2 exclude\n"
    long = "snmp-server view LAB system included\nsnmp-server view LAB system.2 excluded\n"
    assert parse("eos", short) == parse("eos", long)
    assert translate("eos", parse("eos", short)) == long
    assert check_device("eos", short, readback=long).comparison == "equivalent-model"
    with pytest.raises(ConfigError):
        parse("eos", short + long)
