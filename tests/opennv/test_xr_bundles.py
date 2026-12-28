import pytest

from opennv_rosetta import ROOT, ConfigError, parse, parse_xr_session, translate
from opennv_rosetta.device_check import check_device


def test_xr_bundle_parent_lacp_members_and_commit_boundary_round_trip():
    source = """interface Bundle-Ether10
 description LAB-AGGREGATE
 bundle minimum-active links 2
!
interface TenGigE0/0/0/0
 bundle id 10 mode active
!
interface TenGigE0/0/0/1
 bundle id 10 mode passive
commit
"""
    session = parse_xr_session(source)
    assert session.boundary == "commit\n"
    device = session.candidate[ROOT]
    parents = {row["name"]: row["config"] for row in device["interfaces"]["interface"]}
    assert parents["Bundle-Ether10"]["iosxr-bundle"] == {
        "profile": "iosxr",
        "minimum-active-links": 2,
    }
    assert parents["TenGigE0/0/0/0"]["channel-group"] == {"id": 10, "mode": "active"}
    assert parents["TenGigE0/0/0/1"]["channel-group"] == {"id": 10, "mode": "passive"}
    rendered = translate("iosxr", session.candidate)
    assert "bundle minimum-active links 2" in rendered
    assert "bundle id 10 mode active" in rendered
    assert "bundle id 10 mode passive" in rendered
    assert not rendered.rstrip().endswith("commit")
    assert parse_xr_session(rendered + session.boundary) == session


@pytest.mark.parametrize("mode", ["active", "passive", "on"])
def test_xr_bundle_member_modes_round_trip(mode):
    session = parse_xr_session(
        f"interface GigabitEthernet0/0/0/0\n bundle id 12 mode {mode}\ncommit\n"
    )
    interface = session.candidate[ROOT]["interfaces"]["interface"][0]
    assert interface["config"]["channel-group"] == {"id": 12, "mode": mode}
    assert parse_xr_session(translate("iosxr", session.candidate) + session.boundary) == session


@pytest.mark.parametrize("minimum", [1, 2, 8, 64])
def test_xr_minimum_active_bounds_accept_documented_values(minimum):
    candidate = parse(
        "iosxr",
        f"interface Bundle-Ether10\n bundle minimum-active links {minimum}\n",
    )
    assert (
        candidate[ROOT]["interfaces"]["interface"][0]["config"]["iosxr-bundle"][
            "minimum-active-links"
        ]
        == minimum
    )


@pytest.mark.parametrize("minimum", [0, 65, 256])
def test_xr_minimum_active_rejects_invalid_values(minimum):
    with pytest.raises(ConfigError):
        parse("iosxr", f"interface Bundle-Ether10\n bundle minimum-active links {minimum}\n")


def test_xr_bundle_members_without_parent_remain_valid_partial_fragments():
    session = parse_xr_session("interface HundredGigE0/0/0/0\n bundle id 10 mode active\ncommit\n")
    assert parse_xr_session(translate("iosxr", session.candidate) + session.boundary) == session


def test_xr_parent_threshold_requires_matching_member_ids_when_members_are_present():
    with pytest.raises(ConfigError):
        parse(
            "iosxr",
            "interface Bundle-Ether10\n bundle minimum-active links 1\n"
            "interface TenGigE0/0/0/0\n bundle id 11 mode active\n",
        )


@pytest.mark.parametrize(
    "native",
    [
        "interface Bundle-Ether0\n bundle minimum-active links 1\n",
        "interface Bundle-Ether65536\n bundle minimum-active links 1\n",
        "interface TenGigE0/0/0/0\n bundle minimum-active links 1\n",
    ],
)
def test_xr_bundle_parent_scope_and_identifier_are_strict(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)


def test_xr_bundle_parent_settings_reject_cross_profile_translation():
    candidate = parse("iosxr", "interface Bundle-Ether10\n bundle minimum-active links 1\n")
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)
    with pytest.raises(ConfigError):
        parse("iosxe", "interface Bundle-Ether10\n bundle minimum-active links 1\n")


def test_xr_bundle_device_check_marks_physical_support_for_review():
    source = """interface Bundle-Ether10
 bundle minimum-active links 1
!
interface TenGigE0/0/0/0
 bundle id 10 mode active
commit
"""
    session = parse_xr_session(source)
    result = check_device("iosxr", source[:-7])
    assert not result.passed_offline_checks
    assert result.candidate.issues == ("iosxr-bundle-hardware-review-required",)
    assert translate("iosxr", session.candidate).endswith("!\n")


