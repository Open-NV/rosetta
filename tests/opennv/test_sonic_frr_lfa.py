"""Classic IS-IS local LFA syntax in the bounded SONiC split codec."""

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta import sonic_frr_routing as routing
from opennv_rosetta.frr_split import parse_frr_split, render_frr_split

BASE = (
    "interface Ethernet0\n ip router isis LAB\n"
    " isis fast-reroute lfa level-2\n"
    " isis fast-reroute lfa level-2 exclude interface Ethernet4\n!\n"
    "router isis LAB\n net 49.0001.0000.0000.0001.00\n!\n"
)


def test_classic_lfa_level2_and_exclusion_round_trip():
    config = parse_frr_split(BASE)
    interface = config.isis_interfaces[0]
    assert interface.lfa_level2 is True
    assert interface.lfa_exclude_interfaces == ("Ethernet4",)
    assert parse_frr_split(render_frr_split(config)) == config

    structured = routing.parse(BASE)
    assert routing.parse(routing.render(structured)) == structured
    row = structured["opennv-sonic-frr-routing:routing-config"]["isis-interface"][0]
    assert row["lfa-level2"] is True
    assert row["lfa-exclude-interfaces"] == ["Ethernet4"]


@pytest.mark.parametrize(
    "commands",
    [
        " isis fast-reroute lfa level-1\n",
        " isis fast-reroute lfa level-2 exclude interface Ethernet4\n",
        " isis fast-reroute lfa level-2\n"
        " isis fast-reroute lfa level-2 exclude interface Ethernet4\n"
        " isis fast-reroute lfa level-2 exclude interface Ethernet4\n",
        " isis fast-reroute lfa level-2 node-protection\n",
        " isis fast-reroute ti-lfa level-2\n",
        " isis fast-reroute lfa level-2\n isis fast-reroute lfa level-2\n",
        " isis fast-reroute lfa level-2\n isis fast-reroute lfa level-2 exclude interface bad-if\n",
        " isis passive\n isis fast-reroute lfa level-2\n"
        " isis fast-reroute lfa level-2 exclude interface Ethernet4\n",
        " isis passive\n isis fast-reroute lfa level-2\n",
        " isis fast-reroute lfa level-2\n"
        " isis fast-reroute lfa level-2 exclude interface Ethernet0\n",
    ],
)
def test_unsupported_or_ambiguous_lfa_forms_fail_closed(commands):
    text = (
        "interface Ethernet0\n ip router isis LAB\n"
        + commands
        + "!\nrouter isis LAB\n net 49.0001.0000.0000.0001.00\n!\n"
    )
    with pytest.raises(ConfigError):
        parse_frr_split(text)


def test_lfa_level_must_be_active_and_structured_input_must_be_consistent():
    with pytest.raises(ConfigError):
        parse_frr_split(BASE.replace(" net ", " is-type level-1\n net "))
    for key, value in (
        ("lfa-level2", False),
        ("lfa-level2", 1),
        ("lfa-exclude-interfaces", "Ethernet4"),
        ("lfa-exclude-interfaces", ["Ethernet0"]),
        ("lfa-exclude-interfaces", ["Ethernet4", "Ethernet4"]),
    ):
        data = routing.parse(BASE)
        data[routing.ROOT]["isis-interface"][0][key] = value
        with pytest.raises(ConfigError):
            routing.render(data)
