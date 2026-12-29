import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate
from opennv_rosetta.device_check import check_device

EDGE = "iosxe_sdwan"


def wan(config):
    return parse(EDGE, config)[ROOT]["sd-wan"]


@pytest.mark.parametrize(
    "config,expected",
    [
        (
            "bfd app-route multiplier 6\nbfd app-route poll-interval 4294967295",
            {"multiplier": 6, "poll-interval": 4294967295},
        ),
        (
            "bfd\n app-route\n  poll-interval 1\n  multiplier 1",
            {"multiplier": 1, "poll-interval": 1},
        ),
    ],
)
def test_standard_app_route_accepts_global_inline_and_nested_forms(config, expected):
    assert wan(config)["bfd-app-route"] == expected


def test_enhanced_app_route_and_dampening_round_trip_as_separate_controls():
    config = """bfd enhanced-app-route enable
bfd enhanced-app-route pfr-poll-interval 4294967295
bfd enhanced-app-route pfr-multiplier 4294967295
bfd enhanced-app-route ignore-local-loss
bfd sla-dampening enable
bfd sla-dampening multiplier 4294967295
"""
    model = parse(EDGE, config)
    details = model[ROOT]["sd-wan"]
    assert details["bfd-enhanced-app-route"] == {
        "enable": True,
        "pfr-poll-interval": 4294967295,
        "pfr-multiplier": 4294967295,
        "ignore-local-loss": True,
    }
    assert details["bfd-sla-dampening"] == {"enable": True, "multiplier": 4294967295}
    assert parse(EDGE, translate(EDGE, model)) == model


def test_enhanced_poll_default_and_preset_are_renderable():
    model = parse(
        EDGE,
        "bfd enhanced-app-route enable\n"
        "bfd enhanced-app-route pfr-poll-interval 10000\n"
        "bfd enhanced-app-route pfr-multiplier 6\n",
    )
    rendered = translate(EDGE, model)
    assert "bfd enhanced-app-route pfr-poll-interval 10000" in rendered
    assert "bfd enhanced-app-route pfr-multiplier 6" in rendered
    assert parse(EDGE, rendered) == model


def test_bfd_color_inline_and_nested_multiplier_forms_round_trip():
    for config in (
        "bfd color mpls multiplier 60",
        "bfd\n color mpls\n  multiplier 60",
        "bfd color mpls\n multiplier 60",
    ):
        model = parse(EDGE, config)
        assert model[ROOT]["sd-wan"]["bfd-color"] == [{"color": "mpls", "multiplier": 60}]
        assert parse(EDGE, translate(EDGE, model)) == model


@pytest.mark.parametrize(
    "config",
    [
        "bfd app-route",
        "bfd\n app-route",
        "bfd enhanced-app-route",
        "bfd sla-dampening",
        "bfd enhanced-app-route enable\nbfd enhanced-app-route pfr-multiplier 2\nno bfd enhanced-app-route enable",
        "bfd\n app-route\n  multiplier 2\n   poll-interval 10",
        "bfd\n color mpls\n  multiplier 1\n  multiplier 2",
        "bfd app-route multiplier 2\nbfd app-route multiplier 3",
        "bfd\n app-route\nbfd app-route multiplier 3",
        "bfd color mpls\nbfd color mpls multiplier 3",
        "bfd\n color mpls\n app-route multiplier 3\n color mpls multiplier 6",
        "bfd enhanced-app-route enable\nbfd enhanced-app-route enable",
    ],
)
def test_empty_mixed_or_malformed_groups_are_rejected(config):
    with pytest.raises(ConfigError):
        parse(EDGE, config)


@pytest.mark.parametrize(
    "config",
    [
        "bfd app-route multiplier 0",
        "bfd app-route multiplier 7",
        "bfd app-route poll-interval 0",
        "bfd app-route poll-interval 4294967296",
        "bfd enhanced-app-route pfr-poll-interval 9999",
        "bfd enhanced-app-route pfr-poll-interval 4294967296",
        "bfd enhanced-app-route pfr-multiplier 0",
        "bfd enhanced-app-route pfr-multiplier 4294967296",
        "bfd color mpls multiplier 0",
        "bfd color mpls multiplier 61",
        "bfd sla-dampening enable\nbfd sla-dampening multiplier 0",
        "bfd sla-dampening enable\nbfd sla-dampening multiplier 4294967296",
    ],
)
def test_numeric_model_bounds_are_enforced(config):
    with pytest.raises(ConfigError):
        parse(EDGE, config)


def test_documented_nested_configuration_round_trips():
    config = """bfd
 app-route
  multiplier 6
  poll-interval 4294967295
 enhanced-app-route
  enable
  pfr-poll-interval 10000
  pfr-multiplier 5
  ignore-local-loss
 sla-dampening
  enable
  multiplier 120
 color mpls
  multiplier 60
"""
    model = parse(EDGE, config)
    assert parse(EDGE, translate(EDGE, model)) == model