def test_second_xr_parent_can_keep_the_platform_default_threshold():
    native = """interface Bundle-Ether10
 bundle minimum-active links 1
interface Bundle-Ether11
 description Other Ethernet bundle
interface TenGigE0/0/0/1
 bundle id 11 mode active
"""
    candidate = parse("iosxr", native)
    assert parse("iosxr", translate("iosxr", candidate)) == candidate
    with pytest.raises(ConfigError):
        parse(
            "iosxr", "interface Bundle-Ether10\n bundle minimum-active links " + "9" * 5000 + "\n"
        )


def test_xr_bundle_maximum_active_hot_standby_and_non_revertive_round_trip():
    source = """interface Bundle-Ether20
 bundle minimum-active links 1
 bundle maximum-active links 1 hot-standby
 lacp non-revertive
!
interface HundredGigE0/0/0/1
 bundle id 20 mode active
!
interface FourHundredGigE0/0/0/2
 bundle id 20 mode passive
commit
"""
    session = parse_xr_session(source)
    assert session.boundary == "commit\n"
    parent = next(
        row["config"]["iosxr-bundle"]
        for row in session.candidate[ROOT]["interfaces"]["interface"]
        if row["name"] == "Bundle-Ether20"
    )
    assert parent == {
        "profile": "iosxr",
        "minimum-active-links": 1,
        "maximum-active-links": 1,
        "hot-standby": True,
        "lacp-non-revertive": True,
    }
    rendered = translate("iosxr", session.candidate)
    assert "bundle maximum-active links 1 hot-standby" in rendered
    assert "lacp non-revertive" in rendered
    assert parse_xr_session(rendered + session.boundary) == session
    assert not rendered.rstrip().endswith("commit")


@pytest.mark.parametrize(
    "native",
    [
        "interface Bundle-Ether10\n bundle maximum-active links 0\n",
        "interface Bundle-Ether10\n bundle maximum-active links 65\n",
        "interface Bundle-Ether10\n bundle maximum-active links 1 hot-standby\n bundle minimum-active links 2\n",
        "interface Bundle-Ether10\n bundle minimum-active links 2\n bundle maximum-active links 1\n",
        "interface Bundle-Ether10\n bundle minimum-active links 1\n bundle minimum-active links 2\n",
        "interface TenGigE0/0/0/0\n lacp non-revertive\n",
    ],
)
def test_xr_bundle_parent_extended_settings_reject_invalid_scope_or_conflicts(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)


@pytest.mark.parametrize(
    "line",
    [
        "bundle maximum-active links 2",
        "bundle maximum-active links 1 hot-standby",
        "lacp non-revertive",
        "no lacp non-revertive",
    ],
)
def test_xr_bundle_parent_settings_can_be_read_back_without_losing_commit(line):
    source = f"interface Bundle-Ether30\n {line}\ncommit\n"
    session = parse_xr_session(source)
    assert session.boundary == "commit\n"
    rendered = translate("iosxr", session.candidate)
    assert parse_xr_session(rendered + session.boundary) == session
    assert not rendered.rstrip().endswith("commit")


def test_xr_bundle_static_member_mode_on_remains_distinct_from_lacp_modes():
    source = "interface Bundle-Ether31\n bundle minimum-active links 1\ninterface GigabitEthernet0/0/0/0\n bundle id 31 mode on"
    candidate = parse("iosxr", source)
    member = next(
        row
        for row in candidate[ROOT]["interfaces"]["interface"]
        if row["name"].startswith("Gigabit")
    )
    assert member["config"]["channel-group"] == {"id": 31, "mode": "on"}
    assert parse("iosxr", translate("iosxr", candidate)) == candidate


@pytest.mark.parametrize(
    "interface",
    [
        "TwentyFiveGigE0/0/0/0",
        "FortyGigE0/0/0/0",
        "FourHundredGigE0/0/0/0",
        "HundredGigabitEthernet0/0/0/0",
    ],
)
def test_xr_bundle_membership_consistency_covers_high_speed_ethernet_types(interface):
    with pytest.raises(ConfigError):
        parse(
            "iosxr",
            "interface Bundle-Ether10\n bundle minimum-active links 1\n"
            f"interface {interface}\n bundle id 11 mode active\n",
        )
