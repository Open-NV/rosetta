import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.aaa_servers import from_data, render

CASES = [
    (
        "ios",
        "aaa new-model\naaa authentication login LAB-LOGIN group tacacs+ local\n",
        "aaa authentication login LAB-LOGIN group tacacs+ local",
    ),
    (
        "iosxe",
        "aaa new-model\naaa authorization exec LAB-EXEC group tacacs+ local\n",
        "aaa authorization exec LAB-EXEC group tacacs+ local",
    ),
    (
        "iosxe_sdwan",
        "aaa authentication login default group radius local\n",
        "aaa authentication login default group radius local",
    ),
    (
        "iosxr",
        "aaa authentication login default group radius local\n"
        "aaa authorization exec default local\n",
        "aaa authentication login default group radius local",
    ),
    (
        "nxos",
        "tacacs-server host 192.0.2.5\naaa authentication login default group LAB-TAC\n"
        "aaa group server tacacs+ LAB-TAC\n server 192.0.2.5\n",
        "aaa authentication login default group LAB-TAC",
    ),
    (
        "eos",
        "aaa authentication login default group tacacs+ local\n",
        "aaa authentication login default group tacacs+ local",
    ),
]

RESEARCH_CASES = [
    ("ios", "ios-aaa-named-local-method-list"),
    ("iosxe", "iosxe-aaa-local-login-list"),
    ("iosxe", "iosxe-aaa-exec-authorization-list"),
    ("iosxe_sdwan", "iosxe-sdwan-aaa-named-local-login-list"),
    ("iosxe_sdwan", "iosxe-sdwan-aaa-radius-fallback-list"),
    ("iosxr", "iosxr-aaa-method-list-radius-fallback"),
    ("eos", "eos-aaa-local-fallback"),
]


@pytest.mark.parametrize("profile,native,expected_line", CASES)
def test_supported_method_lists_parse_render_reparse(profile, native, expected_line):
    candidate = parse(profile, native)
    rendered = translate(profile, candidate)
    assert expected_line in rendered
    assert parse(profile, rendered) == candidate


@pytest.mark.parametrize("profile,case_id", RESEARCH_CASES)
def test_existing_research_method_list_examples_are_projectable(profile, case_id):
    root = Path(__file__).parents[2] / "fixtures" / "research" / f"{profile}.json"
    case = next(row for row in json.loads(root.read_text()) if row["id"] == case_id)
    candidate = parse(profile, case["native"])
    assert parse(profile, translate(profile, candidate)) == candidate


def test_method_order_is_kept_as_an_ordered_typed_list():
    candidate = parse("iosxe", "aaa authentication login LAB group tacacs+ group radius local\n")
    methods = candidate["opennv-rosetta:device"]["aaa-servers"]["method-list"][0]["method"]
    assert methods == ["group tacacs+", "group radius", "local"]


def test_custom_group_must_be_defined_but_global_radius_is_supported():
    with pytest.raises(ConfigError):
        parse("iosxe", "aaa authentication login LAB group MISSING local\n")
    candidate = parse("iosxe", "aaa authentication login LAB group radius local\n")
    assert parse("iosxe", translate("iosxe", candidate)) == candidate


@pytest.mark.parametrize(
    "native",
    [
        "aaa authentication login default none\n",
        "aaa authentication login default group radius none\n",
        "aaa accounting exec default start-stop group tacacs+\n",
        "aaa authentication login default local\naaa authentication login default group radius\n",
        "aaa authentication login default group radius local local\n",
        "aaa authentication login default group radius group tacacs+ local group LAB group OTHER\n",
    ],
)
def test_unsupported_or_ambiguous_method_forms_fail_closed(native):
    with pytest.raises(ConfigError):
        parse("iosxe", native)


def test_line_binding_and_command_authorization_are_outside_subset():
    with pytest.raises(ConfigError):
        parse("iosxe", "line vty 0 4\n login authentication LAB\n")
    with pytest.raises(ConfigError):
        parse("iosxe", "aaa authorization commands 15 LAB group tacacs+\n")


def test_activation_and_method_list_profile_are_preserved_and_validated():
    candidate = parse("ios", "aaa new-model\n")
    rendered = translate("ios", candidate)
    assert rendered == "aaa new-model\n"
    with pytest.raises(ConfigError):
        render("eos", from_data({"enabled": True}))
    with pytest.raises(ConfigError):
        render(
            "eos",
            from_data(
                {
                    "method_lists": [
                        {
                            "profile": "ios",
                            "kind": "authentication-login",
                            "name": "LAB",
                            "methods": ["local"],
                        }
                    ]
                }
            ),
        )


