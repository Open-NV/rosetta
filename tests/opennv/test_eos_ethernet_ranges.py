"""EOS Ethernet ranges must expand to individual, non-overlapping member ports."""

import pytest

from opennv_rosetta import ConfigError, inspect, parse, translate
from opennv_rosetta.model import ROOT


@pytest.mark.parametrize("header", ["Ethernet1-2", "Ethernet 1-2", "ethernet 1-2"])
def test_range_members_are_addressable_individually(header):
    source = f"interface {header}\n channel-group 10 mode active\n no shutdown\n"
    assert inspect("eos", source).statements[0].command == "interface " + header
    model = parse("eos", source)
    rows = model[ROOT]["interfaces"]["interface"]
    assert [r["name"] for r in rows] == ["Ethernet1", "Ethernet2"]
    for cfg in (r["config"] for r in rows):
        assert cfg["channel-group"] == {"mode": "active", "id": 10}
        assert cfg["enabled"] is True
    text = translate("eos", model)
    assert text.count(" channel-group 10 mode active") == 2
    assert parse("eos", text) == model


@pytest.mark.parametrize(
    "name",
    [
        "Ethernet1-1",
        "Ethernet1-0",
        "Ethernet01-2",
        "Ethernet1-513",
        "Ethernet1/2-4",
        "Ethernet1,3",
        "Et1-2",
        "Ethernet2-1",
        "Ethernet1-2.1",
    ],
)
def test_unknown_range_forms_are_never_literal_port_names(name):
    with pytest.raises(ConfigError):
        parse("eos", f"interface {name}\n no shutdown\n")


@pytest.mark.parametrize("peer", ["Ethernet2", "Ethernet 02", "Et2", "Ethernet2-3"])
@pytest.mark.parametrize("reverse", [True, False])
def test_overlap_is_rejected_in_either_order(peer, reverse):
    source = ["interface Ethernet1-2\n description LAB\n", f"interface {peer}\n shutdown\n"]
    if reverse:
        source.reverse()
    with pytest.raises(ConfigError):
        parse("eos", "".join(source))


@pytest.mark.parametrize(
    "command",
    [
        "",
        " ip address 192.0.2.1/30\n",
        " mlag 10\n",
        " channel-group 10 mode active\n  no shutdown\n",
    ],
)
def test_routed_addresses_nested_commands_and_unsafe_assignments_cannot_fan_out(command):
    with pytest.raises(ConfigError):
        parse("eos", "interface Ethernet1-2\n" + command)
