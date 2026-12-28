import pytest

from opennv_rosetta import (
    ROOT,
    ConfigError,
    parse,
    parse_xr_session,
    render_xr_session,
    translate,
)
from opennv_rosetta.references import check_references

SOURCE = """route-policy LAB-IN
 pass
end-policy
route-policy LAB-OUT
 pass
end-policy
router bgp 64512
 bgp router-id 192.0.2.10
 bgp graceful-restart
 neighbor 192.0.2.2
  remote-as 64513
  address-family ipv4 unicast
   route-policy LAB-IN in
   route-policy LAB-OUT out
   maximum-prefix 3000 90 warning-only
  !
 !
commit
"""


def test_iosxr_neighbor_af_policies_maximum_prefix_and_gr_are_typed():
    session = parse_xr_session(SOURCE)
    device = session.candidate[ROOT]
    bgp = device["routing"]["bgp"]
    assert bgp["config"]["iosxr-graceful-restart"] is True
    row = bgp["neighbor"][0]["neighbor-afi-safi"][0]
    assert row["profile"] == "iosxr"
    assert row["config"]["route-policy-in"] == "LAB-IN"
    assert row["config"]["route-policy-out"] == "LAB-OUT"
    assert row["config"]["peer-controls"] == {
        "profile": "iosxr",
        "maximum-prefix": 3000,
        "threshold-percent": 90,
        "warning-only": True,
    }
    assert check_references(session.candidate) == ()


def test_iosxr_maximum_prefix_and_timer_upper_bounds_round_trip():
    text = (
        "router bgp 64512\n neighbor 192.0.2.2\n  remote-as 64513\n"
        "  address-family ipv4 unicast\n"
        "   maximum-prefix 4294967295 100 restart 65535\n"
    )
    candidate = parse("iosxr", text)
    controls = candidate[ROOT]["routing"]["bgp"]["neighbor"][0]["neighbor-afi-safi"][0]["config"][
        "peer-controls"
    ]
    assert controls["maximum-prefix"] == 4294967295
    assert controls["threshold-percent"] == 100
    assert controls["restart-minutes"] == 65535
    assert parse("iosxr", translate("iosxr", candidate)) == candidate


def test_iosxr_session_renderer_preserves_exact_explicit_commit_boundary():
    session = parse_xr_session(SOURCE.replace("commit\n", "commit\r\n"))
    assert session.boundary == "commit\r\n"
    rendered = render_xr_session(session)
    assert rendered.endswith("commit\r\n")
    assert parse_xr_session(rendered) == session
    with pytest.raises(ConfigError):
        parse("iosxr", SOURCE)


@pytest.mark.parametrize(
    "command",
    [
        "maximum-prefix 0",
        "maximum-prefix 100 101",
        "maximum-prefix 100 restart 0",
        "maximum-prefix 4294967296",
        "maximum-prefix 100 101 warning-only",
        "maximum-prefix 100 80 warning-only restart 2",
        "route-policy OTHER sideways",
    ],
)
def test_invalid_xr_af_limit_and_policy_commands_rejected(command):
    text = (
        "router bgp 64512\n neighbor 192.0.2.2\n  remote-as 64513\n"
        "  address-family ipv4 unicast\n   " + command + "\n"
    )
    with pytest.raises(ConfigError):
        parse("iosxr", text)


def test_xr_af_policy_reference_and_typed_edits_are_checked():
    missing = parse(
        "iosxr",
        "router bgp 64512\n neighbor 192.0.2.2\n  remote-as 64513\n"
        "  address-family ipv4 unicast\n   route-policy MISSING in\n",
    )
    assert [issue.code for issue in check_references(missing)] == ["bgp-route-policy"]

    candidate = parse_xr_session(SOURCE).candidate
    peer = candidate[ROOT]["routing"]["bgp"]["neighbor"][0]
    peer["neighbor-afi-safi"][0]["config"]["peer-controls"]["maximum-prefix"] = 0
    with pytest.raises(ConfigError):
        translate("iosxr", candidate)


@pytest.mark.parametrize("target", ["ios", "iosxe", "iosxe_sdwan", "nxos", "sonic", "vyos"])
def test_iosxr_global_graceful_restart_rejects_cross_profile_translation(target):
    candidate = parse_xr_session(SOURCE).candidate
    with pytest.raises(ConfigError):
        translate(target, candidate)


@pytest.mark.parametrize(
    "boundary",
    [
        "commit\x1c",
        "commit\v",
        "commit\r",
        "commit\u2028",
        "commit\ncommit\n",
        "abort\n",
        "commit replace\n",
    ],
)
def test_session_render_rejects_control_separators_and_non_plain_boundaries(boundary):
    from opennv_rosetta.session import XRSession

    data = parse("iosxr", "hostname LAB\n")
    with pytest.raises(ConfigError):
        render_xr_session(XRSession(data, boundary))
    with pytest.raises(ConfigError):
        parse_xr_session("hostname LAB\n" + boundary)


def test_session_render_refuses_bare_commit_from_empty_model():
    from opennv_rosetta.session import XRSession

    with pytest.raises(ConfigError):
        render_xr_session(XRSession({ROOT: {}}, "commit\n"))
