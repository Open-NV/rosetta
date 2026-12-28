"""Profile-specific parsing and rendering of Ethernet MAC ACLs."""

from __future__ import annotations

import copy

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.mac_acl import Projection, interface_lines, render, validate
from opennv_rosetta.native import inspect


def project(profile, native):
    projection = Projection(profile)
    for statement in inspect(profile, native).statements:
        projection.consume(statement)
    return projection.data()


CASES = {
    "ios": (
        "mac access-list extended LAB-MAC\n permit host 0011.2233.4455 any\n deny any any\n",
        "mac access-list extended LAB-MAC\n permit host 0011.2233.4455 any\n deny any any\n",
    ),
    "iosxe": (
        "mac access-list extended LAB-L2\n"
        " permit host 0011.2233.4455 any\n"
        " deny any any\n"
        "interface GigabitEthernet1/0/20\n"
        " mac access-group LAB-L2 in\n",
        "mac access-list extended LAB-L2\n permit host 0011.2233.4455 any\n deny any any\n",
    ),
    "eos": (
        "mac access-list LAB-MAC\n   10 permit any any\n",
        "mac access-list LAB-MAC\n   10 permit any any\n",
    ),
    "nxos": (
        "mac access-list LAB-MAC\n"
        "  10 permit any any\n"
        "interface Ethernet1/10\n"
        "  mac port access-group LAB-MAC in\n",
        "mac access-list LAB-MAC\n  10 permit any any\n",
    ),
    "iosxr": (
        "ethernet-services access-list LAB-L2\n"
        "  10 permit host 0200.0000.0001 any 0800\n"
        "  20 deny any any\n"
        "interface HundredGigE0/0/0/10\n"
        " ethernet-services access-group LAB-L2 ingress\n",
        "ethernet-services access-list LAB-L2\n"
        "  10 permit host 0200.0000.0001 any 0800\n"
        "  20 deny any any\n",
    ),
}


@pytest.mark.parametrize("profile", tuple(CASES))
def test_profile_native_samples_render_and_keep_interface_bindings_separate(profile):
    native, expected_acl = CASES[profile]
    data = project(profile, native)
    assert data["profile"] == profile
    assert render(profile, data) == expected_acl
    assert render(profile, data) == render(profile, validate(data))
    if "mac-binding" in data:
        assert interface_lines(profile, data["mac-binding"][0]["interface"], data)
        assert "interface " not in render(profile, data)


def test_catalyst_binding_uses_one_parent_owned_interface_stanza():
    data = project("iosxe", CASES["iosxe"][0])
    assert interface_lines("iosxe", "GigabitEthernet1/0/20", data) == [
        "mac access-group LAB-L2 in\n"
    ]
    assert interface_lines("iosxe", "GigabitEthernet1/0/21", data) == []


def test_nxos_and_xr_binding_dialects_remain_native():
    nxos = project("nxos", CASES["nxos"][0])
    xr = project("iosxr", CASES["iosxr"][0])
    assert interface_lines("nxos", "Ethernet1/10", nxos) == ["mac port access-group LAB-MAC in\n"]
    assert interface_lines("iosxr", "HundredGigE0/0/0/10", xr) == [
        "ethernet-services access-group LAB-L2 ingress\n"
    ]


@pytest.mark.parametrize(
    "native",
    [
        "mac access-list extended LAB\n permit any any extra\n",
        "mac access-list extended LAB\n permit host bad-mac any\n",
        "mac access-list extended LAB\n 10 permit any any\n",
        "mac access-list LAB\n permit any any\n",
    ],
)
def test_malformed_or_profile_wrong_native_forms_are_rejected(native):
    # The last form is valid syntax for other profiles and must not become an
    # IOS alias for the extended MAC ACL dialect.
    with pytest.raises(ConfigError):
        project("ios", native)


@pytest.mark.parametrize(
    "native",
    [
        "ethernet-services access-list LAB\n permit any any\n",
        "ethernet-services access-list LAB\n 10 permit any any 0x10000\n",
        "ethernet-services access-list LAB\n 10 permit any any netbios\n",
        "ethernet-services access-list LAB\n 10 permit any any\n 10 deny any any\n",
    ],
)
def test_xr_requires_supported_numbered_ethernet_acl_rules(native):
    with pytest.raises(ConfigError):
        project("iosxr", native)


def test_current_research_mac_syntax_is_not_misattributed_to_ios_xr():
    with pytest.raises(ConfigError):
        project("iosxr", "mac access-list LAB-L2\n permit any any\n")


