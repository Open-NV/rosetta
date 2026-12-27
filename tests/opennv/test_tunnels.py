"""Strict offline projection tests for GRE tunnel interfaces."""

import json
from pathlib import Path

import pytest

from opennv_rosetta.model import ROOT, ConfigError, validate
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate


def device_interface(name, settings):
    return {
        ROOT: {
            "interfaces": {
                "interface": [{"name": name, "config": {"name": name, "ip-tunnel": settings}}]
            }
        }
    }


def round_trip(profile, native):
    candidate = parse(profile, native)
    rendered = translate(profile, candidate)
    assert parse(profile, rendered) == candidate
    return candidate, rendered


def test_ios_gre_interface_source_and_documented_options_round_trip():
    candidate, rendered = round_trip(
        "iosxe",
        "interface Tunnel12\n"
        " ip address 203.0.113.1 255.255.255.252\n"
        " tunnel source Loopback0\n"
        " tunnel destination 198.51.100.2\n"
        " tunnel mode gre ip\n"
        " tunnel path-mtu-discovery\n"
        " keepalive 10 3\n",
    )
    cfg = candidate[ROOT]["interfaces"]["interface"][0]["config"]
    assert cfg["ip-tunnel"] == {
        "profile": "iosxe",
        "mode": "gre-ipv4",
        "source-interface": "Loopback0",
        "destination": "198.51.100.2",
        "path-mtu-discovery": True,
        "keepalive": {"period": 10, "retries": 3},
    }
    assert "tunnel source Loopback0" in rendered
    assert "keepalive 10 3" in rendered


def test_existing_iosxe_research_case_translates_as_the_documented_subset():
    cases = json.loads(Path("fixtures/research/iosxe.json").read_text())
    native = next(case["native"] for case in cases if case["id"] == "iosxe-gre-tunnel")
    candidate, _ = round_trip("iosxe", native)
    settings = candidate[ROOT]["interfaces"]["interface"][0]["config"]["ip-tunnel"]
    assert settings["mode"] == "gre-ipv4"
    assert settings["destination"] == "198.51.100.2"


@pytest.mark.parametrize(
    ("profile", "fixture", "case_id"),
    [("ios", "ios.json", "ios-gre"), ("eos", "eos.json", "eos-gre-tunnel")],
)
def test_existing_platform_research_examples_translate(profile, fixture, case_id):
    cases = json.loads(Path(f"fixtures/research/{fixture}").read_text())
    native = next(case["native"] for case in cases if case["id"] == case_id)
    candidate, _ = round_trip(profile, native)
    settings = candidate[ROOT]["interfaces"]["interface"][0]["config"]["ip-tunnel"]
    assert settings["mode"] == "gre-ipv4"


def test_eos_source_interface_form_and_gre_mode_round_trip():
    candidate, rendered = round_trip(
        "eos",
        "interface Tunnel 9\n"
        " tunnel mode gre\n"
        " tunnel source interface Loopback 10\n"
        " tunnel destination 198.51.100.22\n"
        " ip address 203.0.113.1/30\n",
    )
    cfg = candidate[ROOT]["interfaces"]["interface"][0]["config"]
    assert cfg["ip-tunnel"]["source-interface"] == "Loopback10"
    assert "tunnel source interface Loopback10" in rendered


def test_vyos_ipv4_gre_source_address_round_trip():
    candidate, rendered = round_trip(
        "vyos",
        "set interfaces tunnel tun10 encapsulation gre\n"
        "set interfaces tunnel tun10 source-address 192.0.2.1\n"
        "set interfaces tunnel tun10 remote 198.51.100.2\n"
        "set interfaces tunnel tun10 address 203.0.113.1/30\n",
    )
    cfg = candidate[ROOT]["interfaces"]["interface"][0]["config"]
    assert cfg["ip-tunnel"] == {
        "profile": "vyos",
        "mode": "gre-ipv4",
        "source-address": "192.0.2.1",
        "destination": "198.51.100.2",
    }
    assert cfg["address"] == ["203.0.113.1/30"]
    assert "set interfaces tunnel tun10 encapsulation gre" in rendered


