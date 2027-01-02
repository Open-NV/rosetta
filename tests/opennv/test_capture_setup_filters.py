"""Regression checks on individual match fields and profile boundaries."""

from copy import deepcopy

import pytest

from opennv_rosetta import ConfigError, capture_setup
from opennv_rosetta.capture_plan import parse_capture_plan, render_capture_plan
from opennv_rosetta.operation_audit import audit_operation


def autonomous(selector, name="WAN"):
    return (
        f"monitor capture {name} interface GigabitEthernet1 in {selector}\n"
        f"monitor capture {name} buffer circular size 5\n"
    )


def test_combined_mac_and_ipv6_filters_preserve_distinct_point_order():
    source = (
        autonomous("match mac host 02AA.0010.0001 any").replace("GigabitEthernet1", "gi1/0/2")
        + autonomous("match ipv6 any host 2001:db8::b", "B")
        + "monitor capture WAN limit packets 100\n"
        + "monitor capture WAN limit duration 10\n"
    )
    tree = capture_setup.parse("iosxe", source)
    mac, v6 = tree[capture_setup.ROOT]["iosxe"]["capture"]
    assert mac["match"]["source"] == {"kind": "host", "address": "02aa.0010.0001"}
    assert mac["interface"] == "GigabitEthernet1/0/2"
    assert mac["packet-count"] == 100 and mac["duration-seconds"] == 10
    assert v6["match"]["destination"]["address"] == "2001:db8::b"
    assert "duration-seconds" not in v6
    assert capture_setup.parse("iosxe", capture_setup.render("iosxe", tree)) == tree


@pytest.mark.parametrize(
    "selector",
    [
        "match mac host 0200.0000.0001",
        "match mac any host 0AAA.0000.00GG",
        "match mac host 192.0.2.53 any",
        "match ipv6 host 192.0.2.10 any",
        "match ipv6 protocol icmp any any",
        "match ipv6 any host fe80::1%eth0",
        "match any any",
        "match ipv4 protocol udp host 192.0.2.53 eq 53 any",
        "access-list LIST",
        "match mac any any suffix",
        "match ipv6 any any start",
    ],
)
def test_unsupported_or_malformed_inline_selector_fails_closed(selector):
    with pytest.raises(ConfigError):
        capture_setup.parse("iosxe", autonomous(selector))


@pytest.mark.parametrize(
    "extra",
    [
        "limit duration 60 duration 10",
        "limit duration 1\nmonitor capture WAN limit duration 1",
        "limit every 1",
        "limit packet-length 65536",
        "limit packets 0",
        "limit pps 1000001",
        "limit pps 10 trailing",
        "limit packets -1",
        "match any",
        "access-list FILTER",
        "interface GigabitEthernet1 out",
    ],
)
def test_bad_or_repeated_setup_components_are_not_silently_overwritten(extra):
    with pytest.raises(ConfigError):
        capture_setup.parse("iosxe", autonomous("match any") + f"monitor capture WAN {extra}\n")


def test_all_frames_and_named_filters_remain_blocked_until_reviewed():
    text = autonomous("match any") + autonomous("match any", "ACL").replace(
        "in match any", "in\nmonitor capture ACL access-list WAN_FILTER"
    )
    review = audit_operation("capture-setup", "iosxe", text)
    assert review["deployment_blocked"]
    assert "unfiltered-packet-capture-review-required" in review["review_reasons"]
    assert "iosxe-capture-acl-binding-and-rules-review-required" in review["review_reasons"]
    assert "WAN_FILTER" not in str(review)
    model = parse_capture_plan("iosxe", text)
    broken = deepcopy(model)
    broken["captures"][1]["name"] = "WAN"
    with pytest.raises(ConfigError):
        render_capture_plan("iosxe", broken)
    with pytest.raises(ConfigError):
        capture_setup.parse("iosxe", text + "monitor capture OTHER limit packets 2\n")


@pytest.mark.parametrize("protocol", ["tcp", "udp", "6", "17"])
def test_managed_service_endpoints_and_protocol_number(protocol):
    text = (
        f"monitor capture EDGE match ipv6 protocol {protocol} host 2001:db8::1 range 0 65535 "
        "any neg 443 bidirectional\n"
    )
    data = capture_setup.parse("iosxe_sdwan", text)
    match = data[capture_setup.ROOT]["iosxe-sdwan"]["capture"]["match"]
    assert match["source-port"] == {"operator": "range", "port": 0, "last-port": 65535}
    assert match["destination-port"] == {"operator": "neg", "port": 443}
    assert match["protocol"] == (int(protocol) if protocol.isdigit() else protocol)
    assert capture_setup.render("iosxe_sdwan", data) == text
    match["source-port"]["last-port"] = -1
    with pytest.raises(ConfigError):
        capture_setup.render("iosxe_sdwan", data)


@pytest.mark.parametrize(
    "selector",
    [
        "match ipv6 protocol tcp any range 2 1 any",
        "match ipv6 protocol udp any eq 65536 any",
        "match ipv6 protocol 58 any eq 53 any",
        "match ipv6 protocol 256 any any",
        "match ipv6 any host 2001:db8::2 lt 4",
        "match ipv6 protocol tcp any range 1 any",
        "match ipv6 protocol udp any host 2001:db8::1 range 0",
        "match ipv4 protocol udp any eq 53 any",
        "class-map WEB\nmonitor capture M match ipv6 any any",
        "class-map WEB\nmonitor capture M access-list WEB",
        "access-list WEB\nmonitor capture BAD interface GigabitEthernet 3 both",
        "access-list WEB\nmonitor capture M interface GigabitEthernet 3 both start",
    ],
)
def test_managed_setup_rejects_malformed_filters_and_unchecked_overwrites(selector):
    with pytest.raises(ConfigError):
        capture_setup.parse("iosxe_sdwan", f"monitor capture M {selector}\n")


def test_managed_external_reference_is_not_expanded_or_activated():
    native = "monitor capture M class-map VOICE\nmonitor capture M interface GigabitEthernet 3 in\n"
    report = audit_operation("capture-setup", "iosxe_sdwan", native)
    assert "managed-capture-filter-definition-review-required" in report["review_reasons"]
    assert report["deployment_blocked"] and "VOICE" not in str(report)
    with pytest.raises(ConfigError):
        capture_setup.parse("iosxe", native)


@pytest.mark.parametrize("family", ["ipv4", "ipv6"])
@pytest.mark.parametrize("profile", ["iosxe", "iosxe_sdwan"])
def test_family_wide_selectors_are_visible_during_review(profile, family):
    selector = f"match {family} any any"
    source = autonomous(selector) if profile == "iosxe" else f"monitor capture WAN {selector}\n"
    reason = "capture-all-addresses-in-family-review-required"
    assert reason in audit_operation("capture-setup", profile, source)["review_reasons"]
    narrower = source.replace("any any", "protocol tcp any any")
    assert reason not in audit_operation("capture-setup", profile, narrower)["review_reasons"]


def test_unrestricted_ethernet_match_is_reviewed():
    report = audit_operation("capture-setup", "iosxe", autonomous("match mac any any"))
    assert "unfiltered-packet-capture-review-required" in report["review_reasons"]