def test_combined_nested_color_and_app_route_keep_independent_leaves():
    config = """bfd
 color mpls
  hello-interval 3000
  pmtu-discovery
  multiplier 60
 app-route
  poll-interval 4294967295
  multiplier 6
"""
    model = parse(EDGE, config)
    details = model[ROOT]["sd-wan"]
    assert details["bfd-color"] == [
        {
            "color": "mpls",
            "hello-interval": 3000,
            "pmtu-discovery": True,
            "multiplier": 60,
        }
    ]
    assert details["bfd-app-route"] == {"poll-interval": 4294967295, "multiplier": 6}
    assert parse(EDGE, translate(EDGE, model)) == model


@pytest.mark.parametrize(
    "config",
    [
        "bfd\n",
        "bfd\nbfd\n",
        "bfd\n app-route\n  multiplier 6\n app-route\n  poll-interval 10000\n",
        "bfd\n enhanced-app-route\n  enable\n enhanced-app-route\n  pfr-multiplier 6\n",
    ],
)
def test_repeated_or_empty_bfd_headers_are_rejected(config):
    with pytest.raises(ConfigError):
        parse(EDGE, config)


@pytest.mark.parametrize(
    "config",
    [
        "bfd\n app-route\n  color mpls\n   multiplier 60\n",
        "bfd\n color mpls\n  app-route\n   multiplier 6\n",
        "bfd\n app-route\n multiplier 6\n",
    ],
)
def test_wrong_nested_bfd_hierarchy_is_rejected(config):
    with pytest.raises(ConfigError):
        parse(EDGE, config)


def test_merge_keeps_standard_enhanced_dampening_and_color_controls_independent():
    standard = parse(EDGE, "bfd app-route multiplier 6\nbfd app-route poll-interval 600000\n")
    enhanced = parse(
        EDGE,
        "bfd enhanced-app-route enable\n"
        "bfd enhanced-app-route pfr-poll-interval 10000\n"
        "bfd enhanced-app-route pfr-multiplier 5\n",
    )
    color = parse(EDGE, "bfd color mpls multiplier 60\n")
    dampening = parse(EDGE, "bfd sla-dampening enable\nbfd sla-dampening multiplier 120\n")
    model = merge(standard, merge(enhanced, merge(color, dampening)))
    details = model[ROOT]["sd-wan"]
    assert details["bfd-app-route"] == {"multiplier": 6, "poll-interval": 600000}
    assert details["bfd-enhanced-app-route"] == {
        "enable": True,
        "pfr-poll-interval": 10000,
        "pfr-multiplier": 5,
    }
    assert details["bfd-sla-dampening"] == {"enable": True, "multiplier": 120}
    assert details["bfd-color"] == [{"color": "mpls", "multiplier": 60}]
    assert parse(EDGE, translate(EDGE, model)) == model


def test_explicit_negative_enable_is_preserved_and_reviewed():
    config = "no bfd enhanced-app-route enable\n"
    model = parse(EDGE, config)
    assert model[ROOT]["sd-wan"]["bfd-enhanced-app-route"] == {"enable": False}
    assert parse(EDGE, translate(EDGE, model)) == model
    result = check_device(EDGE, config)
    assert result.candidate.round_trip
    assert {
        "sdwan-app-route-release-and-peer-review-required",
        "managed-release-template-ownership-and-rollback-review-required",
    } <= set(result.candidate.issues)


@pytest.mark.parametrize(
    "config,expected",
    [
        (
            "bfd enhanced-app-route enable\n",
            {
                "sdwan-app-route-release-and-peer-review-required",
                "managed-release-template-ownership-and-rollback-review-required",
            },
        ),
        (
            "bfd color mpls multiplier 60\n",
            {"sdwan-bfd-color-multiplier-review-required"},
        ),
    ],
)
def test_device_check_adds_scope_specific_review_flags(config, expected):
    result = check_device(EDGE, config)
    assert result.candidate.round_trip
    assert expected <= set(result.candidate.issues)


def test_enhanced_options_without_explicit_disable_and_dampening_multiplier_are_modelable():
    model = parse(
        EDGE,
        "bfd enhanced-app-route pfr-multiplier 6\nbfd sla-dampening multiplier 120\n",
    )
    details = model[ROOT]["sd-wan"]
    assert details["bfd-enhanced-app-route"] == {"pfr-multiplier": 6}
    assert details["bfd-sla-dampening"] == {"multiplier": 120}
    assert parse(EDGE, translate(EDGE, model)) == model


def test_other_profiles_reject_managed_bfd_timer_candidate():
    model = parse(EDGE, "bfd enhanced-app-route enable")
    with pytest.raises(ConfigError):
        translate("iosxe", model)


@pytest.mark.parametrize("milliseconds", [300000, 300001, 310000])
def test_manager_bound_is_flagged_without_truncating_the_cli_value(milliseconds):
    source = f"bfd color mpls\n hello-interval {milliseconds}"
    assert wan(source)["bfd-color"][0]["hello-interval"] == milliseconds
    flags = check_device(EDGE, source).candidate.issues
    assert ("sdwan-bfd-manager-hello-interval-limit-review-required" in flags) == (
        milliseconds > 300000
    )
