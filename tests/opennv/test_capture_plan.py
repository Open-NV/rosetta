from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.capture_plan import parse_capture_plan, render_capture_plan

ROOT = Path(__file__).resolve().parents[2]


def research(platform: str, case_id: str) -> str:
    cases = json.loads((ROOT / f"fixtures/research/{platform}.json").read_bytes())
    return next(row["native"] for row in cases if row["id"] == case_id)


def round_trip(profile: str, native: str, expected: dict):
    data = parse_capture_plan(profile, native)
    assert data == expected
    rendered = render_capture_plan(profile, data)
    assert parse_capture_plan(profile, rendered) == expected
    return rendered


def test_ios_151sg_buffer_point_and_association_candidate():
    expected = {
        "profile": "ios",
        "buffer": {"name": "LABBUF", "size-kib": 256, "max-size-bytes": 192, "mode": "circular"},
        "point": {
            "name": "LABPOINT",
            "family": "ipv4",
            "switch-path": "cef",
            "interface": "FastEthernet0/1",
            "direction": "both",
        },
        "association": {"point": "LABPOINT", "buffer": "LABBUF"},
    }
    source = research("ios", "ios-epc-buffer-and-point")
    rendered = round_trip("ios", source, expected)
    assert "monitor capture point start" not in rendered
    assert "export" not in rendered


def test_ios_allows_documented_ipv6_and_linear_buffer_variation():
    source = """monitor capture buffer BUF6 max-size 1500 size 512 linear
monitor capture point ipv6 cef POINT6 GigabitEthernet 0/1 in
monitor capture point associate POINT6 BUF6
"""
    expected = {
        "profile": "ios",
        "buffer": {"name": "BUF6", "size-kib": 512, "max-size-bytes": 1500, "mode": "linear"},
        "point": {
            "name": "POINT6",
            "family": "ipv6",
            "switch-path": "cef",
            "interface": "GigabitEthernet0/1",
            "direction": "in",
        },
        "association": {"point": "POINT6", "buffer": "BUF6"},
    }
    round_trip("ios", source, expected)


def test_iosxe_epc_candidate_and_command_order_variation():
    expected = {
        "profile": "iosxe",
        "capture": {
            "name": "LAB-CAP",
            "interface": "GigabitEthernet0/0/0",
            "direction": "both",
            "match": {
                "family": "ipv4",
                "protocol": "icmp",
                "source": {"kind": "any"},
                "destination": {"kind": "any"},
            },
            "buffer": {"mode": "circular", "size-mb": 10},
        },
    }
    source = research("iosxe", "iosxe-packet-capture-epc")
    round_trip("iosxe", source, expected)
    reordered = """monitor capture LAB-CAP buffer linear size 1
monitor capture LAB-CAP match ipv4 protocol tcp host 192.0.2.10 198.51.100.0/24
monitor capture LAB-CAP interface GigabitEthernet 0/0/1 in
"""
    variant = deepcopy(expected)
    variant["capture"].update(
        {
            "interface": "GigabitEthernet0/0/1",
            "direction": "in",
            "match": {
                "family": "ipv4",
                "protocol": "tcp",
                "source": {"kind": "host", "address": "192.0.2.10"},
                "destination": {"kind": "prefix", "prefix": "198.51.100.0/24"},
            },
            "buffer": {"mode": "linear", "size-mb": 1},
        }
    )
    round_trip("iosxe", reordered, variant)


def test_sdwan_v4_filter_and_ipv6_bidirectional_and_ingress_candidates():
    v4 = {
        "profile": "iosxe_sdwan",
        "capture": {
            "name": "cedge_flow",
            "match": {
                "family": "ipv4",
                "source": {"kind": "prefix", "prefix": "192.0.2.0/24"},
                "destination": {"kind": "host", "address": "198.51.100.10"},
            },
        },
    }
    v6_both = {
        "profile": "iosxe_sdwan",
        "capture": {
            "name": "edge6",
            "interface": "GigabitEthernet 3",
            "direction": "both",
            "match": {
                "family": "ipv6",
                "protocol": "tcp",
                "source": {"kind": "host", "address": "2001:db8:34::10"},
                "destination": {"kind": "host", "address": "2001:db8:62::20"},
                "bidirectional": True,
            },
        },
    }
    v6_in = {
        "profile": "iosxe_sdwan",
        "capture": {
            "name": "path6",
            "interface": "GigabitEthernet 4",
            "direction": "in",
            "match": {
                "family": "ipv6",
                "source": {"kind": "prefix", "prefix": "2001:db8:34::/64"},
                "destination": {"kind": "prefix", "prefix": "2001:db8:62::/64"},
            },
        },
    }
    for case_id, expected in (
        ("iosxe-sdwan-capture-filter-v4-source-host", v4),
        ("iosxe-sdwan-capture-filter-v6-host-bidirectional", v6_both),
        ("iosxe-sdwan-capture-filter-v6-ingress", v6_in),
    ):
        source = research("iosxe_sdwan", case_id)
        rendered = round_trip("iosxe_sdwan", source, expected)
        assert all(word not in rendered.lower() for word in (" start", " stop", " export"))


