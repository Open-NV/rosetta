from __future__ import annotations

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate

MANAGED = """line console 0
 exec-timeout 10 0
 transport output ssh
crypto pki trustpoint LAB-CA
 ca-check-strict
 enrollment selfsigned
event manager applet REVIEW
 event none
 action 1.0 syslog msg "Review alarm"
"""


def test_managed_edge_access_composition_round_trips_and_device_check():
    model = parse("iosxe_sdwan", MANAGED)
    device = model[ROOT]
    assert device["console"] == {
        "profile": "iosxe_sdwan",
        "line": [
            {
                "name": "console:0",
                "exec-timeout-minutes": 10,
                "exec-timeout-seconds": 0,
                "transport-output": ["ssh"],
            }
        ],
    }
    assert device["trust-profiles"] == {
        "profile": "iosxe_sdwan",
        "trustpoint": [{"name": "LAB-CA", "ca-check-strict": True, "enrollment": "selfsigned"}],
    }
    assert device["eem-applet"] == [
        {
            "profile": "iosxe_sdwan",
            "name": "REVIEW",
            "manual": True,
            "eem-notification": [{"label": "1.0", "message": "Review alarm"}],
        }
    ]

    rendered = translate("iosxe_sdwan", model)
    assert parse("iosxe_sdwan", rendered) == model
    report = check_device("iosxe_sdwan", MANAGED, readback=rendered)
    assert report.comparison == "equivalent-model"
    assert {
        "console-access-review-required",
        "managed-eem-manual-activation-and-notification-review-required",
        "tls-trust-anchor-and-peer-validation-review-required",
    } <= set(report.candidate.issues)


def test_managed_console_omission_and_explicit_zero_seconds_remain_distinct():
    omitted = parse("iosxe_sdwan", "line console 0\n exec-timeout 10\n transport output ssh\n")
    explicit = parse("iosxe_sdwan", "line console 0\n exec-timeout 10 0\n transport output ssh\n")
    omitted_line = omitted[ROOT]["console"]["line"][0]
    explicit_line = explicit[ROOT]["console"]["line"][0]
    assert "exec-timeout-seconds" not in omitted_line
    assert explicit_line["exec-timeout-seconds"] == 0
    assert translate("iosxe_sdwan", omitted).find("exec-timeout 10\n") >= 0
    assert translate("iosxe_sdwan", explicit).find("exec-timeout 10 0\n") >= 0
    assert omitted != explicit
    with pytest.raises(ConfigError):
        translate("iosxe", explicit)


def test_managed_self_signed_ca_is_distinct_from_autonomous_enrollment():
    managed = parse(
        "iosxe_sdwan",
        "crypto pki trustpoint LOCAL\n ca-check-strict\n enrollment selfsigned\n",
    )
    autonomous = parse("iosxe", "crypto pki trustpoint LOCAL\n enrollment terminal\n")
    assert managed[ROOT]["trust-profiles"]["trustpoint"] == [
        {"name": "LOCAL", "ca-check-strict": True, "enrollment": "selfsigned"}
    ]
    assert autonomous[ROOT]["trust-profiles"]["trustpoint"] == [
        {"name": "LOCAL", "enrollment": "terminal"}
    ]
    assert translate("iosxe_sdwan", managed) != translate("iosxe", autonomous)
    with pytest.raises(ConfigError):
        translate("iosxe", managed)
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", "crypto pki trustpoint LOCAL\n enrollment terminal\n")
    with pytest.raises(ConfigError):
        parse("iosxe", "crypto pki trustpoint LOCAL\n ca-check-strict\n")


def test_managed_manual_eem_and_autonomous_syslog_eem_stay_separate():
    manual = parse(
        "iosxe_sdwan",
        'event manager applet REVIEW\n event none\n action 1.0 syslog msg "Run after review"\n',
    )
    automatic = parse(
        "iosxe",
        'event manager applet AUTO\n event syslog pattern "LINK-DOWN"\n'
        ' action 1.0 syslog msg "Link event"\n',
    )
    managed_row = manual[ROOT]["eem-applet"][0]
    autonomous_row = automatic[ROOT]["eem-applet"][0]
    assert managed_row["manual"] is True and "pattern" not in managed_row
    assert autonomous_row["pattern"] == "LINK-DOWN" and "manual" not in autonomous_row
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", manual)) == manual
    assert parse("iosxe", translate("iosxe", automatic)) == automatic
    with pytest.raises(ConfigError):
        translate("iosxe", manual)
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", automatic)


@pytest.mark.parametrize(
    "profile,native",
    [
        ("iosxe_sdwan", "line console 0\n exec-timeout 0 0\n"),
        ("iosxe_sdwan", "line console 0\n exec-timeout 10 60\n"),
        ("iosxe_sdwan", "line console 0\n exec-timeout 10\n exec-timeout 11\n"),
        ("iosxe_sdwan", "line console 0\n transport input ssh\n"),
        ("iosxe_sdwan", "line vty 5 7\n exec-timeout 10\n"),
        (
            "iosxe_sdwan",
            "crypto pki trustpoint LOCAL\n ca-check-strict\n ca-check-strict\n",
        ),
        (
            "iosxe_sdwan",
            "crypto pki trustpoint LOCAL\n enrollment selfsigned\n enrollment terminal\n",
        ),
        (
            "iosxe_sdwan",
            "crypto pki trustpoint LOCAL\n enrollment selfsigned\n"
            "crypto pki trustpoint LOCAL\n enrollment selfsigned\n",
        ),
        (
            "iosxe_sdwan",
            "event manager applet REVIEW\n event none\n event none\n"
            ' action 1.0 syslog msg "Run after review"\n',
        ),
        (
            "iosxe_sdwan",
            "event manager applet REVIEW\n event none\n"
            ' event syslog pattern "LINK-DOWN"\n'
            ' action 1.0 syslog msg "Run after review"\n',
        ),
        (
            "iosxe_sdwan",
            "event manager applet REVIEW\n event none\n",
        ),
    ],
)
def test_malformed_duplicate_and_unsupported_managed_shapes_fail_closed(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)


def test_profile_bound_validation_rejects_injected_autonomous_fields():
    model = parse("iosxe_sdwan", MANAGED)
    model[ROOT]["trust-profiles"]["trustpoint"][0]["url"] = "https://ca.example/"
    with pytest.raises(ConfigError):
        validate(model)