def test_candidate_rejects_unknown_method_list_fields_and_values():
    base = {
        "server": [],
        "group": [],
        "method-list": [
            {
                "profile": "eos",
                "kind": "authentication-login",
                "name": "default",
                "method": ["local"],
            }
        ],
    }
    assert parse("eos", translate("eos", {"opennv-rosetta:device": {"aaa-servers": base}}))
    bad = {**base, "method-list": [{**base["method-list"][0], "secret": "not-used"}]}
    with pytest.raises(ConfigError):
        translate("eos", {"opennv-rosetta:device": {"aaa-servers": bad}})


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_fragment_never_adds_aaa_activation_or_changes_login_order(profile):
    from opennv_rosetta import check_device

    native = "aaa authentication login default group radius group tacacs+ local\n"
    assert translate(profile, parse(profile, native)) == native
    ordered = "aaa new-model\n" + native
    assert translate(profile, parse(profile, ordered)) == ordered
    for source in (ordered, native):
        report = check_device(profile, source, readback=source)
        assert report.comparison == "identical" and not report.passed_offline_checks
        assert report.candidate.issues == ("aaa-access-review-required",)
    alternate = native.replace("group radius group tacacs+", "group tacacs+ group radius")
    assert check_device(profile, native, readback=alternate).comparison == "different"
    assert check_device(profile, ordered, readback=native).comparison == "different"


@pytest.mark.parametrize(
    "profile,source",
    [
        ("iosxe", "aaa new-model\naaa new-model"),
        ("ios", "aaa authentication login LAB local\naaa new-model"),
        ("ios", "interface Vlan1\n aaa authentication login LAB local"),
        ("nxos", "aaa authentication login default group radius local"),
        ("nxos", "aaa authentication login console group radius group tacacs+"),
        ("eos", "aaa authorization exec LAB group radius"),
        ("iosxr", "aaa new-model"),
    ],
)
def test_incorrect_method_scope_or_activation_fails(profile, source):
    with pytest.raises(ConfigError):
        parse(profile, source)


def test_vanishing_activation_is_rejected():
    candidate = parse("iosxe", "aaa new-model\n")
    candidate["opennv-rosetta:device"]["aaa-servers"]["enabled"] = False
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)


@pytest.mark.parametrize(
    "campaign,case_id",
    [
        ("sonic-services-37", "sonic-aaa-auth-order"),
        ("sonic-research-21", "sonic-local-auth-order"),
    ],
)
def test_sonic_login_method_order_replays_vs_readback(campaign, case_id):
    path = (
        Path(__file__).parents[2]
        / "fixtures/captures/sonic/campaigns"
        / campaign
        / f"{case_id}.json"
    )
    captured = json.loads(path.read_text())
    assert captured["status"] == "passed"
    native = captured["sanitized_readback_config"]
    candidate = parse("sonic", json.dumps(native))
    method = candidate["opennv-rosetta:device"]["aaa-servers"]["method-list"][0]
    assert method["method"] == native["AAA"]["authentication"]["login"].split(",")
    assert json.loads(translate("sonic", candidate)) == native == captured["expected_config"]


@pytest.mark.parametrize("login", ["radius,local", "local", "default", "ldap,radius,local"])
def test_sonic_login_with_other_rows(login):
    source = {
        "AAA": {"authentication": {"login": login}},
        "RADIUS_SERVER": {"192.0.2.1": {"priority": "1"}},
    }
    m = parse("sonic", json.dumps(source))
    assert json.loads(translate("sonic", m)) == source
    with pytest.raises(ConfigError):
        translate("eos", m)


@pytest.mark.parametrize(
    "row",
    [
        {"login": "tacacs+,local"},
        {"login": "radius, local"},
        {"login": "default,local"},
        {"login": "local,local"},
        {"login": ["radius", "local"]},
        {"login": "radius", "fallback": "True"},
        {"login": "local", "passkey": "rejected"},
        {"login": "group radius"},
        {"login": ""},
    ],
)
def test_sonic_login_rejects_unknown_or_incomplete_settings(row):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"AAA": {"authentication": row}}))


def test_builtin_groups_and_activation_are_external_dependencies():
    from opennv_rosetta.references import check_references

    model = parse("iosxe", "aaa authentication login LAB group radius group tacacs+ local")
    assert {i.code for i in check_references(model)} == {
        "aaa-new-model",
        "aaa-radius-servers",
        "aaa-tacacs-servers",
    }
    present = parse(
        "iosxe",
        "aaa new-model\nradius server RAD\n address ipv4 192.0.2.3\n!\naaa authentication login LAB group radius local",
    )
    assert not check_references(present)