def test_vyos_ipv6_outer_gre_is_distinct_from_inner_address_family():
    candidate, rendered = round_trip(
        "vyos",
        "set interfaces tunnel tun12 encapsulation ip6gre\n"
        "set interfaces tunnel tun12 source-address 2001:db8::1\n"
        "set interfaces tunnel tun12 remote 2001:db8::2\n"
        "set interfaces tunnel tun12 address 192.0.2.1/30\n",
    )
    settings = candidate[ROOT]["interfaces"]["interface"][0]["config"]["ip-tunnel"]
    assert settings["mode"] == "gre-ipv6"
    assert "remote 2001:db8::2" in rendered


@pytest.mark.parametrize(
    "profile,native",
    [
        (
            "iosxe",
            "interface GigabitEthernet0/0/0\n tunnel source Loopback0\n",
        ),
        (
            "iosxe",
            "interface Tunnel1\n tunnel source Loopback0\n tunnel destination 198.51.100.2\n tunnel mode gre ip\n tunnel key 4294967296\n",
        ),
        (
            "vyos",
            "set interfaces tunnel tun1 encapsulation gre\nset interfaces tunnel tun1 source-address 192.0.2.1\nset interfaces tunnel tun1 remote 198.51.100.2\nset interfaces tunnel tun1 parameters ip key -1\n",
        ),
        (
            "nxos",
            "interface tunnel 1\n tunnel source 192.0.2.1\n tunnel destination 198.51.100.2\n tunnel mode gre ip\n",
        ),
        (
            "iosxe_sdwan",
            "interface Tunnel1\n tunnel source Loopback0\n tunnel destination 198.51.100.2\n tunnel mode gre ip\n",
        ),
    ],
)
def test_unqualified_scope_identifier_and_profile_forms_fail_closed(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)


def test_endpoint_family_mismatch_is_rejected():
    with pytest.raises(ConfigError):
        parse(
            "vyos",
            "set interfaces tunnel tun1 encapsulation ip6gre\n"
            "set interfaces tunnel tun1 source-address 192.0.2.1\n"
            "set interfaces tunnel tun1 remote 2001:db8::2\n",
        )


def test_incomplete_native_tunnel_is_rejected():
    with pytest.raises(ConfigError):
        parse("ios", "interface Tunnel1\n tunnel source Loopback0\n tunnel mode gre ip\n")


def test_candidate_profile_must_match_and_cannot_contain_unknown_or_unmodeled_fields():
    settings = {
        "profile": "iosxe",
        "mode": "gre-ipv4",
        "source-interface": "Loopback0",
        "destination": "198.51.100.2",
    }
    validate(device_interface("Tunnel1", settings))
    for bad in (
        {**settings, "key": 42},
        {**settings, "source-address": "192.0.2.1"},
        {**settings, "mode": "gre-ipv6"},
    ):
        with pytest.raises(ConfigError):
            validate(device_interface("Tunnel1", bad))

    with pytest.raises(ConfigError):
        translate("eos", device_interface("Tunnel1", settings))


def test_cli_renderer_rejects_profile_mismatch():
    candidate = device_interface(
        "Tunnel1",
        {
            "profile": "iosxe",
            "mode": "gre-ipv4",
            "source-interface": "Loopback0",
            "destination": "198.51.100.2",
        },
    )
    with pytest.raises(ConfigError):
        translate("eos", candidate)


