"""Equal settings still require hardware, peer, policy and delivery checks."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import check_device

REVIEW = {
    "ethernet-breakout": "breakout-hardware-and-port-migration-review-required",
    "pfc": "pfc-queue-and-peer-review-required",
    "cisco-trustsec": "trustsec-tag-and-enforcement-review-required",
    "snmp-notifications": "snmp-notification-delivery-review-required",
}


def hardware_cases():
    root = Path(__file__).parents[2] / "fixtures/hardware"
    for profile in ("ios", "iosxe", "iosxe_sdwan", "nxos", "eos", "iosxr", "sonic"):
        for case in json.loads((root / f"{profile}.json").read_text()):
            text = case["native"]
            if case["feature"] == "Breakout and lanes" and profile != "sonic":
                issue = REVIEW["ethernet-breakout"]
            elif case["feature"] == "TrustSec" and profile in {"ios", "iosxe", "nxos"}:
                issue = REVIEW["cisco-trustsec"]
            elif case["feature"] == "Environmental alarms" and profile != "sonic":
                issue = REVIEW["snmp-notifications"]
            elif "priority-flow-control" in text and profile in {"eos", "nxos", "iosxr"}:
                issue = REVIEW["pfc"]
            elif profile == "sonic" and case["feature"] in {
                "Environmental alarms",
                "Chassis and stacking",
                "SONiC ASIC namespaces",
            }:
                issue = {
                    "Environmental alarms": "thermal-sensor-polling-review-required",
                    "Chassis and stacking": "chassis-power-and-redundancy-review-required",
                    "SONiC ASIC namespaces": "voq-asic-topology-review-required",
                }[case["feature"]]
            else:
                continue
            yield pytest.param(profile, text, issue, id=case["id"])


@pytest.mark.parametrize("profile,text,issue", list(hardware_cases()))
@pytest.mark.parametrize("suffix,outcome", [("", "identical"), ("\n", "equivalent-model")])
def test_hardware_review_survives_equivalent_readback(profile, text, issue, suffix, outcome):
    result = check_device(profile, text, readback=text + suffix)
    assert result.comparison == outcome
    for item in (result.candidate, result.readback):
        assert item.round_trip and issue in item.issues
        if profile == "iosxe_sdwan":
            assert "sdwan-breakout-manager-preview-review-required" in item.issues
    assert not result.passed_offline_checks


def test_immediate_shutdown_risk_is_distinct_from_timed_shutdown():
    def host(delay):
        return json.dumps(
            {"CHASSIS_MODULE": {"SWITCH-HOST": {"graceful_shutdown_timeout": str(delay)}}}
        )

    result = check_device("sonic", host(0), readback=host(60))
    assert result.comparison == "different"
    assert "chassis-immediate-power-off" in result.candidate.issues
    assert "chassis-immediate-power-off" not in result.readback.issues