def test_capture_syntax_cannot_cross_profile_boundaries():
    ios = research("ios", "ios-epc-buffer-and-point")
    xe = research("iosxe", "iosxe-packet-capture-epc")
    sdwan = research("iosxe_sdwan", "iosxe-sdwan-capture-filter-v4-source-host")
    for profile, text in (("iosxe", ios), ("iosxe_sdwan", xe), ("ios", sdwan), ("iosxe", sdwan)):
        with pytest.raises(ConfigError):
            parse_capture_plan(profile, text)


def test_iosxe_named_setup_points_and_duration_round_trip_without_lifecycle_commands():
    source = """monitor capture IN1 interface GigabitEthernet 1 in
monitor capture IN1 match ipv4 host 192.0.2.53 host 198.51.100.10
monitor capture IN1 buffer circular size 5
monitor capture IN1 limit duration 60
monitor capture OUT2 interface GigabitEthernet 2 out
monitor capture OUT2 match ipv4 host 192.0.2.53 host 198.51.100.10
monitor capture OUT2 buffer circular size 10
monitor capture OUT2 limit duration 60
monitor capture REV2 interface GigabitEthernet 2 in
monitor capture REV2 match ipv4 host 198.51.100.10 host 192.0.2.53
monitor capture REV2 buffer circular size 5
monitor capture REV2 limit duration 60
"""
    parsed = parse_capture_plan("iosxe", source)
    assert [item["name"] for item in parsed["captures"]] == ["IN1", "OUT2", "REV2"]
    assert [item["direction"] for item in parsed["captures"]] == ["in", "out", "in"]
    assert [item["buffer"]["size-mb"] for item in parsed["captures"]] == [5, 10, 5]
    assert all(item["duration-seconds"] == 60 for item in parsed["captures"])
    rendered = render_capture_plan("iosxe", parsed)
    assert parse_capture_plan("iosxe", rendered) == parsed
    assert "monitor capture IN1 start" not in rendered
    assert "monitor capture IN1 stop" not in rendered
    assert "monitor capture IN1 clear" not in rendered
    assert "no monitor capture IN1" not in rendered


def test_iosxe_duration_is_optional_and_bounded():
    source = """monitor capture IN1 interface GigabitEthernet 1 in
monitor capture IN1 match ipv4 host 192.0.2.53 host 198.51.100.10
monitor capture IN1 buffer circular size 5
"""
    parsed = parse_capture_plan("iosxe", source)
    assert "duration-seconds" not in parsed["capture"]
    for duration in ("0", "1000001", "999999999999"):
        with pytest.raises(ConfigError):
            parse_capture_plan("iosxe", source + f"monitor capture IN1 limit duration {duration}\n")


def test_iosxe_acl_filter_alternative_round_trips():
    source = """monitor capture WEB interface GigabitEthernet 1 in
monitor capture WEB access-list v4acl
monitor capture WEB buffer circular size 5
monitor capture WEB limit duration 60
"""
    parsed = parse_capture_plan("iosxe", source)
    assert parsed["capture"]["access-list"] == "v4acl"
    assert "match" not in parsed["capture"]
    rendered = render_capture_plan("iosxe", parsed)
    assert "monitor capture WEB access-list v4acl\n" in rendered
    assert parse_capture_plan("iosxe", rendered) == parsed


@pytest.mark.parametrize(
    "source",
    [
        "monitor capture WEB interface GigabitEthernet 1 in\n"
        "monitor capture WEB access-list\n"
        "monitor capture WEB buffer circular size 5\n",
        "monitor capture WEB interface GigabitEthernet 1 in\n"
        "monitor capture WEB access-list 42\n"
        "monitor capture WEB buffer circular size 5\n",
        "monitor capture WEB interface GigabitEthernet 1 in\n"
        "monitor capture WEB access-list v4acl;reload\n"
        "monitor capture WEB buffer circular size 5\n",
        "monitor capture WEB interface GigabitEthernet 1 in\n"
        "monitor capture WEB access-list match\n"
        "monitor capture WEB buffer circular size 5\n",
        "monitor capture WEB interface GigabitEthernet 1 in\n"
        "monitor capture WEB access-list v4acl\n"
        "monitor capture WEB match ipv4 any any\n"
        "monitor capture WEB buffer circular size 5\n",
        "monitor capture WEB interface GigabitEthernet 1 in\n"
        "monitor capture WEB access-list v4acl\n"
        "monitor capture WEB access-list v4acl\n"
        "monitor capture WEB buffer circular size 5\n",
    ],
)
def test_iosxe_acl_filter_rejects_malformed_or_conflicting_input(source):
    with pytest.raises(ConfigError):
        parse_capture_plan("iosxe", source)


