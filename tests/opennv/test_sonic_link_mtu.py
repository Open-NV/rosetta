"""Pin SONiC link MTU behavior to the checked offline image captures."""

import json
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

import pytest

from lab.sonic import mtu_schema as worker
from lab.sonic.recorded_runner import runner_path
from opennv_rosetta import ROOT as MODEL_ROOT
from opennv_rosetta import ConfigError, check_device, parse, translate, validate
from opennv_rosetta.native import decode_json

ROOT = Path(__file__).resolve().parents[2]
CAPTURES = ROOT / "fixtures/captures/sonic"
SCHEMA = CAPTURES / "mtu-schema/trial-1"
CAMPAIGN = CAPTURES / "campaigns/sonic-mtu-12"
OBSERVATION_BYTES = (SCHEMA / "observations.json").read_bytes()
OBSERVATIONS = json.loads(OBSERVATION_BYTES)


def test_image_trial_pins_inputs_models_results_and_runners():
    provenance = json.loads((SCHEMA / "provenance.json").read_bytes())
    assert provenance["artifact_sha256"] == worker.lab.ARCHIVE
    assert provenance["image_config_id"] == worker.lab.IMAGE_PIN
    assert provenance["removed"] is True and provenance["exit_code"] == 0
    assert provenance["input_sha256"] == sha256(worker.payload().encode()).hexdigest()
    assert provenance["observations_sha256"] == sha256(OBSERVATION_BYTES).hexdigest()
    for path, expected in provenance["runner_sha256"].items():
        assert sha256(runner_path(path, expected).read_bytes()).hexdigest() == expected

    assert worker.check(OBSERVATIONS) == OBSERVATIONS
    assert OBSERVATIONS["model_sha256"] == {
        "sonic-port.yang": "3d3c612a9107b4daab74a0c69847e3a5f286f13f94834868a3106b434b49bcdc",
        "sonic-portchannel.yang": "a6f9adc6f9f32817020436871aef1450344c377c47c5b3fd3acd684d488a79a5",
        "sonic-vlan.yang": "9121f9977dd8a0a0b4b936f6a63b89e9b6f8cee15b1e88c1027143a5fc742b36",
    }


@pytest.mark.parametrize("name", sorted(worker.cases()))
def test_fixed_cases_match_image_acceptance_and_exact_readback(name):
    row = worker.cases()[name]
    result = OBSERVATIONS["results"][name]
    if name.startswith("control-"):
        assert result == "rejected-during-load"
        with pytest.raises(ConfigError):
            parse("sonic", json.dumps(row))
        return

    assert result == "accepted"
    report = json.loads((CAMPAIGN / f"{name}.json").read_bytes())
    assert report["status"] == "passed"
    assert row == report["expected_config"] == report["sanitized_readback_config"]
    check = check_device(
        "sonic", json.dumps(row), readback=json.dumps(report["sanitized_readback_config"])
    )
    assert check.comparison == "identical"
    parsed = parse("sonic", json.dumps(row))
    assert json.loads(translate("sonic", parsed)) == row
    assert parsed == parse("sonic", json.dumps(report["sanitized_readback_config"]))


def test_parsed_mtu_values_are_integers_and_other_native_values_stay_strings():
    cases = worker.cases()
    parsed_port = parse("sonic", json.dumps(cases["sonic-mtu-port-standard"]))
    config = parsed_port[MODEL_ROOT]["interfaces"]["interface"][0]["config"]
    assert type(config["mtu"]) is int and config["mtu"] == 1500
    assert config["lanes"] == "0,1,2,3" and type(config["speed-mbps"]) is int

    parsed_bundle = parse("sonic", json.dumps(cases["sonic-mtu-portchannel-max"]))
    bundle = parsed_bundle[MODEL_ROOT]["interfaces"]["interface"][0]["config"]
    assert type(bundle["sonic-portchannel"]["mtu"]) is int

    parsed_vlan = parse("sonic", json.dumps(cases["sonic-mtu-vlan-max"]))
    vlan = parsed_vlan[MODEL_ROOT]["vlans"]["vlan"][0]["config"]
    assert type(vlan["sonic-mtu"]) is int and vlan["sonic-mtu"] == 9216


