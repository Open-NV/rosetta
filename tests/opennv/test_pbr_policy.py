import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.pbr_policy import Projection, interface_lines, interface_names, render, validate

EOS = """ip access-list LAB-PBR-MATCH
   10 permit ip 192.0.2.0/24 any
class-map type pbr match-any LAB-PBR-CLASS
   match ip access-group LAB-PBR-MATCH
policy-map type pbr LAB-PBR
   class LAB-PBR-CLASS
      set nexthop 192.0.2.254
interface Ethernet1
   service-policy type pbr input LAB-PBR
"""

XR = """ipv4 access-list LAB-PBR-ACL
 10 permit ipv4 any host 192.0.2.20
class-map type traffic match-any LAB-PBR-CLASS
 match access-group ipv4 LAB-PBR-ACL
 end-class-map
policy-map type pbr LAB-PBR
 class type traffic LAB-PBR-CLASS
  redirect ipv4 nexthop 192.0.2.2
 class type traffic class-default
  transmit
interface TenGigE0/0/0/9
 service-policy type pbr input LAB-PBR
"""

VYOS = """set policy route LAB rule 10 source address 192.0.2.0/24
set policy route LAB rule 10 set table 100
set policy route LAB interface eth1
"""


def collect(profile, text):
    projection = Projection(profile)
    for stmt in inspect(profile, text).statements:
        projection.consume(stmt)
    return projection.data()


@pytest.mark.parametrize(("profile", "text"), [("eos", EOS), ("iosxr", XR), ("vyos", VYOS)])
def test_native_parse_render_roundtrip(profile, text):
    data = collect(profile, text)
    rendered = render(profile, data)
    if profile == "vyos":
        replay = rendered
    else:
        replay = rendered + "".join(
            f"interface {name}\n"
            + "\n".join(" " + line for line in interface_lines(profile, name, data))
            + "\n"
            for name in sorted(interface_names(data))
        )
    assert collect(profile, replay) == data


def test_eos_acl_remains_external_and_binding_is_in_interface_lines():
    data = collect("eos", EOS)
    assert data["class-map"][0]["acl"] == "LAB-PBR-MATCH"
    assert render("eos", data).startswith("class-map type pbr")
    assert interface_lines("eos", "Ethernet1", data) == ["service-policy type pbr input LAB-PBR"]
    assert interface_names(data) == {"Ethernet1"}
    acl_data = {"cli-acl": [{"platform": "eos", "family": "ipv4", "name": "LAB-PBR-MATCH"}]}
    assert validate(data, acl_data) == data
    with pytest.raises(ConfigError):
        validate(data, {"cli-acl": []})
    actual = next(
        item
        for item in __import__("json").load(open("fixtures/research/eos.json"))
        if item["id"] == "eos-pbr-class-and-policy"
    )
    actual_data = collect("eos", actual["native"])
    assert actual_data["interface"][0]["name"] == "Vlan100"
    assert interface_lines("eos", "Vlan100", actual_data) == [
        "service-policy type pbr input LAB-PBR"
    ]


def test_class_match_mode_and_policy_class_order_are_preserved():
    text = EOS.replace(
        "policy-map type pbr LAB-PBR\n",
        "class-map type pbr match-all LAB-PBR-SECOND\n"
        "   match ip access-group LAB-PBR-SECOND-ACL\n"
        "policy-map type pbr LAB-PBR\n",
    ).replace(
        "interface Ethernet1\n",
        "   class LAB-PBR-SECOND\n      set nexthop 192.0.2.253\ninterface Ethernet1\n",
    )
    data = collect("eos", text)
    assert [row["match-mode"] for row in data["class-map"]] == ["match-any", "match-all"]
    assert [row["name"] for row in data["policy-map"][0]["class"]] == [
        "LAB-PBR-CLASS",
        "LAB-PBR-SECOND",
    ]
    assert (
        collect(
            "eos",
            render("eos", data) + "interface Ethernet1\n service-policy type pbr input LAB-PBR\n",
        )
        == data
    )


def test_xr_transmit_is_limited_to_default_class():
    with pytest.raises(ConfigError):
        collect(
            "iosxr",
            XR.replace(
                "class type traffic class-default\n  transmit",
                "class type traffic LAB-PBR-CLASS\n  transmit",
            ),
        )


