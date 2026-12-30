"""Public IOS XR chassis-control conversion, validation, and review checks."""

import copy

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate

NATIVE = """fpd auto-upgrade enable
fpd auto-upgrade include pm
fpd auto-reload disable
hw-module npu-power-profile card-type FC high
hw-module npu-power-profile card-type LC low location 0/1/cpu0
hw-module shutdown location 0/2/CPU0
hw-module fabric-fec-monitor disable
power-mgmt configured-power-capacity 20000
power-mgmt feed-redundancy single-fault-protection capacity 2400
"""


def chassis(model):
    return model[ROOT]["chassis-control"]


def test_iosxr_chassis_control_round_trip_and_review_issues():
    model = parse("iosxr", NATIVE)
    assert chassis(model) == {
        "profile": "iosxr",
        "fpd": {"auto-upgrade": True, "auto-reload": False, "power-module": "include"},
        "npu-power": {
            "fabric": "high",
            "line-card": [{"location": "0/1/CPU0", "mode": "low"}],
        },
        "shutdown": [{"location": "0/2/CPU0"}],
        "fabric-fec-monitor-disabled": True,
        "configured-power-capacity": 20000,
        "feed-redundancy": {"protection": "single-fault-protection", "capacity": 2400},
    }
    rendered = translate("iosxr", model)
    assert parse("iosxr", rendered) == model
    result = check_device("iosxr", NATIVE, readback=rendered)
    assert not result.passed_offline_checks
    assert {
        "chassis-module-shutdown-review-required",
        "chassis-power-budget-and-redundancy-review-required",
        "iosxr-fpd-maintenance-window-review-required",
        "iosxr-npu-power-profile-reload-review-required",
    } <= set(result.candidate.issues)


@pytest.mark.parametrize(
    "native",
    [
        "fpd auto-upgrade disable\n",
        "fpd auto-upgrade exclude pm\n",
        "fpd auto-reload enable\n",
        "hw-module npu-power-profile card-type FC medium\n",
        "hw-module npu-power-profile card-type LC low location 0/1/CPU0\n",
        "hw-module shutdown location 0/2/CPU0\n",
        "hw-module fabric-fec-monitor disable\n",
        "power-mgmt configured-power-capacity 1\n",
        "power-mgmt feed-redundancy dual-fault-protection capacity 4294967295\n",
    ],
)
def test_each_optional_setting_round_trips_independently(native):
    model = parse("iosxr", native)
    assert chassis(model)["profile"] == "iosxr"
    assert parse("iosxr", translate("iosxr", model)) == model


@pytest.mark.parametrize(
    "native",
    [
        "fpd auto-upgrade\n",
        "fpd auto-reload\n",
        "fpd auto-upgrade enable\nfpd auto-upgrade disable\n",
        "fpd auto-upgrade include pm\nfpd auto-upgrade exclude pm\n",
        "hw-module npu-power-profile medium\nhw-module npu-power-profile low\n",
        "hw-module npu-power-profile card-type FC high\nhw-module npu-power-profile card-type FC low\n",
        "hw-module npu-power-profile card-type LC low location 0/1/cpu0\n"
        "hw-module npu-power-profile card-type LC high location 0/1/CPU0\n",
        "hw-module shutdown location 0/2/CPU0\nhw-module shutdown location 0/2/cpu0\n",
        "hw-module npu-power-profile medium\nhw-module npu-power-profile card-type LC low location 0/1/CPU0\n",
        "hw-module npu-power-profile card-type FC high\nhw-module npu-power-profile card-type LC low location 0/1/CPU0\n"
        "hw-module npu-power-profile medium\n",
        "power-mgmt configured-power-capacity 20000\npower-mgmt configured-power-capacity 20001\n",
        "power-mgmt feed-redundancy single-fault-protection capacity 2400\n"
        "power-mgmt feed-redundancy dual-fault-protection capacity 2500\n",
    ],
)
def test_reject_duplicate_aliases_conflicts_and_incomplete_chassis(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)


@pytest.mark.parametrize(
    "native",
    [
        "fpd auto-upgrade maybe\n",
        "fpd auto-reload include pm\n",
        "hw-module npu-power-profile extreme\n",
        "hw-module npu-power-profile card-type LC low location 0/01/CPU0\n",
        "hw-module npu-power-profile card-type LC low location 0/1/CPU1\n",
        "hw-module shutdown location 0/2/CPU1\n",
        "hw-module shutdown location 0/2/CPU0 extra\n",
        "hw-module fabric-fec-monitor enable\n",
        "power-mgmt configured-power-capacity 0\n",
        "power-mgmt configured-power-capacity 4294967296\n",
        "power-mgmt configured-power-capacity -1\n",
        "power-mgmt feed-redundancy single-fault-protection capacity 0\n",
        "power-mgmt feed-redundancy single-fault-protection capacity 4294967296\n",
        "power-mgmt feed-redundancy single-fault-protection capacity 2400 extra\n",
    ],
)
def test_reject_bad_cli_values_flags_locations_and_numbers(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)