def test_acl_filter_reference_is_supported_on_managed_xe_but_excludes_inline_match():
    managed = parse_capture_plan("iosxe_sdwan", "monitor capture WEB access-list v4acl\n")
    assert managed["capture"] == {"name": "WEB", "access-list": "v4acl"}
    parsed = parse_capture_plan(
        "iosxe",
        "monitor capture WEB interface GigabitEthernet 1 in\n"
        "monitor capture WEB access-list v4acl\n"
        "monitor capture WEB buffer circular size 5\n",
    )
    malformed = deepcopy(parsed)
    malformed["capture"]["match"] = {
        "family": "ipv4",
        "source": {"kind": "any"},
        "destination": {"kind": "any"},
    }
    with pytest.raises(ConfigError):
        render_capture_plan("iosxe", malformed)


@pytest.mark.parametrize(
    "native",
    [
        "monitor capture point start LABPOINT\n",
        "monitor capture point stop LABPOINT\n",
        "monitor capture buffer LABBUF export tftp://192.0.2.1/file.pcap\n",
        "monitor capture LAB-CAP start\n",
        "monitor capture LAB-CAP stop\n",
        "monitor capture LAB-CAP export bootflash:capture.pcap\n",
        "monitor capture LAB-CAP match ipv4 protocol icmp any any\nmonitor capture LAB-CAP start\n",
        "monitor capture buffer LABBUF size 256 max-size 192 circular\nmonitor capture point ip cef P GigabitEthernet0/1 both\nmonitor capture point associate P LABBUF\nmonitor capture point start P\n",
    ],
)
def test_activation_export_and_capture_data_commands_are_rejected(native):
    for profile in ("ios", "iosxe", "iosxe_sdwan"):
        with pytest.raises(ConfigError):
            parse_capture_plan(profile, native)


@pytest.mark.parametrize("trailer", ["end\n", "commit\n", "exit\n", "!\n", "! ignored separator\n"])
def test_inspector_dropped_trailers_are_rejected(trailer):
    source = research("ios", "ios-epc-buffer-and-point") + trailer
    with pytest.raises(ConfigError):
        parse_capture_plan("ios", source)


def test_ios_rejects_duplicate_or_mismatched_point_association():
    source = research("ios", "ios-epc-buffer-and-point")
    with pytest.raises(ConfigError):
        parse_capture_plan("ios", source + "monitor capture point associate LABPOINT OTHER\n")
    with pytest.raises(ConfigError):
        parse_capture_plan(
            "ios", source.replace("associate LABPOINT LABBUF", "associate OTHER LABBUF")
        )


@pytest.mark.parametrize(
    ("profile", "native"),
    [
        ("ios", "monitor capture buffer BUF size zero max-size 192 circular\n"),
        ("ios", "monitor capture buffer BUF size " + ("9" * 10000) + " max-size 192 circular\n"),
        (
            "ios",
            "monitor capture buffer BUF size 256 max-size 192 circular\n"
            "monitor capture point ip process-switched P FastEthernet0/1 both\n"
            "monitor capture point associate P BUF\n",
        ),
        (
            "iosxe",
            "monitor capture X interface GigabitEthernet0/1 both\n"
            "monitor capture X match ipv6 host 192.0.2.10 any\n"
            "monitor capture X buffer circular size 10\n",
        ),
        (
            "iosxe_sdwan",
            "monitor capture X match ipv6 protocol tcp host 2001:db8::1 host 192.0.2.1 bidirectional\n",
        ),
        (
            "iosxe_sdwan",
            "monitor capture X interface GigabitEthernet 3 both match ipv6 host 2001:db8::1 host 2001:db8::2 bidirectional extra\n",
        ),
        ("iosxe_sdwan", "monitor capture X match ipv4 192.0.2.1/24 any\n"),
    ],
)
def test_malformed_or_noncanonical_capture_input_fails_closed(profile, native):
    with pytest.raises(ConfigError):
        parse_capture_plan(profile, native)


def test_render_rejects_malformed_models_and_profile_mismatch():
    valid = parse_capture_plan(
        "iosxe_sdwan", research("iosxe_sdwan", "iosxe-sdwan-capture-filter-v4-source-host")
    )
    malformed = [
        {"profile": ["iosxe_sdwan"], "capture": {}},
        {
            "profile": "iosxe_sdwan",
            "capture": {"name": "x", "match": {"family": [], "source": {}, "destination": {}}},
        },
        {
            "profile": "iosxe_sdwan",
            "capture": {
                "name": "x",
                "match": {
                    "family": "ipv4",
                    "source": {"kind": "host", "address": "2001:db8::1"},
                    "destination": {"kind": "any"},
                },
            },
        },
    ]
    for candidate in malformed:
        with pytest.raises(ConfigError):
            render_capture_plan("iosxe_sdwan", candidate)
    bad_interface = deepcopy(valid)
    bad_interface["capture"]["interface"] = "GigabitEthernet\n3"
    with pytest.raises(ConfigError):
        render_capture_plan("iosxe_sdwan", bad_interface)
    with pytest.raises(ConfigError):
        render_capture_plan("ios", valid)
