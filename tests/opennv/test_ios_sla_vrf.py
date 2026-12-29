import copy

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.references import check_references, require_resolved
from opennv_rosetta.render import normalized


def probe(profile: str, options: str, extras: str = ""):
    vrf_declaration = "ip vrf PROBE-VRF\n" if profile == "ios" else "vrf definition PROBE-VRF\n"
    return parse(
        profile,
        vrf_declaration + f"!\nip sla 101\n icmp-echo 203.0.113.10 {options}\n{extras}\n",
    )


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_icmp_echo_source_ip_and_vrf_round_trip(profile):
    candidate = probe(
        profile,
        "source-ip 198.51.100.1",
        " frequency 10\n vrf PROBE-VRF\n timeout 1000\n",
    )
    operation = candidate[ROOT]["active-probes"]["operation"][0]
    assert operation == {
        "id": 101,
        "type": "icmp-echo",
        "target": "203.0.113.10",
        "source-ip": "198.51.100.1",
        "frequency": 10,
        "timeout": 1000,
        "vrf": "PROBE-VRF",
    }
    rendered = translate(profile, candidate)
    assert "icmp-echo 203.0.113.10 source-ip 198.51.100.1" in rendered
    assert " vrf PROBE-VRF" in rendered
    assert normalized(parse(profile, rendered)) == normalized(candidate)
    assert not check_references(candidate)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_icmp_echo_source_interface_and_vrf_round_trip(profile):
    candidate = parse(
        profile,
        ("ip vrf PROBE-VRF\n" if profile == "ios" else "vrf definition PROBE-VRF\n")
        + "interface GigabitEthernet1\n ip address 192.0.2.1 255.255.255.252\n"
        "ip sla 102\n icmp-echo 203.0.113.20 source-interface GigabitEthernet1\n"
        " vrf PROBE-VRF\n",
    )
    rendered = translate(profile, candidate)
    assert "icmp-echo 203.0.113.20 source-interface GigabitEthernet1" in rendered
    assert " vrf PROBE-VRF" in rendered
    assert normalized(parse(profile, rendered)) == normalized(candidate)
    assert not check_references(candidate)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_missing_probe_vrf_is_flagged_in_closed_world_check(profile):
    candidate = parse(
        profile,
        "ip sla 103\n icmp-echo 203.0.113.30 source-ip 198.51.100.3\n vrf MISSING\n",
    )
    assert {issue.code for issue in check_references(candidate)} == {"probe-vrf"}
    with pytest.raises(ConfigError, match="probe-vrf"):
        require_resolved(candidate)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_probe_source_and_vrf_fields_are_exclusive_and_type_checked(profile):
    with pytest.raises(ConfigError):
        parse(
            profile,
            "ip sla 104\n icmp-echo 203.0.113.40 source-ip 198.51.100.4"
            " source-interface GigabitEthernet1\n",
        )
    with pytest.raises(ConfigError):
        parse(profile, "ip sla 105\n icmp-echo 203.0.113.50 source-ip not-an-address\n")
    with pytest.raises(ConfigError):
        parse(profile, "ip sla 105\n vrf PROBE-VRF\n icmp-echo 203.0.113.50\n")

    candidate = probe(profile, "source-interface GigabitEthernet1", " vrf PROBE-VRF\n")
    invalid = copy.deepcopy(candidate)
    invalid[ROOT]["active-probes"]["operation"][0]["source-ip"] = "198.51.100.5"
    with pytest.raises(ConfigError):
        translate(profile, invalid)


@pytest.mark.parametrize(
    "profile,native",
    [
        (
            "iosxe_sdwan",
            "ip sla 106\n icmp-echo 203.0.113.60 source-ip 198.51.100.6\n",
        ),
        ("iosxe_sdwan", "ip sla 106\n icmp-echo 203.0.113.60\n vrf PROBE-VRF\n"),
        ("nxos", "ip sla 107\n icmp-echo 203.0.113.70 source-ip 198.51.100.7\n"),
        ("nxos", "ip sla 107\n icmp-echo 203.0.113.70\n vrf PROBE-VRF\n"),
        ("iosxr", "ip sla 108\n icmp-echo 203.0.113.80\n vrf PROBE-VRF\n"),
    ],
)
def test_ios_sla_vrf_extensions_stay_out_of_other_profiles(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)
