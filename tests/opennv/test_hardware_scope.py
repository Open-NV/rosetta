"""Full parser, model and review integration for hardware-restricted projections."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, check_device, parse, translate
from opennv_rosetta.model import ConfigError

HARDWARE = Path(__file__).resolve().parents[2] / "fixtures" / "hardware"


@pytest.mark.parametrize(
    "platform,key,prefix,count,required",
    [
        (
            "iosxe_sdwan",
            "sdwan-ptp",
            "iosxe-sdwan-ptp-ordinary-sync-",
            6,
            {
                "clock-hardware-profile-and-lock-review-required",
                "sdwan-ptp-manager-preview-and-port-review-required",
            },
        ),
        ("eos", "eos-synce", "eos-synce-", 4, {"clock-hardware-profile-and-lock-review-required"}),
        (
            "iosxr",
            "xr-trustsec",
            "iosxr-asr9k-cts-enable-",
            1,
            {
                "trustsec-tag-and-enforcement-review-required",
                "xr-trustsec-line-card-and-tag-propagation-review-required",
            },
        ),
    ],
)
def test_hardware_configuration_is_reviewable_but_never_autoqualified(
    platform, key, prefix, count, required
):
    rows = json.loads((HARDWARE / f"{platform}.json").read_text())
    cases = [row for row in rows if row["id"].startswith(prefix)]
    assert len(cases) == count
    for case in cases:
        native = case["native"]
        model = parse(platform, native)
        assert model[ROOT][key]["profile"] == platform
        rendered = translate(platform, model)
        report = check_device(platform, native, readback=rendered)
        assert report.candidate.round_trip and required <= set(report.candidate.issues)
        assert report.comparison in {"identical", "equivalent-model"}
        assert not report.passed_offline_checks
        with pytest.raises(ConfigError):
            translate("iosxe", model)


def test_synce_and_other_ethernet_settings_share_a_single_interface():
    cfg = (
        "sync-e\n network option 2\nexit\nptp mode boundary\ninterface Ethernet1\n"
        " description Primary reference\n ptp enable\n sync-e\n  priority 10\n"
    )
    model = parse("eos", cfg)
    lines = translate("eos", model).splitlines()
    assert lines.count("interface Ethernet1") == 1
    assert " ptp enable" in lines and "  priority 10" in lines
    assert check_device("eos", cfg).candidate.round_trip
    assert (
        check_device("eos", cfg, readback=cfg.replace("priority 10", "priority 12")).comparison
        == "different"
    )


@pytest.mark.parametrize(
    "platform,text",
    [
        ("eos", "sync-e\n"),
        ("eos", "interface Ethernet1\n sync-e\n"),
        ("iosxr", "interface GigabitEthernet0/0/0/0\n hw-module cts-enable all\n"),
        ("iosxe_sdwan", "ptp clock ordinary domain 0\n clock-port slave other\n"),
        (
            "iosxe_sdwan",
            "ptp clock ordinary domain 0\n clock-port slave slaveport\n sync interval -4\n",
        ),
        (
            "iosxe_sdwan",
            "ptp clock ordinary domain 0\n clock-port slave slaveport\n  sync interval 4\n  sync interval 4\n",
        ),
    ],
)
def test_wrong_hardware_scope_is_a_hard_stop(platform, text):
    with pytest.raises(ConfigError):
        parse(platform, text)
