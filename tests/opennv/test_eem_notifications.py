"""Cisco notification-only EEM applets, no device-side execution."""

import copy

import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate, validate

PROFILES = ("ios", "iosxe", "nxos")


def test_iosxe_manual_event_with_prioritized_notifications():
    text = """event manager applet STARTUP-NOTICE
 event none
 action 1.0 syslog priority notifications msg "Device startup review"
 action 2.0 syslog msg "Check Ethernet1"
!
"""
    doc = parse("iosxe", text)
    row = doc[ROOT]["eem-applet"][0]
    assert row == {
        "profile": "iosxe",
        "name": "STARTUP-NOTICE",
        "manual": True,
        "eem-notification": [
            {"label": "1.0", "message": "Device startup review", "priority": "notifications"},
            {"label": "2.0", "message": "Check Ethernet1"},
        ],
    }
    assert translate("iosxe", doc) == text
    assert merge(doc, doc) == doc


@pytest.mark.parametrize("profile", ["ios", "nxos"])
def test_manual_event_is_rejected_outside_iosxe(profile):
    text = """event manager applet STARTUP-NOTICE
 event none
 action 1 syslog msg "Review device"
!
"""
    with pytest.raises(ConfigError):
        parse(profile, text)


@pytest.mark.parametrize(
    "body",
    [
        " event none\n event none\n",
        ' event none\n event syslog pattern "LINK"\n',
        ' event syslog pattern "LINK"\n event none\n',
        ' event none\n event syslog pattern "LINK" occurs 2\n',
        ' event none\n action 1 cli command "show clock"\n',
    ],
)
def test_iosxe_manual_detector_and_cli_action_conflicts_fail_closed(body):
    text = "event manager applet STARTUP-NOTICE\n" + body
    if "cli command" not in body:
        text += ' action 1 syslog msg "Review device"\n'
    text += "!\n"
    with pytest.raises(ConfigError):
        parse("iosxe", text)


def test_iosxe_sdwan_manual_behavior_is_preserved():
    text = """event manager applet STARTUP-NOTICE
 event none
 action 1 syslog msg "Review device"
!
"""
    assert translate("iosxe_sdwan", parse("iosxe_sdwan", text)) == text
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", text.replace("action 1 syslog", "action 1 syslog priority warnings"))


def notification(profile, name="PORT-ALERT", pattern="PORT-CHANGE", count=4):
    detector = f'pattern "{pattern}"'
    if count is not None:
        detector = (
            f"occurs {count} {detector}" if profile == "nxos" else f"{detector} occurs {count}"
        )
    return f"""event manager applet {name}
 event syslog {detector}
 action 1.0 syslog priority notifications msg "Check Ethernet1"
 action 2.0 syslog msg "Review uplink counters"
!
"""


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("count", [None, 1, 4, 32])
def test_syslog_detector_and_ordered_messages(profile, count):
    text = notification(profile, count=count)
    doc = parse(profile, text.replace("\n", "\r\n"))
    row = doc[ROOT]["eem-applet"][0]
    assert row["pattern"] == "PORT-CHANGE"
    assert row["name"] == "PORT-ALERT" and row["profile"] == profile
    assert row.get("occurs") == count and ("occurs" in row) == (count is not None)
    assert row["eem-notification"] == [
        {"label": "1.0", "message": "Check Ethernet1", "priority": "notifications"},
        {"label": "2.0", "message": "Review uplink counters"},
    ]
    assert translate(profile, doc) == text
    assert merge(doc, doc) == doc
    for other in ["eos", "iosxe_sdwan", "iosxr", "vyos", "sonic", *PROFILES]:
        if other != profile:
            with pytest.raises(ConfigError):
                translate(other, doc)
    with pytest.raises(ConfigError):
        merge(parse(profile, text.replace("Check Ethernet1", "Check Ethernet2")), doc)
    distinct = notification(profile, name="BGP-ALERT", pattern="BGP-SESSION", count=None)
    merged = merge(parse(profile, distinct), doc)
    assert translate(profile, merged) == text + distinct


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize(
    "bad",
    [
        "event manager applet LAB\n",
        'event manager applet LAB\n event syslog pattern "LINK"\n',
        'event manager applet LAB\n action 1.0 syslog msg "Test"\n',
        'event manager applet LAB\n event syslog pattern "LINK"\n event syslog pattern "SECOND"\n action 1 syslog msg "Test"\n',
        'event manager applet LAB\n event syslog pattern "LAB"\n action 1.0 syslog msg "LAB received"\n',
        'event manager applet LAB\n event syslog pattern "LINK"\n action 1.0 syslog msg "Check"\n action 1 syslog msg "Other"\n',
        'event manager applet LAB\n event syslog pattern "LINK"\n action 1.0 syslog msg "Check"\n action 1.0 syslog msg "Other"\n',
        'event manager applet LAB\n event syslog pattern ".*"\n action 1 syslog msg "Test"\n',
        'event manager applet LAB\n event syslog pattern "LINK"\n action 1 cli command "show clock"\n',
        'event manager applet LAB\n event syslog pattern "LINK"\n action 1 syslog msg "$VARIABLE"\n',
        'event manager applet LAB\n event syslog pattern "LINK"\n action 1 syslog msg "Test" trailing\n',
    ],
)
def test_non_notification_or_unbounded_constructs_fail_closed(profile, bad):
    with pytest.raises(ConfigError):
        parse(profile, bad)


@pytest.mark.parametrize("profile", PROFILES)
def test_source_count_and_placement_cannot_cross_dialects(profile):
    max_count = 65000 if profile == "nxos" else 32
    maximum = notification(profile, count=max_count)
    assert translate(profile, parse(profile, maximum)) == maximum
    for text in [
        notification(profile, count=max_count + 1),
        notification(profile, count=0),
        notification("ios" if profile == "nxos" else "nxos"),
        notification(profile) * 2,
    ]:
        with pytest.raises(ConfigError):
            parse(profile, text)
    original = parse(profile, notification(profile))
    modified = copy.deepcopy(original)
    modified[ROOT]["eem-applet"][0]["eem-notification"][0]["message"] = "Test\n!\n"
    with pytest.raises(ConfigError):
        validate(modified)
    child = notification(profile, name="SECOND", pattern="Review uplink")
    with pytest.raises(ConfigError):
        merge(parse(profile, child.replace("Review uplink counters", "Other event")), original)


@pytest.mark.parametrize(
    ("scope", "field", "value"),
    [
        ("applet", "profile", "eos"),
        ("applet", "occurs", True),
        ("applet", "occurs", 33),
        ("applet", "pattern", []),
        ("applet", "eem-notification", []),
        ("action", "priority", "bogus"),
        ("action", "priority", []),
        ("action", "unexpected", "ignored"),
        ("action", "message", None),
    ],
)
def test_direct_renderer_checks_all_actions_before_any_output(scope, field, value):
    from opennv_rosetta import eem

    rows = parse("ios", notification("ios"))[ROOT]["eem-applet"]
    target = rows[0] if scope == "applet" else rows[0]["eem-notification"][-1]
    target[field] = value
    with pytest.raises(ConfigError):
        next(eem.lines("ios", rows))
