"""Community SONiC IGMP query projection at FRR 10.7.1 bounds."""

import json

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate
from opennv_rosetta.sonic_frr import consume, render, validate


def project(fields):
    raw = {"IGMP_INTERFACE_QUERY": {"Ethernet8": fields}}
    public = parse("sonic", json.dumps(raw))
    typed = {}
    consume(typed, "IGMP_INTERFACE_QUERY", "Ethernet8", fields)
    validate(typed)
    assert public[ROOT]["routing"]["sonic-frr"] == typed
    assert json.loads(translate("sonic", public)) == render(typed)
    return render(typed)


@pytest.mark.parametrize(
    "fields",
    [
        {"enabled": "true", "version": "2", "query-interval": "65535"},
        {"enabled": "true", "version": "2", "query-interval": "1", "query-max-response-time": "9"},
        {"enabled": "true", "query-max-response-time": "1", "last-member-query-interval": "1"},
        {
            "enabled": "true",
            "version": "3",
            "query-interval": "6554",
            "query-max-response-time": "65535",
        },
        {
            "enabled": "true",
            "last-member-query-count": "255",
            "last-member-query-interval": "65535",
        },
    ],
)
def test_frr_1071_documented_igmp_bounds_roundtrip(fields):
    raw = {"IGMP_INTERFACE_QUERY": {"Ethernet8": fields}}
    assert project(fields) == raw


@pytest.mark.parametrize(
    "fields",
    [
        {"version": "1"},
        {"query-interval": "0"},
        {"query-interval": "65536"},
        {"query-max-response-time": "0"},
        {"query-max-response-time": "65536"},
        {"last-member-query-count": "0"},
        {"last-member-query-count": "256"},
        {"last-member-query-interval": "0"},
        {"last-member-query-interval": "65536"},
        {"query-interval": "6553", "query-max-response-time": "65535"},
        {"query-interval": "6553", "query-max-response-time": "65530"},
        {"query-interval": "10"},
        {"query-interval": "10", "query-max-response-time": "100"},
    ],
)
def test_igmp_out_of_range_or_inconsistent_query_timers_are_rejected(fields):
    with pytest.raises(ConfigError):
        project(fields)


@pytest.mark.parametrize(
    "value",
    [True, 65535, "065535", "+1", " 1"],
)
def test_igmp_timer_values_keep_strict_native_string_encoding(value):
    with pytest.raises(ConfigError):
        project({"query-interval": value})


def join(key, enabled="true"):
    return {"IGMP_INTERFACE": {key: {"enable": enabled}}}


@pytest.mark.parametrize(
    "key",
    [
        "Ethernet8",
        "Ethernet8|232.1.1.1",
        "Ethernet8|232.1.1.1|",
        "Vlan4095|232.1.1.1|192.0.2.1",
        "Ethernet8|232.1.1.1|192.0.2.3|other",
        "Ethernet8|192.0.2.1|232.1.1.1",
        "Ethernet8|ff02::16|192.0.2.1",
        "Ethernet8|232.1.1.1|2001:db8::10",
        "Ethernet8|232.1.1.1|0.0.0.0",
        "Ethernet8|232.1.1.1|127.0.0.1",
        "Ethernet8|232.1.1.1|224.0.0.22",
        "Ethernet8|239.1.2.3|255.255.255.255",
    ],
)
def test_join_requires_an_interface_group_and_concrete_ipv4_source(key):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(join(key)))


@pytest.mark.parametrize("flag", [True, 1, "1", "false", "True", "true ", None])
def test_reject_unknown_join_action_encodings(flag):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(join("Ethernet8|232.1.2.3|192.0.2.1", flag)))


def test_merging_two_sources_never_drops_the_first_or_implies_forwarding():
    keys = [f"Ethernet8|232.64.0.1|192.0.2.{n}" for n in (100, 101)]
    expected = {"IGMP_INTERFACE": {key: {"enable": "true"} for key in keys}}
    a, b = [parse("sonic", json.dumps(join(k))) for k in keys]
    result = merge(a, b)
    assert merge(a, result) == result
    assert json.loads(translate("sonic", result)) == expected
    checked = check_device("sonic", json.dumps(expected)).candidate
    assert checked.round_trip and not checked.passed
    assert "sonic-igmp-routed-interface-pimd-and-membership-review-required" in checked.issues


def validate_yang(tree):
    from yangson.enumerations import ContentType

    from opennv_rosetta.model import datamodel

    datamodel().from_raw(tree).validate(ctype=ContentType.config)


@pytest.mark.parametrize("settings", [{"version": "2"}, {"enabled": "false"}])
def test_join_checks_other_rows_on_the_same_interface_before_or_after_merge(settings):
    from yangson.exceptions import YangsonException

    group = join("Ethernet8|232.1.2.3|192.0.2.1")
    query = {"IGMP_INTERFACE_QUERY": {"Ethernet8": settings}}
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(group | query))
    a, b = [parse("sonic", json.dumps(case)) for case in (group, query)]
    for first, second in [(a, b), (b, a)]:
        with pytest.raises(ConfigError):
            merge(first, second)
    a[ROOT]["routing"]["sonic-frr"].update(b[ROOT]["routing"]["sonic-frr"])
    with pytest.raises(YangsonException):
        validate_yang(a)
    a[ROOT]["routing"]["sonic-frr"]["sonic-igmp-query"][0]["interface"] = "Ethernet12"
    validate_yang(a)
    translate("sonic", a)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("group", "223.255.255.255"),
        ("group", "240.0.0.0"),
        ("group", "239.10.1.256"),
        ("group", "232.01.0.1"),
        ("source", "127.0.1.2"),
        ("source", "224.0.0.1"),
        ("source", "0.0.0.0"),
        ("source", "x"),
        ("source", "10.0.0.00"),
    ],
)
def test_yang_alone_rejects_noncanonical_or_wrong_address_classes(key, value):
    from yangson.exceptions import YangsonException

    doc = parse("sonic", json.dumps(join("Ethernet8|239.0.0.1|192.0.2.1")))
    doc[ROOT]["routing"]["sonic-frr"]["sonic-igmp-join"][0][key] = value
    with pytest.raises(YangsonException):
        validate_yang(doc)
