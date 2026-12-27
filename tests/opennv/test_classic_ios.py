"""Classic IOS NETCONF access and OSPF per-prefix LFA tests."""

import pytest

from opennv_rosetta import ConfigError, check_device, merge, parse, translate
from opennv_rosetta.model import ROOT


def device(native):
    return parse("ios", native)[ROOT]


def config(native):
    return device(native)["system"]["config"]


def round_trip(native):
    candidate = parse("ios", native)
    assert parse("ios", translate("ios", candidate)) == candidate
    return candidate


@pytest.mark.parametrize(
    "native",
    [
        "ip ssh version 2\nnetconf ssh\n",
        (
            "ip ssh version 2\n"
            "access-list 90 permit 192.0.2.0 0.0.0.255\n"
            "netconf ssh acl 90\n"
            "netconf lock-time 60\n"
            "netconf max-sessions 8\n"
            "netconf max-message 65536\n"
        ),
        "router ospf 10\n fast-reroute per-prefix enable prefix-priority high\n",
        "router ospf 10\n fast-reroute per-prefix enable area 0 prefix-priority low\n",
        "interface Ethernet0/0\n ip ospf fast-reroute per-prefix candidate disable\n",
        "router ospf 10\n fast-reroute per-prefix remote-lfa area 0 tunnel mpls-ldp\n",
    ],
)
def test_documented_ios_native_examples_round_trip(native):
    round_trip(native)


def test_netconf_sshv2_enable_is_a_presence_container_and_keeps_ssh_version():
    system = config("ip ssh version 2\nnetconf ssh\n")
    assert system["ssh-version"] == 2
    assert system["ios-netconf"] == {}


def test_netconf_acl_and_resource_limits_are_preserved():
    system = config(
        "ip ssh version 2\n"
        "access-list 90 permit 192.0.2.0 0.0.0.255\n"
        "netconf ssh acl 90\n"
        "netconf lock-time 60\n"
        "netconf max-sessions 8\n"
        "netconf max-message 65536\n"
    )
    assert system["ios-netconf"] == {
        "access-list": 90,
        "lock-time": 60,
        "max-sessions": 8,
        "max-message": 65536,
    }


@pytest.mark.parametrize(
    ("command", "minimum", "maximum"),
    [
        ("netconf ssh acl {value}", 1, 99),
        ("netconf lock-time {value}", 1, 300),
        ("netconf max-sessions {value}", 4, 16),
        ("netconf max-message {value}", 1, 2147483),
    ],
)
def test_netconf_numeric_ranges_are_inclusive(command, minimum, maximum):
    prefix = (
        "netconf ssh\n"
        if "acl" not in command
        else "access-list {value} permit 192.0.2.0 0.0.0.255\n"
    )
    for value in (minimum, maximum):
        round_trip(prefix.format(value=value) + command.format(value=value) + "\n")
    for value in (minimum - 1, maximum + 1):
        with pytest.raises(ConfigError):
            parse("ios", prefix.format(value=value) + command.format(value=value) + "\n")


def test_netconf_acl_selector_is_bounded():
    with pytest.raises(ConfigError):
        parse("ios", "netconf ssh acl 100\n")


def test_netconf_conflicting_duplicate_acl_is_rejected():
    with pytest.raises(ConfigError):
        parse("ios", "netconf ssh acl 90\nnetconf ssh acl 91\n")


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("fast-reroute per-prefix enable prefix-priority high", {"prefix-priority": "high"}),
        (
            "fast-reroute per-prefix remote-lfa area 0 tunnel mpls-ldp",
            None,
        ),
    ],
)
def test_ospf_process_lfa_global_or_area_scope(command, expected):
    model = round_trip(f"router ospf 10\n {command}\n")
    process = next(row for row in model[ROOT]["routing"]["ospfv2-process"] if row["id"] == "10")
    if expected is not None:
        assert process["ios-lfa"] == expected
    else:
        assert process["ios-lfa"]["ios-lfa-area"] == [{"area-id": 0, "remote-tunnel": "mpls-ldp"}]


def test_ospf_lfa_global_and_multiple_area_controls_remain_separate():
    native = (
        "router ospf 10\n"
        " fast-reroute per-prefix enable prefix-priority high\n"
        " fast-reroute per-prefix enable area 0 prefix-priority low\n"
        " fast-reroute per-prefix remote-lfa area 7 tunnel mpls-ldp\n"
    )
    process = round_trip(native)[ROOT]["routing"]["ospfv2-process"][0]
    assert process["ios-lfa"]["prefix-priority"] == "high"
    assert process["ios-lfa"]["ios-lfa-area"] == [
        {"area-id": 0, "prefix-priority": "low"},
        {"area-id": 7, "remote-tunnel": "mpls-ldp"},
    ]


@pytest.mark.parametrize(
    ("command", "leaf", "expected"),
    [
        ("ip ospf fast-reroute per-prefix candidate", "candidate", True),
        ("ip ospf fast-reroute per-prefix candidate disable", "candidate", False),
        ("ip ospf fast-reroute per-prefix protection", "protection", True),
        ("ip ospf fast-reroute per-prefix protection disable", "protection", False),
    ],
)
def test_interface_lfa_candidate_and_protection_are_independent(command, leaf, expected):
    model = round_trip(f"interface Ethernet0/0\n {command}\n")
    row = model[ROOT]["interfaces"]["interface"][0]["config"]["ios-ospf-lfa"]
    assert row[leaf] is expected


