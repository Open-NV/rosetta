import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.zones import Projection, render, validate


def project(profile, text):
    parser = Projection(profile)
    for statement in inspect(profile, text).statements:
        parser.consume(statement)
    return parser.data()


def test_ios_inspect_drop_and_class_default_roundtrip():
    native = """zone security INSIDE
zone security OUTSIDE
class-map type inspect match-any WEB
 match protocol http
policy-map type inspect EDGE
 class type inspect WEB
  inspect
 class class-default
  drop
zone-pair security IN-OUT source INSIDE destination OUTSIDE
 service-policy type inspect EDGE
"""
    data = project("ios", native)
    assert data["inspect-policy"][0]["inspect-rule"] == [
        {"class": "WEB", "action": "inspect"},
        {"class": "class-default", "action": "drop"},
    ]
    assert project("ios", render("ios", data)) == data


def test_xe_self_zone_pass_and_class_default_drop():
    native = """zone security MGMT
class-map type inspect match-all SSH
 match protocol tcp
policy-map type inspect SELF-IN
 class type inspect SSH
  pass
 class class-default
  drop
zone-pair security SELF-IN source MGMT destination self
 service-policy type inspect SELF-IN
"""
    data = project("iosxe", native)
    assert data["zone-pair"][0]["destination"] == "self"
    assert project("iosxe", render("iosxe", data)) == data


def test_managed_xe_zone_declarations_and_documented_vpn_form():
    data = project("iosxe_sdwan", "zone security LAB-TRUST\nzone security LAB-OUTSIDE\n")
    assert data["zone"] == [{"name": "LAB-TRUST"}, {"name": "LAB-OUTSIDE"}]
    data2 = project("iosxe_sdwan", "zone security LAN\n vpn 2\nzone security WAN\n vpn 0\n")
    assert data2["zone"] == [{"name": "LAN", "vpn": 2}, {"name": "WAN", "vpn": 0}]
    with pytest.raises(ConfigError):
        project("iosxe", "zone security LAN\n vpn 2\n")


@pytest.mark.parametrize("protocol", ["httpx", "bogus", "ssh"])
def test_unsupported_or_undocumented_protocol_tokens_rejected(protocol):
    with pytest.raises(ConfigError):
        project("iosxe", f"class-map type inspect match-any C\n match protocol {protocol}\n")


def test_policy_order_and_explicit_class_default_constraints():
    base = {
        "profile": "iosxe",
        "inspect-class": [{"name": "A", "match": "any", "protocol": ["http"]}],
        "inspect-policy": [
            {
                "name": "P",
                "inspect-rule": [
                    {"class": "class-default", "action": "drop"},
                    {"class": "A", "action": "inspect"},
                ],
            }
        ],
    }
    with pytest.raises(ConfigError):
        validate(base)
    base["inspect-policy"][0]["inspect-rule"] = [{"class": "class-default", "action": "inspect"}]
    with pytest.raises(ConfigError):
        validate(base)


def test_bad_references_duplicates_and_managed_scope_rejected():
    with pytest.raises(ConfigError):
        project("ios", "zone security A\nzone security A\n")
    with pytest.raises(ConfigError):
        project("ios", "zone-pair security P source A destination B\n")
    with pytest.raises(ConfigError):
        project("iosxe_sdwan", "zone security A\nclass-map type inspect match-any C\n")
    with pytest.raises(ConfigError):
        project(
            "iosxe",
            "zone security A\nzone-pair security X source A destination self\n service-policy type inspect MISSING\n",
        )


def test_named_acl_is_retained_and_unsupported_parameters_still_rejected():
    text = "class-map type inspect match-all C\n match access-group name WEB\n"
    parsed = project("iosxe", text)
    assert parsed["inspect-class"][0]["match-entry"] == [{"position": 1, "acl-name": "WEB"}]
    assert render("iosxe", parsed) == text
    with pytest.raises(ConfigError):
        project("iosxe", text.replace("name WEB", "name WEB extra"))
    with pytest.raises(ConfigError):
        project(
            "iosxe",
            "class-map type inspect match-all C\n match protocol http\npolicy-map type inspect P\n class type inspect C\n  inspect PARAMS\n",
        )


def test_duplicate_zone_pair_direction_and_unordered_policy_default_rejected():
    native = """zone security A
zone security B
class-map type inspect match-any C
 match protocol http
policy-map type inspect P
 class type inspect C
  inspect
 class class-default
  drop
zone-pair security AB source A destination B
 service-policy type inspect P
zone-pair security AB2 source A destination B
 service-policy type inspect P
"""
    with pytest.raises(ConfigError):
        project("ios", native)
