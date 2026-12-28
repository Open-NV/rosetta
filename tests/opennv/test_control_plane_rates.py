"""Bounded IOS XR LPTS and EOS CoPP policer projections."""

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.control_plane_rates import (
    Projection,
    render,
    review,
    validate,
)
from opennv_rosetta.native import inspect


def project(profile, native):
    result = Projection(profile)
    for statement in inspect(profile, native).statements:
        result.consume(statement)
    return result.data()


@pytest.mark.parametrize(
    "native",
    [
        "lpts pifib hardware police\n flow bgp default rate 4000\n flow ospf unicast default rate 3000\n",
        "lpts pifib hardware police location 0/2/CPU0\n flow isis-default rate 22222\n",
        "lpts pifib hardware police location 0/0/CPU0 flow udp default rate 1000\n",
        "lpts pifib hardware police\n flow hsrp rate 3000\n flow vrrp rate 3000\n",
    ],
)
def test_xr_documented_forms_parse_render_and_reparse(native):
    data = project("iosxr", native)
    assert data["profile"] == "iosxr"
    output = render("iosxr", data)
    assert project("iosxr", output) == data
    assert "iosxr-lpts-flow-rate-platform-scale-review-required" in review(data)


def test_xr_rate_bounds_and_scopes_are_independent():
    data = {
        "profile": "iosxr",
        "iosxr-lpts-flow": [
            {"scope": "global", "flow": "bgp-default", "rate-pps": 0},
            {"scope": "0/RP0/CPU0", "flow": "bgp-default", "rate-pps": 50000},
        ],
    }
    validate(data)


@pytest.mark.parametrize(
    "native",
    [
        "lpts pifib hardware police\n flow ip-sla rate 1500\n",  # outside fixed-flow subset
        "lpts pifib hardware police\n flow ssh known rate 100\n",
        "lpts pifib hardware police\n flow bgp-default rate 50001\n",
        "lpts pifib hardware police location 0/2/CPU0;commit\n flow bgp-default rate 1\n",
        "lpts pifib hardware police\n flow bgp-default rate 2 trailing\n",
        "lpts pifib hardware police\n flow bgp-default rate 2\n flow bgp default rate 3\n",
    ],
)
def test_xr_unsupported_or_duplicate_forms_fail_closed(native):
    with pytest.raises(ConfigError):
        project("iosxr", native)


@pytest.mark.parametrize(
    "native",
    [
        "policy-map type copp copp-system-policy\n class copp-system-lldp\n  bandwidth pps 1000\n  shape pps 5000\n",
        "policy-map type copp copp-system-policy\n class copp-system-lldp\n  bandwidth pps 1000\n class custom-copp\n  shape pps 10000\n",
        "policy-map type copp copp-system-policy\n class copp-system-bgp\n  shape pps 8000\n",
    ],
)
def test_eos_copp_class_rates_parse_and_render(native):
    data = project("eos", native)
    output = render("eos", data)
    assert project("eos", output) == data
    assert output.startswith("policy-map type copp copp-system-policy\n")
    assert "eos-copp-class-and-asic-rate-review-required" in review(data)


@pytest.mark.parametrize(
    "native",
    [
        "policy-map type copp another-policy\n class copp-system-lldp\n  bandwidth pps 1000\n",
        "policy-map type copp copp-system-policy\n class copp-system-lldp\n  bandwidth 2000 4000\n",
        "policy-map type copp copp-system-policy\n class copp-system-lldp\n  bandwidth pps 100001\n",
        "policy-map type copp copp-system-policy\n class copp-system-lldp\n  bandwidth pps 5000\n  shape pps 4000\n",
        "policy-map type copp copp-system-policy\n class copp-system-lldp\n  shape pps 2000\n  shape pps 3000\n",
        "policy-map type copp copp-system-policy\n class copp-system-lldp\n  police rate 1000\n",
    ],
)
def test_eos_unsupported_or_invalid_rates_fail_closed(native):
    with pytest.raises(ConfigError):
        project("eos", native)


