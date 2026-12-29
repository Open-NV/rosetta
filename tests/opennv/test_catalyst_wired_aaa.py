import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.aaa_servers import from_data, render


def aaa(profile, native):
    return parse(profile, native)["opennv-rosetta:device"]["aaa-servers"]


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_default_wired_aaa_lists_parse_render_and_reparse(profile):
    native = (
        "aaa new-model\n"
        "aaa authentication dot1x default group radius\n"
        "aaa authorization network default group radius\n"
        "aaa accounting dot1x default start-stop group radius\n"
    )
    model = aaa(profile, native)
    assert model["enabled"] is True
    assert model["method-list"] == [
        {
            "profile": profile,
            "kind": "authentication-dot1x",
            "name": "default",
            "method": ["group radius"],
        },
        {
            "profile": profile,
            "kind": "authorization-network",
            "name": "default",
            "method": ["group radius"],
        },
        {
            "profile": profile,
            "kind": "accounting-dot1x",
            "name": "default",
            "method": ["group radius"],
            "accounting-mode": "start-stop",
        },
    ]
    rendered = translate(profile, parse(profile, native))
    for line in native.splitlines():
        assert line in rendered
    assert parse(profile, rendered) == parse(profile, native)


def test_accounting_broadcast_is_distinct_and_round_trips():
    native = "aaa new-model\naaa accounting dot1x default start-stop broadcast group radius\n"
    row = aaa("iosxe", native)["method-list"][0]
    assert row == {
        "profile": "iosxe",
        "kind": "accounting-dot1x",
        "name": "default",
        "method": ["group radius"],
        "accounting-mode": "start-stop",
        "broadcast": True,
    }
    assert "aaa accounting dot1x default start-stop broadcast group radius" in translate(
        "iosxe", parse("iosxe", native)
    )


def test_ios_limits_authentication_and_authorization_to_default_builtin_radius():
    for native in (
        "aaa new-model\naaa authentication dot1x EDGE group radius\n",
        "aaa new-model\naaa authentication dot1x default group EDGE-RADIUS\n",
        "aaa new-model\naaa authorization network EDGE group radius\n",
        "aaa new-model\naaa authorization network default group EDGE-RADIUS\n",
    ):
        with pytest.raises(ConfigError):
            parse("ios", native)


def test_iosxe_named_auth_and_authorization_lists_require_named_radius_group():
    definitions = (
        "aaa new-model\n"
        "radius server RAD1\n"
        " address ipv4 192.0.2.1\n"
        "aaa group server radius EDGE-RADIUS\n"
        " server name RAD1\n"
    )
    native = definitions + (
        "aaa authentication dot1x WIRED-AUTH group EDGE-RADIUS\n"
        "aaa authorization network WIRED-AUTHZ group EDGE-RADIUS\n"
    )
    model = aaa("iosxe", native)
    assert model["method-list"][-2:] == [
        {
            "profile": "iosxe",
            "kind": "authentication-dot1x",
            "name": "WIRED-AUTH",
            "method": ["group EDGE-RADIUS"],
        },
        {
            "profile": "iosxe",
            "kind": "authorization-network",
            "name": "WIRED-AUTHZ",
            "method": ["group EDGE-RADIUS"],
        },
    ]
    rendered = translate("iosxe", parse("iosxe", native))
    assert "aaa authentication dot1x WIRED-AUTH group EDGE-RADIUS" in rendered
    assert "aaa authorization network WIRED-AUTHZ group EDGE-RADIUS" in rendered
    assert parse("iosxe", rendered) == parse("iosxe", native)


def test_accounting_allows_named_group_order_and_multiple_groups_on_both_profiles():
    for profile in ("ios", "iosxe"):
        native = (
            "aaa new-model\n"
            "radius server RAD1\n address ipv4 192.0.2.1\n"
            "radius server RAD2\n address ipv4 192.0.2.2\n"
            "aaa group server radius FIRST\n server name RAD1\n"
            "aaa group server radius SECOND\n server name RAD2\n"
            "aaa accounting dot1x DOT1X-ACCT start-stop group FIRST group radius group SECOND\n"
        )
        row = aaa(profile, native)["method-list"][-1]
        assert row["kind"] == "accounting-dot1x"
        assert row["name"] == "DOT1X-ACCT"
        assert row["method"] == ["group FIRST", "group radius", "group SECOND"]
        assert row["accounting-mode"] == "start-stop"
        assert parse(profile, translate(profile, parse(profile, native))) == parse(profile, native)


