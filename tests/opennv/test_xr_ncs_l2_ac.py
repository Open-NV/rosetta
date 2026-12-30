"""NCS 6000 IOS XR 7.0's Layer 2 dot1q VLAN attachment-circuit form."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

PROFILE = "iosxr"
NCS_L2_AC = """interface GigabitEthernet0/0/0/0.1 l2transport
 dot1q vlan 20
"""


def test_ncs6k_l2_ac_round_trips_the_documented_spelling():
    model = parse(PROFILE, NCS_L2_AC)
    report = check_device(PROFILE, NCS_L2_AC)
    assert not report.candidate.passed
    assert "xr-ncs6k-attachment-platform-and-release-review-required" in report.candidate.issues
    config = model[ROOT]["interfaces"]["interface"][0]["config"]
    assert config["xr-efp"] == {
        "match": "dot1q",
        "outer-id": 20,
        "ncs6k-dot1q-vlan": True,
    }
    rendered = translate(PROFILE, model)
    assert "interface GigabitEthernet0/0/0/0.1 l2transport" in rendered
    assert " dot1q vlan 20" in rendered
    assert " encapsulation dot1q 20" not in rendered
    assert parse(PROFILE, rendered) == model


def test_modern_l2_efp_spelling_remains_distinct():
    source = "interface GigabitEthernet0/0/0/0.1 l2transport\n encapsulation dot1q 20\n"
    model = parse(PROFILE, source)
    config = model[ROOT]["interfaces"]["interface"][0]["config"]
    assert config["xr-efp"] == {"match": "dot1q", "outer-id": 20}
    assert " encapsulation dot1q 20" in translate(PROFILE, model)
    assert parse(PROFILE, translate(PROFILE, model)) == model


@pytest.mark.parametrize(
    "source",
    [
        "interface GigabitEthernet0/0/0/0.1 l2transport\n dot1q vlan 0\n",
        "interface GigabitEthernet0/0/0/0.1 l2transport\n dot1q vlan 4095\n",
        "interface GigabitEthernet0/0/0/0.1 l2transport\n dot1q vlan 20\n dot1q vlan 21\n",
        "interface GigabitEthernet0/0/0/0.1 l2transport\n dot1q vlan 20\n encapsulation dot1q 20\n",
    ],
)
def test_ncs6k_form_requires_one_valid_vlan_on_explicit_l2transport(source):
    with pytest.raises(ConfigError):
        parse(PROFILE, source)


def test_l3_legacy_spelling_without_l2transport_remains_routed():
    source = "interface GigabitEthernet0/0/0/1.120\n dot1q vlan 120\n ipv4 address 192.0.2.1/24\n"
    model = parse(PROFILE, source)
    config = model[ROOT]["interfaces"]["interface"][0]["config"]
    assert config["dot1q"] == {"outer-id": 120, "xr-legacy": True}
    assert " dot1q vlan 120" in translate(PROFILE, model)
    assert "ncs6k-dot1q-vlan" not in config.get("xr-efp", {})


def test_ncs6k_marker_rejects_mixed_wildcard_and_fixed_inner_tag():
    model = parse(PROFILE, NCS_L2_AC.removesuffix("commit\n"))
    config = model[ROOT]["interfaces"]["interface"][0]["config"]
    config["xr-efp"].update({"inner-id": 200, "ncs6k-inner-any": True})
    with pytest.raises(ConfigError):
        translate(PROFILE, model)


@pytest.mark.parametrize("selector", ["1", "4094", "120 vlan 1", "120 vlan 4094", "120 vlan any"])
@pytest.mark.parametrize(
    "name", ["Bundle-Ether7.0", "TenGigE0/2/0/4.4095", "GigabitEthernet0/0/0/0.120"]
)
def test_ncs6k_attachment_variants(name, selector):
    from opennv_rosetta import parse_xr_session, render_xr_session

    text = f"interface {name} l2transport\n dot1q vlan {selector}\n"
    model = parse(PROFILE, text)
    assert text in translate(PROFILE, model)
    assert parse(PROFILE, translate(PROFILE, model)) == model
    session = parse_xr_session(text + " commit\n")
    assert session.candidate == model
    assert parse_xr_session(render_xr_session(session)) == session


@pytest.mark.parametrize(
    "selector",
    [
        "120 vlan 4095",
        "120 vlan 0",
        "120 vlan 10-12",
        "120 vlan any exact",
        "120\n rewrite ingress tag pop 1 symmetric",
        "120 vlan 1\n rewrite ingress tag pop 2 symmetric",
    ],
)
def test_ncs6k_out_of_scope_combinations(selector):
    with pytest.raises(ConfigError):
        parse(PROFILE, f"interface Bundle-Ether7.100 l2transport\n dot1q vlan {selector}\n")


@pytest.mark.parametrize("name", ["Bundle-Ether7.4096", "HundredGigE0/2/0/4.1"])
def test_ncs6k_attachment_requires_documented_scope(name):
    with pytest.raises(ConfigError):
        parse(PROFILE, f"interface {name} l2transport\n dot1q vlan 120\n")


def test_wildcard_inner_tag_overlaps_modern_and_ncs6k_matches():
    first = "interface Bundle-Ether7.100 l2transport\n dot1q vlan 120 vlan any\n!\n"
    for selector in [
        "dot1q vlan 120 vlan 13",
        "encapsulation dot1q 120 second-dot1q 20",
        "dot1q vlan 120",
    ]:
        second = f"interface Bundle-Ether7.200 l2transport\n {selector}\n"
        for text in [first + second, second + first]:
            with pytest.raises(ConfigError):
                parse(PROFILE, text)