def test_sequence_order_is_semantic_and_numbers_cannot_repeat_or_reverse():
    for native in (
        "mac access-list LAB\n  10 permit any any\n  10 deny any any\n",
        "mac access-list LAB\n  20 permit any any\n  10 deny any any\n",
    ):
        with pytest.raises(ConfigError):
            project("nxos", native)


def test_mixed_sequence_forms_and_shadowed_rules_are_rejected():
    with pytest.raises(ConfigError):
        project("nxos", "mac access-list LAB\n  10 permit any any\n deny any any\n")
    with pytest.raises(ConfigError):
        project(
            "ios", "mac access-list extended LAB\n permit any any\n deny host 0011.2233.4455 any\n"
        )
    # A host-specific first rule does not shadow a broader later rule.
    data = project(
        "ios",
        "mac access-list extended LAB\n permit host 0011.2233.4455 any\n deny any any\n",
    )
    assert len(data["access-list"][0]["mac-rule"]) == 2


def test_binding_must_resolve_to_one_native_acl_and_supported_ethernet_port():
    for native in (
        "interface GigabitEthernet1/0/10\n mac access-group MISSING in\n",
        "mac access-list extended LAB\n permit any any\n"
        "interface GigabitEthernet1/0/10\n mac access-group LAB out\n",
        "mac access-list extended LAB\n permit any any\n"
        "interface Loopback0\n mac access-group LAB in\n",
    ):
        with pytest.raises(ConfigError):
            project("iosxe", native)


def test_unknown_command_inside_acl_and_duplicate_bindings_fail_closed():
    with pytest.raises(ConfigError):
        project("eos", "mac access-list LAB\n   statistics per-entry\n")
    with pytest.raises(ConfigError):
        project(
            "iosxe",
            "mac access-list extended LAB\n permit any any\n"
            "interface GigabitEthernet1/0/10\n mac access-group LAB in\n"
            "interface GigabitEthernet1/0/10\n mac access-group LAB in\n",
        )


def test_profile_stamps_and_binding_reference_validation_are_strict():
    data = project("iosxe", CASES["iosxe"][0])
    with pytest.raises(ConfigError):
        render("ios", data)
    with pytest.raises(ConfigError):
        interface_lines("ios", "GigabitEthernet1/0/20", data)
    bad = copy.deepcopy(data)
    bad["mac-binding"][0]["access-list"] = "MISSING"
    with pytest.raises(ConfigError):
        validate(bad)
    bad = copy.deepcopy(data)
    bad["mac-binding"][0]["direction"] = "out"
    with pytest.raises(ConfigError):
        validate(bad)


def test_invalid_empty_acl_and_bad_model_fields_are_rejected():
    with pytest.raises(ConfigError):
        validate({"profile": "ios", "access-list": [{"name": "LAB", "mac-rule": []}]})
    data = project("ios", CASES["ios"][0])
    bad = copy.deepcopy(data)
    bad["access-list"][0]["mac-rule"][0]["source"] = {
        "kind": "host",
        "address": "00AA.2233.4455",
    }
    with pytest.raises(ConfigError):
        validate(bad)
    bad = copy.deepcopy(data)
    bad["unexpected"] = True
    with pytest.raises(ConfigError):
        validate(bad)


@pytest.mark.parametrize("profile", tuple(CASES))
def test_public_api_retains_acl_and_binding_including_rule_order(profile):
    from opennv_rosetta import ROOT, check_device, parse, translate

    native, _ = CASES[profile]
    candidate = parse(profile, native)
    rendered = translate(profile, candidate)
    assert candidate == parse(profile, rendered)
    if "mac-binding" in candidate[ROOT]["mac-acl"]:
        assert (
            rendered.index("access-list")
            < rendered.index("interface ")
            < rendered.index("access-group")
        )
        assert not check_device(profile, native).candidate.unresolved
    assert (
        "mac-acl-policy-and-hardware-review-required"
        in check_device(profile, native).candidate.issues
    )


@pytest.mark.parametrize("line", ["10000000000", "9" * 5000, "٠١"])
def test_unsupported_sequence_grammar_is_rejected(line):
    with pytest.raises(ConfigError):
        project("iosxr", f"ethernet-services access-list EDGE\n {line} deny any any\n")


def test_wrong_case_or_missing_acl_reference_is_rejected():
    with pytest.raises(ConfigError):
        project("iosxe", CASES["iosxe"][0].replace("group LAB-L2", "group lab-l2"))


def test_xr_generic_spelling_remains_rejected():
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse(
            "iosxr", "mac access-list LAB-L2-FILTER\n permit host 0200.0000.0001 any\n deny any any"
        )