BASE = Path(__file__).parents[2] / "fixtures"
PROFILES = ("ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "sonic", "vyos", "eos")


@pytest.mark.parametrize("profile", PROFILES)
def test_per_profile_documented_tunnel_and_cross_platform_refusal(profile):
    rows = json.loads((BASE / f"research/{profile}.json").read_text())
    case = next(
        r for r in rows if r["feature"] == "gre-and-ip-tunnels" and r["id"] != "ios-gre-keepalive"
    )
    data, rendered = round_trip(profile, case["native"])
    if profile == "iosxr":
        assert "tunnel mode gre ipv4 encap" in rendered
    if profile == "iosxe_sdwan":
        assert "vrf forwarding 25" in rendered
    if profile == "nxos":
        assert "feature tunnel" in rendered
    if profile == "sonic":
        assert json.loads(rendered) == json.loads(case["native"])
        saved = json.loads(
            (BASE / "captures/sonic/campaigns/sonic-services-37/sonic-nvgre-vsid.json").read_text()
        )
        assert saved["status"] == "passed"
        assert saved["sanitized_readback_config"] == json.loads(rendered)
    for target in set(PROFILES) - {profile}:
        with pytest.raises(ConfigError):
            translate(target, data)


@pytest.mark.parametrize("profile", ["ios", "iosxe", "vyos"])
@pytest.mark.parametrize("identifier", [0, 7, 4294967295])
def test_numeric_flow_identifier_is_not_a_credential(profile, identifier):
    from opennv_rosetta.references import check_references
    from opennv_rosetta.vyos_paths import require_valid

    if profile == "vyos":
        command = f"""set interfaces tunnel tun100 encapsulation gre
set interfaces tunnel tun100 source-interface eth0
set interfaces tunnel tun100 remote 192.0.2.2
set interfaces tunnel tun100 mtu 1400
set interfaces tunnel tun100 parameters ip key {identifier}
"""
    else:
        command = f"""interface Tunnel100
 tunnel source Loopback0
 tunnel destination 192.0.2.2
 tunnel mode gre ip
 tunnel key {identifier}
"""
    data, rendered = round_trip(profile, command)
    if profile == "vyos":
        require_valid(rendered)
    assert (
        data[ROOT]["interfaces"]["interface"][0]["config"]["ip-tunnel"]["gre-identifier"]
        == identifier
    )
    assert [r.code for r in check_references(data)] == ["gre-source-interface"]


@pytest.mark.parametrize("vsid", ["0", "16777214", "16777215", "-1", "000", 1])
def test_nvgre_vsid_and_local_vlan_reference(vsid):
    from opennv_rosetta.references import check_references

    db = {
        "NVGRE_TUNNEL_MAP": {"GRE|MAP": {"vlan_id": "150", "vsid": vsid}},
        "NVGRE_TUNNEL": {"GRE": {"src_ip": "192.0.2.2"}},
    }
    if vsid not in ("0", "16777214"):
        with pytest.raises(ConfigError):
            parse("sonic", json.dumps(db))
        return
    data, _ = round_trip("sonic", json.dumps(db))
    assert [r.code for r in check_references(data)] == ["nvgre-vlan"]
    db["VLAN"] = {"Vlan150": {"vlanid": "150"}}
    assert not check_references(parse("sonic", json.dumps(db)))
    db["NVGRE_TUNNEL_MAP"]["GRE|OTHER"] = {"vlan_id": "151", "vsid": vsid}
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(db))
    del db["NVGRE_TUNNEL_MAP"]["GRE|OTHER"]
    del db["NVGRE_TUNNEL"]
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(db))


@pytest.mark.parametrize(
    "tail",
    [
        "tunnel key 27\n tunnel key 27",
        "tunnel key -1",
        "tunnel key label",
        "tunnel source Loopback12",
    ],
)
def test_repeated_or_invalid_gre_parameters(tail):
    with pytest.raises(ConfigError):
        parse(
            "ios",
            "interface Tunnel1\n tunnel mode gre ip\n tunnel source Loopback12\n tunnel destination 192.0.2.2\n "
            + tail,
        )


def test_ordinary_interface_description_does_not_invent_an_incomplete_tunnel():
    data, _ = round_trip("iosxe", "interface Tunnel1\n description LAB\n shutdown")
    assert "ip-tunnel" not in data[ROOT]["interfaces"]["interface"][0]["config"]
