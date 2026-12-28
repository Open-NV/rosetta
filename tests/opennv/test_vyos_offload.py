"""Integrated VyOS NIC and nftables flowtable offload checks."""

from copy import deepcopy

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.references import check_references
from opennv_rosetta.vyos_paths import require_valid

BASE = """\
set interfaces ethernet eth0 address 192.0.2.1/24
set interfaces ethernet eth0 offload hw-tc-offload
set interfaces ethernet eth0 switchdev
set firewall flowtable FAST interface eth0
set firewall flowtable FAST offload hardware
set firewall flowtable FAST description 'Reviewed flow cache'
set firewall ipv4 forward filter default-action drop
set firewall ipv4 forward filter rule 100 action offload
set firewall ipv4 forward filter rule 100 offload-target FAST
set firewall ipv4 forward filter rule 100 state established
set firewall ipv4 forward filter rule 110 state established
set firewall ipv4 forward filter rule 110 action accept
"""


def roundtrip(native):
    require_valid(native)
    model = parse("vyos", native)
    rendered = translate("vyos", model)
    require_valid(rendered)
    assert parse("vyos", rendered) == model
    return model, rendered


def test_hardware_flowtable_and_firewall_enrollment_round_trip():
    model, rendered = roundtrip(BASE)
    device = model[ROOT]
    assert device["vyos-offload"]["ethernet"] == [
        {"name": "eth0", "feature": ["hw-tc-offload"], "switchdev": True}
    ]
    assert device["vyos-offload"]["flowtable"] == [
        {
            "name": "FAST",
            "description": "Reviewed flow cache",
            "interface": ["eth0"],
            "offload": "hardware",
        }
    ]
    firewall = device["vyos-firewall-base"]["base-chain"][0]
    assert firewall["base-rule"][0] == {
        "number": 100,
        "action": "offload",
        "offload-target": "FAST",
        "state": ["established"],
    }
    assert "flowtable FAST offload hardware" in rendered
    assert not check_references(model)


def test_vlan_flowtable_and_software_offload_round_trip():
    native = (
        "set interfaces ethernet eth1 vif 120 address 198.51.100.1/24\n"
        "set firewall flowtable VLAN_CACHE interface eth1.120\n"
        "set firewall flowtable VLAN_CACHE offload software\n"
    )
    model, rendered = roundtrip(native)
    assert model[ROOT]["vyos-offload"]["flowtable"] == [
        {"name": "VLAN_CACHE", "interface": ["eth1.120"], "offload": "software"}
    ]
    assert "set firewall flowtable VLAN_CACHE interface eth1.120" in rendered
    assert not check_references(model)


@pytest.mark.parametrize(
    "flag", ["rx", "sg", "gso", "tso", "gro", "lro", "rps", "rfs", "hw-tc-offload"]
)
def test_supported_nic_feature_flags_round_trip(flag):
    model = parse("vyos", f"set interfaces ethernet eth0 offload {flag}\n")
    assert model[ROOT]["vyos-offload"]["ethernet"][0]["feature"] == [flag]
    assert parse("vyos", translate("vyos", model)) == model


@pytest.mark.parametrize(
    "native",
    [
        "set interfaces ethernet eth0 offload unsupported\n",
        "set interfaces ethernet eth01 offload rx\n",
        "set interfaces ethernet eth100000 offload rx\n",
        "set interfaces ethernet eth0 offload rx\nset interfaces ethernet eth0 offload rx\n",
        "set interfaces ethernet eth0 switchdev\nset interfaces ethernet eth0 switchdev\n",
        "set firewall flowtable BAD/NAME interface eth0\n",
        "set firewall flowtable T interface eth0\nset firewall flowtable T interface eth0\n",
        "set firewall flowtable T interface eth0.4095\n",
        "set firewall flowtable T interface lo\n",
        "set firewall flowtable T offload bogus\n",
        "set firewall flowtable T description ' trailing '\n",
        "set firewall flowtable T\n",
    ],
)
def test_bad_flags_names_vlan_ids_duplicate_and_incomplete_rows_rejected(native):
    with pytest.raises(ConfigError):
        parse("vyos", native)


