"""EOS L2 transit profiles retain selector scope without implying encryption."""

from copy import deepcopy
from itertools import product

import pytest

from opennv_rosetta import ROOT, check_device, parse, translate
from opennv_rosetta.eos_l2_forwarding import validate
from opennv_rosetta.model import ConfigError

MULTI = """l2-protocol
   forwarding profile TRANSIT-A
      isis forward
      macsec tagged forward
      pause untagged forward
   forwarding profile TRANSIT-B
      macsec untagged forward
interface Ethernet4/1
   l2-protocol forwarding profile TRANSIT-A
interface Ethernet1/1.200
   l2-protocol forwarding profile TRANSIT-B
interface Ethernet1/2
   l2-protocol forwarding profile TRANSIT-A
"""


def test_shared_profile_and_subinterface_preserve_attachment_targets():
    model = parse("eos", MULTI)
    assert "macsec" not in model[ROOT]
    subtree = model[ROOT]["eos-l2-forwarding"]["profile-set"]
    assert [p["name"] for p in subtree["forwarding-profile"]] == ["TRANSIT-A", "TRANSIT-B"]
    assert subtree["forwarding-profile"][0]["companion-frame"] == [
        {"protocol": "isis", "tagging": "all", "action": "forward"},
        {"protocol": "pause", "tagging": "untagged", "action": "forward"},
    ]
    assert {a["interface"]: a["profile"] for a in subtree["attachment"]} == {
        "Ethernet4/1": "TRANSIT-A",
        "Ethernet1/2": "TRANSIT-A",
        "Ethernet1/1.200": "TRANSIT-B",
    }
    rendered = translate("eos", model)
    assert rendered.count("l2-protocol\n") == 1
    assert parse("eos", rendered) == model
    assert [r.code for r in check_device("eos", MULTI).candidate.unresolved] == [
        "eos-l2-protocol-external-tcam-profile"
    ]
    with pytest.raises(ConfigError):
        translate("nxos", model)


@pytest.mark.parametrize(
    ("selection", "companion", "other"),
    list(
        product(
            ("tagged", "untagged", "all"),
            ("isis", "pause", "lldp", "lacp", "stp"),
            ("tagged", "untagged", "all"),
        )
    ),
)
def test_frame_selection_keeps_companion_independent(selection, companion, other):
    def command(protocol, kind):
        selector = " " + kind if kind != "all" else ""
        return f"      {protocol}{selector} forward\n"

    text = (
        "l2-protocol\n   forwarding profile EDGE\n"
        + command("macsec", selection)
        + command(companion, other)
        + "interface Ethernet1/1\n   l2-protocol forwarding profile EDGE\n"
    )
    model = parse("eos", text)
    rules = model[ROOT]["eos-l2-forwarding"]["forwarding-profile"]
    assert rules["macsec-frame"] == {"tagging": selection, "action": "forward"}
    assert rules["companion-frame"] == [
        {"protocol": companion, "tagging": other, "action": "forward"}
    ]
    assert parse("eos", translate("eos", model)) == model


@pytest.mark.parametrize(
    ("original", "replacement"),
    [
        ("macsec tagged forward", "macsec tagged forward\n      macsec forward"),
        ("isis forward", "pause tagged forward"),
        ("isis forward", "isis all forward"),
        ("isis forward", "isis tagged drop"),
        ("macsec untagged forward", "lldp forward"),
        ("TRANSIT-B\n      macsec", "TRANSIT-A\n      macsec"),
        ("profile TRANSIT-B\ninterface", "profile TRANSIT-A\ninterface"),
        ("Ethernet4/1", "Ethernet1/2"),
        ("Ethernet4/1", "Ethernet04/1"),
        ("Ethernet4/1", "Port-Channel100"),
        ("Ethernet4/1", "Ethernet4/1.01"),
    ],
)
def test_ambiguous_or_unavailable_selector_and_binding_are_rejected(original, replacement):
    assert original in MULTI
    with pytest.raises(ConfigError):
        parse("eos", MULTI.replace(original, replacement))


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {},
        [],
        [None],
        [{"protocol": "macsec", "tagging": "all", "action": "forward"}],
        [{"protocol": "isis", "tagging": [], "action": "forward"}],
        [{"protocol": "isis", "tagging": "tagged", "action": "forward", "key": "bad"}],
    ],
)
def test_malformed_companion_models_are_rejected(bad):
    data = deepcopy(parse("eos", MULTI)[ROOT]["eos-l2-forwarding"])
    data["profile-set"]["forwarding-profile"][0]["companion-frame"] = bad
    with pytest.raises(ConfigError):
        validate(data)