@pytest.mark.parametrize(
    "native",
    [
        "router ospf 10\n fast-reroute per-prefix enable prefix-priority medium\n",
        "router ospf 10\n fast-reroute per-prefix enable area 4294967296 prefix-priority low\n",
        "router ospf 10\n fast-reroute per-prefix remote-lfa area 0 tunnel gre\n",
        "interface Ethernet0/0\n ip ospf fast-reroute per-prefix alternate\n",
        "ip ssh version 1\nnetconf ssh\n",
    ],
)
def test_unsupported_lfa_or_ssh_selector_rejected(native):
    with pytest.raises(ConfigError):
        parse("ios", native)


def test_conflicting_global_lfa_priority_is_rejected():
    with pytest.raises(ConfigError):
        parse(
            "ios",
            "router ospf 10\n"
            " fast-reroute per-prefix enable prefix-priority high\n"
            " fast-reroute per-prefix enable prefix-priority low\n",
        )


def test_conflicting_same_area_lfa_control_is_rejected():
    with pytest.raises(ConfigError):
        parse(
            "ios",
            "router ospf 10\n"
            " fast-reroute per-prefix enable area 0 prefix-priority high\n"
            " fast-reroute per-prefix enable area 0 prefix-priority low\n",
        )


def test_wrong_profile_rejects_classic_ios_specific_config():
    for profile in ("nxos", "iosxr", "eos"):
        with pytest.raises(ConfigError):
            parse(profile, "netconf ssh\n")
        with pytest.raises(ConfigError):
            parse(profile, "router ospf 10\n fast-reroute per-prefix enable prefix-priority high\n")


def test_ios_netconf_candidate_cannot_translate_to_other_profile():
    candidate = parse("ios", "netconf ssh\n")
    with pytest.raises(ConfigError):
        translate("nxos", candidate)


def test_merge_keeps_netconf_and_ospf_area_settings_without_flattening():
    netconf = parse("ios", "ip ssh version 2\nnetconf ssh acl 90\n")
    ospf = parse(
        "ios",
        "router ospf 10\n fast-reroute per-prefix enable area 0 prefix-priority high\n",
    )
    merged = merge(ospf, netconf)
    system = merged[ROOT]["system"]["config"]
    process = merged[ROOT]["routing"]["ospfv2-process"][0]
    assert system["ios-netconf"] == {"access-list": 90}
    assert system["ssh-version"] == 2
    assert process["ios-lfa"]["ios-lfa-area"] == [{"area-id": 0, "prefix-priority": "high"}]
    assert parse("ios", translate("ios", merged)) == merged


def test_merge_rejects_cross_profile_netconf_candidate():
    ios = parse("ios", "netconf ssh\n")
    nxos = parse("nxos", "feature ospf\n")
    with pytest.raises(ConfigError):
        merge(ios, nxos)


def test_service_dependencies_are_checked_on_complete_input():
    text = "netconf ssh acl 90\n"
    report = check_device("ios", text)
    assert not report.passed_offline_checks
    assert {issue.code for issue in report.candidate.unresolved} == {
        "ios-netconf-acl",
        "ios-netconf-ssh-version",
    }
    text = "ip ssh version 2\naccess-list 90 permit 192.0.2.0 0.0.0.255\n" + text
    report = check_device("ios", text, readback=text)
    assert report.comparison == "identical"
    assert not report.candidate.unresolved
    assert report.candidate.issues == ("ios-netconf-access-review-required",)
    assert not report.passed_offline_checks
    rendered = translate("ios", parse("ios", text))
    assert rendered.index("access-list 90 permit") < rendered.index("netconf ssh acl 90")


def test_no_implicit_conversion_or_change_to_service_access():
    ios = parse("ios", "netconf ssh acl 72\n")
    with pytest.raises(ConfigError):
        merge(parse("ios", "netconf ssh acl 22\n"), ios)
    with pytest.raises(ConfigError):
        merge(parse("iosxe", "netconf-yang\n"), ios)
    for platform in ("iosxe", "iosxe_sdwan", "eos", "nxos", "iosxr", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            translate(platform, ios)


def test_same_area_merge_combines_controls_and_preserves_different_area():
    original = parse(
        "ios", "router ospf 42\n fast-reroute per-prefix enable area 12 prefix-priority high\n"
    )
    changes = parse(
        "ios",
        "router ospf 42\n fast-reroute per-prefix remote-lfa area 0.0.0.12 tunnel mpls-ldp\n fast-reroute per-prefix enable area 5 prefix-priority low\n",
    )
    combined = merge(changes, original)
    rows = combined[ROOT]["routing"]["ospfv2-process"][0]["ios-lfa"]["ios-lfa-area"]
    assert rows == [
        {"area-id": 12, "prefix-priority": "high", "remote-tunnel": "mpls-ldp"},
        {"area-id": 5, "prefix-priority": "low"},
    ]
    assert round_trip(translate("ios", combined)) == combined


@pytest.mark.parametrize(
    "native",
    [
        "netconf max-sessions 5",
        "netconf ssh\nnetconf max-sessions 4\nnetconf max-sessions 5",
        "router ospf 1\n fast-reroute per-prefix enable tunnel mpls-ldp",
        "router ospf 2\n fast-reroute per-prefix remote-lfa prefix-priority high",
        "router ospf 3\n fast-reroute per-prefix enable area 0.0.0.7 prefix-priority high\n fast-reroute per-prefix enable area 7 prefix-priority high",
        "interface Gi0/1\n switchport\n ip ospf fast-reroute per-prefix candidate disable",
        "interface Gi0/1\n ip ospf fast-reroute per-prefix protection\n ip ospf fast-reroute per-prefix protection disable",
    ],
)
def test_reject_ambiguous_limits_scopes_and_combinations(native):
    with pytest.raises(ConfigError):
        parse("ios", native)