def test_flowtable_target_must_resolve_and_interface_must_exist():
    no_table = BASE.replace("offload-target FAST", "offload-target MISSING")
    codes = {issue.code for issue in check_references(parse("vyos", no_table))}
    assert "vyos-flowtable-target" in codes

    no_interface = BASE.replace("interface eth0", "interface eth2", 1)
    codes = {issue.code for issue in check_references(parse("vyos", no_interface))}
    assert "vyos-flowtable-interface" in codes
    assert "vyos-flowtable-hw-tc-offload" in codes


def test_hardware_table_requires_nic_hw_tc_offload_capability():
    native = "\n".join(
        line for line in BASE.splitlines() if not line.endswith(" offload hw-tc-offload")
    )
    codes = {issue.code for issue in check_references(parse("vyos", native))}
    assert "vyos-flowtable-hw-tc-offload" in codes


def test_offload_firewall_rule_needs_later_matching_accept_and_state():
    missing_accept = BASE.split("set firewall ipv4 forward filter rule 110", 1)[0]
    assert (
        "vyos-offload-matching-following-accept-unconfirmed"
        in check_device("vyos", missing_accept).candidate.issues
    )

    different_accept = BASE.replace("rule 110 state established", "rule 110 state new")
    assert (
        "vyos-offload-matching-following-accept-unconfirmed"
        in check_device("vyos", different_accept).candidate.issues
    )

    missing_state = BASE.replace(
        "set firewall ipv4 forward filter rule 100 state established\n", ""
    )
    assert (
        "vyos-offload-connection-state-review-required"
        in check_device("vyos", missing_state).candidate.issues
    )


@pytest.mark.parametrize(
    "native",
    [
        BASE.replace("ipv4 forward", "ipv4 input"),
        BASE.replace("action offload", "action accept"),
        BASE.replace("rule 100 offload-target FAST", "rule 100 offload-target bad/target"),
    ],
)
def test_wrong_chain_hook_or_malformed_target_rejected(native):
    with pytest.raises(ConfigError):
        parse("vyos", native)


def test_review_flags_are_present_for_hardware_path_and_forward_filter():
    issues = set(check_device("vyos", BASE).candidate.issues)
    assert {
        "vyos-nic-driver-and-packet-path-review-required",
        "vyos-hardware-offload-capability-unconfirmed",
        "vyos-flowtable-policy-bypass-and-tracking-review-required",
        "vyos-flowtable-ingress-and-return-path-review-required",
    } <= issues


def test_other_profile_refusal_and_injected_or_invalid_model_rejection():
    model = parse("vyos", BASE)
    with pytest.raises(ConfigError):
        translate("eos", model)

    injected = deepcopy(model)
    injected[ROOT]["vyos-offload"]["flowtable"][0]["unexpected"] = True
    with pytest.raises(ConfigError):
        validate(injected)

    invalid = deepcopy(model)
    invalid[ROOT]["vyos-offload"]["flowtable"][0]["interface"] = []
    with pytest.raises(ConfigError):
        validate(invalid)

    with pytest.raises(ConfigError):
        parse("eos", BASE)


@pytest.mark.parametrize("tunnel", ["tun0", "wg0"])
def test_tunnel_membership_requires_an_external_interface(tunnel):
    native = f"set firewall flowtable EDGE interface {tunnel}\nset firewall flowtable EDGE offload software\n"
    assert require_valid(native).valid
    model = parse("vyos", native)
    assert model == parse("vyos", translate("vyos", model))
    assert {i.code for i in check_references(model)} == {"vyos-flowtable-interface"}
    with pytest.raises(ConfigError):
        parse("vyos", native.replace(tunnel, tunnel + ".10"))