@pytest.mark.parametrize(
    ("name", "expected_issues"),
    [
        ("sonic-mtu-portchannel-min", {"sonic-link-mtu-below-ipv4-minimum"}),
        (
            "sonic-mtu-port-ra-smaller",
            {"sonic-ra-mtu-advertisement-and-host-behavior-review-required"},
        ),
        ("sonic-mtu-portchannel-mismatch", {"sonic-portchannel-member-mtu-differs"}),
        (
            "sonic-mtu-portchannel-ra-larger",
            {
                "sonic-ra-mtu-advertisement-and-host-behavior-review-required",
                "sonic-ra-mtu-exceeds-configured-link-mtu",
            },
        ),
        (
            "sonic-mtu-vlan-mismatch",
            {
                "sonic-ra-mtu-advertisement-and-host-behavior-review-required",
                "sonic-ra-mtu-below-ipv6-minimum",
                "sonic-vlan-mtu-exceeds-configured-member-mtu",
                "sonic-vlan-router-advertisement-review-required",
            },
        ),
    ],
)
def test_mtu_reviews_report_route_port_vlan_and_mismatch_warnings(name, expected_issues):
    report = json.loads((CAMPAIGN / f"{name}.json").read_bytes())
    result = check_device(
        "sonic",
        json.dumps(worker.cases()[name]),
        readback=json.dumps(report["sanitized_readback_config"]),
    )
    assert set(result.candidate.issues) == expected_issues
    assert not result.passed_offline_checks


@pytest.mark.parametrize("case", ["portchannel-min", "vlan-min"])
def test_sonic_mtu_extension_requires_the_original_platform(case):
    model = parse("sonic", json.dumps(worker.cases()["sonic-mtu-" + case]))
    for target in ("ios", "eos", "vyos"):
        with pytest.raises(ConfigError, match="SONiC"):
            translate(target, model)


@pytest.mark.parametrize("bad", [True, 1500, "0", "0100", "1e3", "9217", " 1500"])
def test_noncanonical_logical_limits_are_rejected(bad):
    for table in ("PORTCHANNEL", "VLAN"):
        row = worker.cases()[f"sonic-mtu-{table.lower()}-min"]
        next(iter(row[table].values()))["mtu"] = bad
        with pytest.raises(ConfigError):
            parse("sonic", json.dumps(row))


@pytest.mark.parametrize(
    "native",
    [
        '{"PORT":{"Ethernet0":{"mtu":1500}}}',
        '{"PORT":{"Ethernet0":{"mtu":"067"}}}',
        '{"PORT":{"Ethernet0":{"mtu":"9217"}}}',
        '{"PORT":{"Ethernet0":{"mtu":"1500","unknown":"x"}}}',
        '{"PORT":{"Ethernet0":null}}',
        '{"PORT":{"Ethernet0":{"mtu":NaN}}}',
        '{"PORT":{"Ethernet0":{"mtu":"1500"},"Ethernet0":{"mtu":"1600"}}}',
    ],
)
def test_bad_native_mtu_values_are_rejected(native):
    with pytest.raises(ConfigError):
        parse("sonic", native)


def test_bad_structured_mtu_values_are_rejected():
    model = parse("sonic", json.dumps(worker.cases()["sonic-mtu-port-standard"]))
    bad = deepcopy(model)
    bad[MODEL_ROOT]["interfaces"]["interface"][0]["config"]["mtu"] = "1500"
    with pytest.raises(ConfigError):
        validate(bad)
    with pytest.raises(ConfigError):
        decode_json('{"PORT":{"Ethernet0":{"mtu":"1500","mtu":"1600"}}}')