def test_vyos_route6_family_and_table_validation():
    valid = "set policy route6 V6 rule 10 destination address 2001:db8:1::/64\nset policy route6 V6 rule 10 set table 100\nset policy route6 V6 interface eth1\n"
    data = collect("vyos", valid)
    assert data["route"][0]["family"] == "ipv6"
    with pytest.raises(ConfigError):
        collect("vyos", valid.replace("2001:db8:1::/64", "192.0.2.0/24"))
    with pytest.raises(ConfigError):
        collect("vyos", valid.replace("set table 100", "set table 201"))
    with pytest.raises(ConfigError):
        collect("vyos", VYOS.replace("set table 100", "set table 1001"))


@pytest.mark.parametrize(
    "text",
    [
        EOS.replace("192.0.2.254", "2001:db8::1"),
        EOS.replace("192.0.2.254", "not-an-address"),
        EOS.replace("192.0.2.254", "224.0.0.1"),
        EOS.replace(
            "service-policy type pbr input LAB-PBR", "service-policy type pbr output LAB-PBR"
        ),
        EOS + "interface Ethernet1\n   service-policy type pbr input LAB-PBR\n",
        XR.replace("redirect ipv4 nexthop 192.0.2.2", "redirect ipv6 nexthop 2001:db8::2"),
    ],
)
def test_invalid_or_conflicting_native_is_rejected(text):
    profile = "iosxr" if text.startswith("ipv4 access-list") else "eos"
    with pytest.raises(ConfigError):
        collect(profile, text)


def test_mutated_data_and_profile_mismatch_fail_closed():
    data = collect("eos", EOS)
    bad = {**data, "profile": "iosxr"}
    with pytest.raises(ConfigError):
        validate(bad)
    with pytest.raises(ConfigError):
        render("iosxr", data)
    data["interface"][0]["policy"] = "MISSING"
    with pytest.raises(ConfigError):
        validate(data)


def test_vyos_unmodeled_action_fails_closed():
    with pytest.raises(ConfigError):
        collect("vyos", VYOS + "set policy route LAB rule 10 set vrf default\n")


@pytest.mark.parametrize("number", ["0", "-1", "01", "4294967296", "1.0", "10" * 12])
@pytest.mark.parametrize("command", ["class LAB-PBR-CLASS", "match ip access-group"])
def test_eos_rejects_malformed_or_out_of_range_numbers(number, command):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse("eos", EOS.replace("   " + command, "   " + number + " " + command))


@pytest.mark.parametrize("number", [True, False, 0, None, "1", 2**32, -1, 1.0])
@pytest.mark.parametrize("classifier", [True, False])
def test_eos_rejects_malformed_sequence_data(number, classifier):
    data = collect("eos", EOS)
    row = data["class-map"][0] if classifier else data["policy-map"][0]["class"][0]
    row["sequence"] = number
    with pytest.raises(ConfigError):
        validate(data)


@pytest.mark.parametrize("classifier", [True, False])
def test_xr_cannot_borrow_eos_sequences(classifier):
    data = collect("iosxr", XR)
    row = data["class-map"][0] if classifier else data["policy-map"][0]["class"][0]
    row["sequence"] = 10
    with pytest.raises(ConfigError):
        validate(data)


@pytest.mark.parametrize(
    "first,second,valid",
    [
        ("1 ", "4294967295 ", True),
        ("20 ", "", True),
        ("", "11 ", True),
        ("", "10 ", False),
        ("21 ", "20 ", False),
        ("10 ", "10 ", False),
        ("4294967290 ", "", False),
    ],
)
def test_policy_sequence_order_with_implicit_increment(first, second, valid):
    text = (
        EOS.replace("   match ip", "   4294967295 match ip")
        .replace("   class LAB-PBR-CLASS", f"   {first}class LAB-PBR-CLASS")
        .replace(
            "interface Ethernet1",
            f"   {second}class class-default\n      set nexthop 192.0.2.3\ninterface Ethernet1",
        )
    )
    if valid:
        data = collect("eos", text)
        assert render("eos", data) in text
    else:
        with pytest.raises(ConfigError):
            collect("eos", text)
