from dataclasses import replace

import pytest

from opennv_rosetta.frr_rip import (
    SplitHorizon,
    parse_frr_rip,
    render_frr_rip,
    validate_frr_rip,
)
from opennv_rosetta.model import ConfigError
from opennv_rosetta.sonic_frr_rip import ROOT, parse, render, validate

SOURCE = """router rip
 version 2
 network Ethernet0
 network Ethernet1
!
router ripng
 network Ethernet0
 network Ethernet1
!
interface Ethernet0
 ip rip split-horizon
 ipv6 ripng split-horizon poisoned-reverse
!
interface Ethernet1
 no ip rip split-horizon
 no ipv6 ripng split-horizon
!
"""


def test_interface_split_horizon_family_modes_round_trip_without_loss():
    config = parse_frr_rip(SOURCE)
    rip, ripng = config.protocols
    assert rip.split_horizon == (
        SplitHorizon("Ethernet0", "enabled"),
        SplitHorizon("Ethernet1", "disabled"),
    )
    assert ripng.split_horizon == (
        SplitHorizon("Ethernet0", "poisoned-reverse"),
        SplitHorizon("Ethernet1", "disabled"),
    )
    rendered = render_frr_rip(config)
    assert parse_frr_rip(rendered) == config
    assert " ip rip split-horizon\n" in rendered
    assert " no ip rip split-horizon\n" in rendered
    assert " ipv6 ripng split-horizon poisoned-reverse\n" in rendered


def test_omission_is_distinct_from_explicit_enabled_default():
    omitted = parse_frr_rip("router rip\n version 2\n network Ethernet0\n")
    explicit = parse_frr_rip(
        "router rip\n version 2\n network Ethernet0\n!\n"
        "interface Ethernet0\n ip rip split-horizon\n"
    )
    assert omitted.protocols[0].split_horizon == ()
    assert explicit.protocols[0].split_horizon == (SplitHorizon("Ethernet0", "enabled"),)
    assert parse_frr_rip(render_frr_rip(omitted)) == omitted
    assert parse_frr_rip(render_frr_rip(explicit)) == explicit


@pytest.mark.parametrize(
    "line",
    [
        " ip rip split-horizon poisoned-reverse",  # missing interface context
        " no ip rip split-horizon poisoned-reverse",
        " ip rip split-horizon disable",
        " ipv6 ripng split-horizon disable",
        " ip rip split-horizon",
    ],
)
def test_unsupported_or_unscoped_cli_is_rejected(line):
    if line.startswith(" ip rip") or line.startswith(" ipv6") or line.startswith(" no ip"):
        text = "router rip\n version 2\n network Ethernet0\n" + line + "\n"
    else:
        text = line + "\n"
    with pytest.raises(ConfigError):
        parse_frr_rip(text)


def test_interface_mode_must_be_declared_by_matching_protocol_network():
    config = parse_frr_rip("router rip\n version 2\n network Ethernet0\n")
    bad = replace(
        config,
        protocols=(
            replace(
                config.protocols[0],
                split_horizon=(SplitHorizon("Ethernet1", "enabled"),),
            ),
        ),
    )
    with pytest.raises(ConfigError):
        validate_frr_rip(bad)


def test_duplicate_family_command_in_interface_is_rejected():
    text = (
        "router rip\n version 2\n network Ethernet0\n!\n"
        "interface Ethernet0\n ip rip split-horizon\n"
        " no ip rip split-horizon\n"
    )
    with pytest.raises(ConfigError):
        parse_frr_rip(text)


@pytest.mark.parametrize(
    "text",
    [
        "router rip\n version 2\n network Ethernet0\n!\ninterface Ethernet0\n",
        "router rip\n version 2\n network Ethernet0\n!\n"
        "interface Ethernet0\n ipv6 ripng split-horizon\n",
    ],
)
def test_empty_or_missing_family_interface_context_is_rejected(text):
    with pytest.raises(ConfigError):
        parse_frr_rip(text)


def test_yang_json_adapter_preserves_split_horizon_modes():
    candidate = parse(SOURCE)
    assert validate(candidate) == candidate
    assert candidate[ROOT]["protocol"][0]["split-horizon"] == [
        {"interface": "Ethernet0", "mode": "enabled"},
        {"interface": "Ethernet1", "mode": "disabled"},
    ]
    assert candidate[ROOT]["protocol"][1]["split-horizon"] == [
        {"interface": "Ethernet0", "mode": "poisoned-reverse"},
        {"interface": "Ethernet1", "mode": "disabled"},
    ]
    assert parse(render(candidate)) == candidate


@pytest.mark.parametrize(
    "mutate",
    [
        lambda data: data[ROOT]["protocol"][0]["split-horizon"][0].update(mode="poisoned"),
        lambda data: data[ROOT]["protocol"][0]["split-horizon"][0].update(interface="Ethernet9"),
        lambda data: data[ROOT]["protocol"][0]["split-horizon"].append(
            {"interface": "Ethernet0", "mode": "disabled"}
        ),
    ],
)
def test_yang_adapter_rejects_invalid_or_unscoped_horizon_data(mutate):
    candidate = parse(SOURCE)
    mutate(candidate)
    with pytest.raises(ConfigError):
        validate(candidate)


def test_yang_adapter_rejects_horizon_on_missing_protocol_interface():
    candidate = parse(SOURCE)
    candidate[ROOT]["protocol"][1]["network"].remove("Ethernet1")
    with pytest.raises(ConfigError):
        validate(candidate)


def test_port_stanzas_preserve_family_order_even_when_only_one_mentions_the_first_port():
    model = parse(SOURCE)
    model[ROOT]["protocol"][0]["split-horizon"].pop(0)
    assert parse(render(model)) == model


def test_impossible_combined_interface_order_is_rejected():
    model = parse(SOURCE)
    model[ROOT]["protocol"][1]["split-horizon"].reverse()
    with pytest.raises(ConfigError):
        render(model)


def test_interface_is_closed_by_a_top_level_statement():
    model = SOURCE.split("interface Ethernet0")[0]
    text = "interface Ethernet0\n ip rip split-horizon\n"
    text += "ip prefix-list IN seq 10 permit 192.0.2.0/24\n no ipv6 ripng split-horizon\n"
    text += model.replace(" version 2", " version 2\n distribute-list prefix IN in Ethernet0")
    with pytest.raises(ConfigError):
        parse_frr_rip(text)


def test_negating_the_full_poison_command_is_not_normalized_to_disabling_split_horizon():
    text = (
        "router rip\n version 2\n network Ethernet0\nrouter ripng\n network Ethernet0\n!\n"
        "interface Ethernet0\n no ip rip split-horizon poisoned-reverse\n"
        " no ipv6 ripng split-horizon poisoned-reverse\n"
    )
    result = parse(text)
    for protocol in result[ROOT]["protocol"]:
        assert protocol["split-horizon"] == [
            {"interface": "Ethernet0", "mode": "negated-poison-reverse"}
        ]
    assert render(result) == text
