"""Strict typed tests for SONiC global password policy projection."""

import json

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate


def native(fields):
    return json.dumps({"PASSW_HARDENING": {"POLICIES": fields}})


def test_password_hardening_round_trips_to_existing_management_projection():
    payload = native(
        {
            "state": "enabled",
            "expiration": "180",
            "expiration_warning": "15",
            "history_cnt": "10",
            "len_min": "14",
            "reject_user_passw_match": "true",
            "lower_class": "true",
            "upper_class": "true",
            "digits_class": "true",
            "special_class": "false",
        }
    )
    model = parse("sonic", payload)
    policy = model["opennv-rosetta:device"]["sonic-management"]["password-hardening"]
    assert policy["minimum-length"] == 14
    assert policy["expiration-warning"] == 15
    assert json.loads(translate("sonic", model)) == json.loads(payload)
    check = check_device("sonic", payload, readback=payload)
    assert check.comparison == "identical"
    assert "sonic-password-hardening-enforcement-unverified" in check.candidate.issues


@pytest.mark.parametrize(
    "fields",
    [
        {"state": "enable"},
        {"expiration": "-2"},
        {"expiration": "366"},
        {"expiration_warning": "-2"},
        {"expiration_warning": "31"},
        {"history_cnt": "0"},
        {"history_cnt": "101"},
        {"len_min": "0"},
        {"len_min": "33"},
        {"lower_class": "True"},
        {"digits_class": True},
        {"unknown": "value"},
        {"state": ["enabled"]},
        {"expiration": "0180"},
    ],
)
def test_unknown_wrong_type_and_out_of_range_fields_are_rejected(fields):
    with pytest.raises(ConfigError):
        parse("sonic", native(fields))


def test_wrong_parent_and_duplicate_singleton_are_rejected():
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"PASSW_HARDENING": {"OTHER": {"state": "enabled"}}}))
    with pytest.raises(ConfigError):
        parse(
            "sonic",
            json.dumps(
                {
                    "PASSW_HARDENING": {
                        "POLICIES": {"state": "enabled"},
                        "other": {"state": "disabled"},
                    }
                }
            ),
        )


def test_policy_cannot_be_translated_from_another_profile():
    model = parse("sonic", native({"state": "enabled"}))
    with pytest.raises(ConfigError):
        translate("eos", model)