@pytest.mark.parametrize(
    ("native", "expected_reference"),
    [
        ("aaa authentication dot1x default group radius\n", "aaa-new-model"),
        ("aaa authorization network default group radius\n", "aaa-new-model"),
        ("aaa accounting dot1x default start-stop group radius\n", "aaa-new-model"),
        (
            "aaa new-model\naaa authentication dot1x default group radius\n",
            "aaa-radius-servers",
        ),
    ],
)
def test_missing_activation_or_radius_reference_is_reported(native, expected_reference):
    profile = "iosxe"
    report = check_device(profile, native, readback=native)
    assert "aaa-access-review-required" in report.candidate.issues
    codes = {item.code for item in report.candidate.unresolved}
    assert expected_reference in codes


def test_named_group_must_be_declared_with_a_member_and_cannot_use_tacacs():
    with pytest.raises(ConfigError):
        parse("iosxe", "aaa new-model\naaa authentication dot1x EDGE group MISSING\n")
    with pytest.raises(ConfigError):
        parse("iosxe", "aaa new-model\naaa authentication dot1x EDGE group RADIUS-GROUP\n")
    with pytest.raises(ConfigError):
        parse("iosxe", "aaa new-model\naaa authentication dot1x EDGE group tacacs+\n")
    with pytest.raises(ConfigError):
        parse("iosxe", "aaa new-model\naaa accounting dot1x EDGE start-stop group tacacs+\n")


@pytest.mark.parametrize(
    "native",
    [
        "aaa accounting dot1x default group radius\n",
        "aaa accounting dot1x default start-stop local\n",
        "aaa accounting dot1x default start-stop group radius group radius\n",
        "aaa accounting dot1x default start-stop group radius group tacacs+\n",
        "aaa accounting dot1x default start-stop broadcast broadcast group radius\n",
        "aaa accounting dot1x default stop-only group radius\n",
        "aaa accounting dot1x default start-stop group radius extra\n",
    ],
)
def test_malformed_or_unsupported_accounting_forms_fail_closed(native):
    with pytest.raises(ConfigError):
        parse("iosxe", native)


def test_activation_order_duplicates_and_profile_mismatch_are_rejected():
    for profile, native in (
        ("iosxe", "aaa new-model\naaa new-model\n"),
        ("ios", "aaa authentication dot1x default group radius\naaa new-model\n"),
        (
            "iosxe",
            "aaa new-model\naaa authentication dot1x default group radius\n"
            "aaa authentication dot1x default group radius\n",
        ),
        (
            "iosxe",
            "aaa new-model\naaa accounting dot1x A start-stop group radius\n"
            "aaa accounting dot1x A start-stop group radius\n",
        ),
    ):
        with pytest.raises(ConfigError):
            parse(profile, native)
    data = {
        "method_lists": [
            {
                "profile": "ios",
                "kind": "authentication-dot1x",
                "name": "default",
                "methods": ["group radius"],
            },
            {
                "profile": "iosxe",
                "kind": "authorization-network",
                "name": "default",
                "methods": ["group radius"],
            },
        ]
    }
    with pytest.raises(ConfigError):
        render("iosxe", from_data(data))


def test_same_list_methods_keep_order_and_duplicate_methods_are_rejected():
    native = (
        "aaa new-model\n"
        "radius server RAD1\n address ipv4 192.0.2.1\n"
        "aaa group server radius FIRST\n server name RAD1\n"
        "aaa group server radius SECOND\n server name RAD1\n"
        "aaa accounting dot1x EDGE start-stop group SECOND group radius group FIRST\n"
    )
    row = aaa("iosxe", native)["method-list"][-1]
    assert row["method"] == ["group SECOND", "group radius", "group FIRST"]
    duplicate = native.replace("group SECOND group radius group FIRST", "group SECOND group SECOND")
    with pytest.raises(ConfigError):
        parse("iosxe", duplicate)


def test_candidate_validation_checks_accounting_fields_secrets_and_profile():
    base = {
        "enabled": True,
        "server": [],
        "group": [],
        "method-list": [
            {
                "profile": "iosxe",
                "kind": "accounting-dot1x",
                "name": "default",
                "method": ["group radius"],
                "accounting-mode": "start-stop",
            }
        ],
    }
    source = {"opennv-rosetta:device": {"aaa-servers": base}}
    assert parse("iosxe", translate("iosxe", source))
    for invalid in (
        {**base, "method-list": [{**base["method-list"][0], "accounting-mode": "stop-only"}]},
        {**base, "method-list": [{**base["method-list"][0], "secret": "do-not-store"}]},
        {**base, "method-list": [{**base["method-list"][0], "broadcast": "yes"}]},
        {**base, "method-list": [{**base["method-list"][0], "method": ["group radius", "local"]}]},
    ):
        with pytest.raises(ConfigError):
            translate("iosxe", {"opennv-rosetta:device": {"aaa-servers": invalid}})
    with pytest.raises(ConfigError):
        render("ios", from_data({"method_lists": [base["method-list"][0]]}))
