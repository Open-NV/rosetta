"""Named RADIUS server membership on IOS and autonomous IOS XE."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, translate
from opennv_rosetta import parse as parse_device
from opennv_rosetta.aaa_servers import parse, render

ROOT = Path(__file__).parents[2]


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_explicit_named_group_members_round_trip_in_order(profile):
    source = (
        "radius server RAD-A\n"
        " address ipv4 192.0.2.61 auth-port 1812 acct-port 1813\n"
        "!\n"
        "radius server RAD-B\n"
        " address ipv4 192.0.2.62 auth-port 1912 acct-port 1913\n"
        "!\n"
        "aaa group server radius AUTH-GROUP\n"
        " server name RAD-B\n"
        " server name RAD-A\n"
    )
    typed = parse(profile, source)
    assert typed.groups[0].members == ("RAD-B", "RAD-A")
    assert render(profile, typed.data()) == source

    device = parse_device(profile, source)
    assert translate(profile, device) == source


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_research_group_records_reproduce_through_public_api(profile):
    records = json.loads(
        (ROOT / "fixtures/research" / f"{profile}.json").read_text(encoding="utf-8")
    )
    selected = [row for row in records if "-radius-group-" in row["id"]]
    assert len(selected) >= 2
    for record in selected:
        device = parse_device(profile, record["native"])
        assert translate(profile, device) == record["native"]


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_named_server_must_be_declared_before_group_reference(profile):
    native = (
        "aaa group server radius AUTH-GROUP\n"
        " server name RAD-A\n"
        " server name RAD-B\n"
        "!\n"
        "radius server RAD-A\n address ipv4 192.0.2.71\n!\n"
        "radius server RAD-B\n address ipv4 192.0.2.72\n!\n"
    )
    with pytest.raises(ConfigError, match="prior server definition"):
        parse(profile, native)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_previously_accepted_plain_named_member_keeps_its_native_form(profile):
    native = (
        "radius server RAD-A\n address ipv4 192.0.2.61\n!\n"
        "aaa group server radius AUTH-GROUP\n server RAD-A\n"
    )
    typed = parse(profile, native)
    assert typed.groups[0].members == ("RAD-A",)
    assert typed.groups[0].named_members == ()
    assert render(profile, typed.data()) == native
    assert translate(profile, parse_device(profile, native)) == native


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_mixed_old_and_explicit_named_member_forms_preserve_each_member(profile):
    native = (
        "radius server RAD-A\n address ipv4 192.0.2.61\n!\n"
        "radius server RAD-B\n address ipv4 192.0.2.62\n!\n"
        "aaa group server radius AUTH-GROUP\n"
        " server RAD-A\n"
        " server name RAD-B\n"
    )
    typed = parse(profile, native)
    assert typed.groups[0].members == ("RAD-A", "RAD-B")
    assert typed.groups[0].named_members == ("RAD-B",)
    assert render(profile, typed.data()) == native


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_candidate_and_typed_data_preserve_named_member_subset_order(profile):
    native = (
        "radius server RAD-A\n address ipv4 192.0.2.61\n!\n"
        "radius server RAD-B\n address ipv4 192.0.2.62\n!\n"
        "aaa group server radius AUTH-GROUP\n"
        " server name RAD-B\n"
        " server RAD-A\n"
    )
    typed = parse(profile, native)
    group = typed.candidate()["group"][0]
    assert group["member"] == ["RAD-B", "RAD-A"]
    assert group["named-member"] == ["RAD-B"]
    assert parse(profile, render(profile, typed.candidate())) == typed


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "native",
    [
        "radius server RAD-A\n address ipv4 192.0.2.1\n!\n"
        "aaa group server radius AUTH-GROUP\n server name RAD-A\n server name RAD-A\n",
        "radius server RAD-A\n address ipv4 192.0.2.1\n!\n"
        "aaa group server radius AUTH-GROUP\n server name RAD-A\n server 192.0.2.1\n",
        "aaa group server radius AUTH-GROUP\n server name UNKNOWN\n",
        'radius server "RAD-A"\n address ipv4 192.0.2.1\n!\n'
        'aaa group server radius AUTH-GROUP\n server name "RAD-A"\n',
        "radius server RAD-A\n address ipv4 192.0.2.1\n key <secret>\n!\n"
        "aaa group server radius AUTH-GROUP\n server name RAD-A\n",
    ],
)
def test_duplicate_undefined_quoted_or_secret_bearing_names_fail_closed(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize(
    "profile,native",
    [
        (
            "iosxe_sdwan",
            "radius server RAD-A\n address ipv4 192.0.2.1\n!\n"
            "aaa group server radius AUTH-GROUP\n server name RAD-A\n",
        ),
        (
            "iosxr",
            "radius-server host 192.0.2.1\n"
            "aaa group server radius AUTH-GROUP\n server name RAD-A\n",
        ),
        (
            "eos",
            "radius-server host 192.0.2.1\n"
            "aaa group server radius AUTH-GROUP\n server name RAD-A\n",
        ),
    ],
)
def test_named_member_keyword_is_scoped_to_autonomous_ios_and_iosxe(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize(
    "profile,native",
    [
        (
            "eos",
            "radius-server host 192.0.2.81\n"
            "aaa group server radius AUTH-GROUP\n"
            " server 192.0.2.81\n",
        ),
        (
            "iosxr",
            "radius-server host 192.0.2.82 auth-port 1812 acct-port 1813\n"
            "aaa group server radius AUTH-GROUP\n"
            " server-private 192.0.2.82 auth-port 1812 acct-port 1813\n",
        ),
    ],
)
def test_existing_plain_member_forms_for_other_profiles_stay_unchanged(profile, native):
    typed = parse(profile, native)
    assert "server name" not in render(profile, typed.data())
    if profile == "eos":
        assert typed.groups[0].members == ("192.0.2.81",)
    else:
        (member,) = typed.xr_radius["radius-group"][0]["radius-member"]
        assert (member["scope"], member["address"]) == ("private", "192.0.2.82")
        assert "server-private 192.0.2.82 auth-port 1812 acct-port 1813" in render(profile, typed)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_named_member_marker_subset_must_be_ordered_and_refer_to_named_endpoints(profile):
    native = (
        "radius server RAD-A\n address ipv4 192.0.2.91\n!\n"
        "radius server RAD-B\n address ipv4 192.0.2.92\n!\n"
        "aaa group server radius AUTH-GROUP\n server RAD-A\n server name RAD-B\n"
    )
    typed = parse(profile, native)
    data = typed.data()
    data["groups"][0]["named_members"] = ("RAD-B", "RAD-A")
    with pytest.raises(ConfigError):
        render(profile, data)