@pytest.mark.parametrize(
    "bad",
    [
        {"profile": "iosxr"},
        {"profile": "iosxe", "fpd": {"auto-upgrade": True}},
        {"profile": "iosxr", "fpd": {"auto-upgrade": 1}},
        {"profile": "iosxr", "fpd": {"unknown": True}},
        {"profile": "iosxr", "npu-power": {"fixed": "high", "fabric": "low"}},
        {"profile": "iosxr", "npu-power": {"fixed": "high", "line-card": []}},
        {
            "profile": "iosxr",
            "npu-power": {"line-card": [{"location": "0/1/cpu0", "mode": "high"}]},
        },
        {
            "profile": "iosxr",
            "npu-power": {
                "line-card": [
                    {"location": "0/1/cpu0", "mode": "high"},
                    {"location": "0/1/CPU0", "mode": "low"},
                ]
            },
        },
        {"profile": "iosxr", "shutdown": [{"location": "0/2/CPU1"}]},
        {"profile": "iosxr", "configured-power-capacity": True},
        {"profile": "iosxr", "configured-power-capacity": 0},
        {"profile": "iosxr", "feed-redundancy": {"protection": "single-fault-protection"}},
        {
            "profile": "iosxr",
            "feed-redundancy": {"protection": "dual-fault-protection", "capacity": 2400},
            "nested": {"unexpected": True},
        },
    ],
)
def test_validate_rejects_invalid_nested_model_shapes_and_values(bad):
    model = {ROOT: {"chassis-control": copy.deepcopy(bad)}}
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize(
    "native",
    [
        "admin\n hw-module shutdown location 0/2/CPU0\n",
        "admin\n hw-module npu-power-profile medium\n",
        "show hw-module shutdown location 0/2/CPU0\n",
        "clear fpd auto-upgrade\n",
        "hw-module power disable location 0/2/CPU0\n",
        "hw-module reset auto location 0/2/CPU0\n",
        "upgrade hw-module location all fpd all\n",
        "fpd auto-upgrade enable\ncommit\n",
        "reload\n",
        "install activate\n",
        "router bgp 64512\n fpd auto-upgrade enable\n",
        "interface TenGigE0/0/0/0\n hw-module shutdown location 0/2/CPU0\n",
        "router static\n power-mgmt configured-power-capacity 20000\n",
    ],
)
def test_reject_admin_exec_and_unrelated_parent_contexts(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)


def test_chassis_control_coexists_with_nsr_and_rejects_partial_replacement():
    base = parse("iosxr", NATIVE + "nsr process-failures switchover\n")
    patch = parse("iosxr", "fpd auto-upgrade disable\n")
    with pytest.raises(ConfigError):
        merge(patch, base)
    result = merge(base, base)
    assert chassis(result)["fpd"]["auto-upgrade"] is True
    assert chassis(result)["nsr-process-failure-switchover"] is True
    assert parse("iosxr", translate("iosxr", result)) == result
    for profile in ("ios", "iosxe", "eos", "nxos", "sonic", "vyos", "iosxe_sdwan"):
        with pytest.raises(ConfigError):
            translate(profile, result)
        with pytest.raises(ConfigError):
            parse(profile, NATIVE)


@pytest.mark.parametrize(
    "text,findings",
    [
        ("fpd auto-upgrade disable", set()),
        ("fpd auto-upgrade enable", {"power-module-release"}),
        ("fpd auto-reload disable", set()),
        ("fpd auto-reload enable", {"auto-upgrade-state"}),
        ("fpd auto-upgrade include pm", {"auto-upgrade-state", "power-module-release"}),
        (
            "fpd auto-upgrade disable\nfpd auto-upgrade exclude pm",
            {"auto-upgrade-state", "power-module-release"},
        ),
        ("fpd auto-upgrade enable\nfpd auto-reload enable", {"power-module-release"}),
    ],
)
def test_review_distinguishes_explicit_policy_from_missing_prerequisites(text, findings):
    report = check_device("iosxr", text)
    flags = {item for item in report.candidate.issues if item.startswith("iosxr-fpd-")}
    assert flags == {
        f"iosxr-fpd-{kind}-review-required" for kind in findings | {"maintenance-window"}
    }


def test_npu_review_flags_high_line_cards_and_keeps_locations_separate():
    text = """hw-module npu-power-profile card-type LC low location 0/1/cpu0
hw-module npu-power-profile card-type LC high location 0/2/CPU0
hw-module fabric-fec-monitor disable
"""
    model = parse("iosxr", text)
    assert chassis(model)["npu-power"]["line-card"] == [
        {"location": "0/1/CPU0", "mode": "low"},
        {"location": "0/2/CPU0", "mode": "high"},
    ]
    issues = check_device("iosxr", text).candidate.issues
    warning = "iosxr-npu-high-mode-line-card-support-review-required"
    assert warning in issues
    assert "iosxr-fabric-fec-monitor-disabled-review-required" in issues
    assert warning not in check_device("iosxr", NATIVE).candidate.issues


def test_firmware_and_breakout_commands_keep_separate_scopes():
    text = "fpd auto-upgrade disable\nhw-module port-range 0 1 location 0/RP0/CPU0 mode 4x25\n"
    model = parse("iosxr", text)
    assert chassis(model) == {"profile": "iosxr", "fpd": {"auto-upgrade": False}}
    assert "hw-module port-range 0 1 location 0/RP0/CPU0 mode 4x25" in translate("iosxr", model)