def test_eos_other_control_plane_header_is_not_consumed():
    projection = Projection("eos")
    for statement in inspect(
        "eos", "system control-plane\n service-policy input copp-system-policy\n"
    ).statements:
        assert projection.consume(statement) is False
    assert projection.data() is None


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "iosxe", "iosxr-lpts-flow": []},
        {
            "profile": "iosxr",
            "iosxr-lpts-flow": [{"scope": "global", "flow": "bgp-default", "rate-pps": True}],
        },
        {
            "profile": "iosxr",
            "iosxr-lpts-flow": [{"scope": "0/2/CPU0;commit", "flow": "bgp-default", "rate-pps": 1}],
        },
        {
            "profile": "iosxr",
            "iosxr-lpts-flow": [
                {"scope": "global", "flow": "bgp-default", "rate-pps": 1},
                {"scope": "global", "flow": "bgp default", "rate-pps": 2},
            ],
        },
        {
            "profile": "eos",
            "eos-copp-class": [
                {"name": "copp-system-lldp", "bandwidth": 1000},
                {"name": "copp-system-lldp", "shape": 5000},
            ],
        },
        {"profile": "eos", "eos-copp-class": [{"name": "bad name", "bandwidth": 1000}]},
        {
            "profile": "eos",
            "eos-copp-class": [{"name": "copp-system-lldp", "bandwidth": 1000, "extra": True}],
        },
    ],
)
def test_invalid_typed_data_rejected(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_projection_rejects_unbound_profiles():
    with pytest.raises(ConfigError):
        Projection("iosxe")


@pytest.mark.parametrize(
    "profile,native",
    [
        (
            "iosxr",
            "lpts pifib hardware police\n flow bgp default rate 3000\nlpts pifib hardware police location 0/1/CPU0\n flow bgp default rate 4500\n",
        ),
        (
            "eos",
            "policy-map type copp copp-system-policy\n class copp-system-lldp\n  shape pps 4100\n  bandwidth pps 2100\n",
        ),
    ],
)
def test_policer_scope_survives_public_api_and_rate_drift_is_detected(profile, native):
    from opennv_rosetta import check_device, parse, translate

    model = parse(profile, native)
    output = translate(profile, model)
    assert parse(profile, output) == model
    assert check_device(profile, native).candidate.issues
    assert (
        check_device(
            profile, native, readback=output.replace("4500", "4501").replace("4100", "4101")
        ).comparison
        == "different"
    )
    with pytest.raises(ConfigError):
        translate("iosxe", model)


@pytest.mark.parametrize(
    "profile,native",
    [
        ("iosxr", "lpts pifib hardware police\n"),
        (
            "iosxr",
            "lpts pifib hardware police\nlpts pifib hardware police location 0/0/CPU0\n flow bgp default rate 1234\n",
        ),
        ("eos", "policy-map type copp copp-system-policy\n"),
        (
            "eos",
            "policy-map type copp copp-system-policy\n class copp-system-lldp\n  bandwidth 2000 4000\n",
        ),
        (
            "eos",
            "policy-map type copp copp-system-policy\n class copp-system-lldp\n  bandwidth pps 2000\n  shape pps 1000\n",
        ),
    ],
)
def test_empty_scope_or_undocumented_rate_is_not_a_candidate(profile, native):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse(profile, native)


def test_eos_lab_plan_checks_the_policy_and_class_ancestry():
    from lab.eos.campaign.run import filter_readback, get_case_set
    from opennv_rosetta import parse, translate

    _, cases, markers = get_case_set("eos-copp-v1")
    assert markers == ("policy-map type copp copp-system-policy",)
    assert len(cases) == 3
    for case in cases:
        expected = case["expected"]
        assert [r["command"] for r in case["steps"]] == ["configure"] + [
            line.strip() for line in expected
        ]
        src = "\n".join(expected)
        assert filter_readback(src, expected) == (expected, [])
        assert filter_readback(src.replace("class copp-system-", "class unrelated-"), expected) == (
            expected[:1],
            expected[1:],
        )
        model = parse("eos", src)
        assert parse("eos", translate("eos", model)) == model


def test_copp_trials_preserve_unexecuted_steps_and_bounded_diagnostics():
    import hashlib
    import json
    from pathlib import Path

    from lab.eos.campaign.validate_report import validate_report

    root = Path(__file__).resolve().parents[2] / "fixtures/captures/eos/copp"
    found = json.loads((root / "class-diagnostics.json").read_text())
    assert found["report"] == "trial-3.json"
    third = root / found["report"]
    assert found["report_sha256"] == hashlib.sha256(third.read_bytes()).hexdigest()
    observations = json.loads(third.read_bytes())
    assert found["captured_utc"] == observations["captured_utc"]
    assert found["class_selection"] == [
        {
            "case_id": row["id"],
            "prompt": "copp-policy",
            "matched_terms": ["not supported", "platform"],
        }
        for row in observations["cases"]
    ]
    for trial in range(1, 6):
        path = root / f"trial-{trial}.json"
        assert len(validate_report(path)) == 3
        for row in json.loads(path.read_bytes())["cases"]:
            assert row["commands"][-1]["status"] == "accepted"
            assert row["commands"][-1]["command"] == "end"
            assert [entry["status"] for entry in row["commands"][3:5]] == ["not_run", "not_run"]
            assert row["failed_command_index"] == (1 if trial == 4 else 2)
            assert row["status"] == ("prompt_mismatch" if trial < 5 else "cli_rejected")
            if trial == 5:
                assert row["commands"][2]["cli_reason"] == "unsupported_platform"
