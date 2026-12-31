import json
from pathlib import Path

import pytest

from opennv_rosetta.frr_rip import (
    DistributeFilter,
    FrrRipConfig,
    PrefixEntry,
    PrefixList,
    RipProtocol,
    parse_frr_rip,
    render_frr_rip,
    validate_frr_rip,
)
from opennv_rosetta.model import ConfigError

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "lab" / "sonic" / "rip" / "cases.json"
CAPTURE = ROOT / "fixtures" / "captures" / "sonic" / "rip" / "vtysh.json"


def test_all_fourteen_local_cases_match_the_typed_acceptance_boundary():
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    captured = json.loads(CAPTURE.read_text(encoding="utf-8"))
    assert len(cases) == 14
    assert captured["matched"] is True
    assert set(captured["results"]) == {item["id"] for item in cases}
    for case in cases:
        result = captured["results"][case["id"]]
        if case["expect_syntax"]:
            parsed = parse_frr_rip(case["native"])
            assert parse_frr_rip(render_frr_rip(parsed)) == parsed
            assert result["exit"] == 0
            assert result["unknown_command"] is False
        else:
            with pytest.raises(ConfigError):
                parse_frr_rip(case["native"])
            assert result["exit"] == 2
            assert result["unknown_command"] is True


def test_partner_filters_resolve_by_protocol_family_and_interface():
    config = parse_frr_rip(
        "ip prefix-list PARTNER-IN seq 10 permit 192.0.2.0/24\n"
        "ip prefix-list PARTNER-OUT seq 10 permit 198.51.100.0/24\n"
        "router rip\n version 2\n network Ethernet0\n"
        " distribute-list prefix PARTNER-IN in Ethernet0\n"
        " distribute-list prefix PARTNER-OUT out Ethernet0\n"
    )
    protocol = config.protocols[0]
    assert protocol.kind == "rip"
    assert protocol.version == 2
    assert protocol.filters == (
        DistributeFilter("ipv4", "PARTNER-IN", "in", "Ethernet0"),
        DistributeFilter("ipv4", "PARTNER-OUT", "out", "Ethernet0"),
    )
    assert [item.family for item in config.prefix_lists] == ["ipv4", "ipv4"]


def test_prefix_length_ranges_parse_canonically_and_round_trip_for_both_families():
    source = (
        "ip prefix-list V4 seq 10 deny 0.0.0.0/0 le 32\n"
        "ip prefix-list V4 seq 20 permit 192.0.2.0/24 le 28 ge 26\n"
        "ipv6 prefix-list V6 seq 10 deny ::/0 le 128\n"
        "ipv6 prefix-list V6 seq 20 permit 2001:db8::/32 ge 48 le 64\n"
        "router rip\n version 2\n network Ethernet0\n"
        " distribute-list prefix V4 in Ethernet0\n"
        "!\nrouter ripng\n network Ethernet0\n"
        " ipv6 distribute-list prefix V6 in Ethernet0\n"
    )
    config = parse_frr_rip(source)
    assert config.prefix_lists[0].entries == (
        PrefixEntry(10, "deny", "0.0.0.0/0", le=32),
        PrefixEntry(20, "permit", "192.0.2.0/24", ge=26, le=28),
    )
    assert config.prefix_lists[1].entries[0] == PrefixEntry(10, "deny", "::/0", le=128)
    rendered = render_frr_rip(config)
    assert "permit 192.0.2.0/24 ge 26 le 28" in rendered
    assert parse_frr_rip(rendered) == config


@pytest.mark.parametrize(
    "line",
    [
        "ip prefix-list P seq 10 permit 192.0.2.0/24 ge 23",
        "ip prefix-list P seq 10 permit 192.0.2.0/24 le 33",
        "ipv6 prefix-list P seq 10 permit 2001:db8::/32 ge 129",
        "ip prefix-list P seq 10 permit 192.0.2.0/24 ge 28 le 27",
        "ip prefix-list P seq 10 permit 192.0.2.0/24 ge 24 ge 25",
        "ip prefix-list P seq 10 permit 192.0.2.0/24 le 28 blah 30",
        "ip prefix-list P seq 10 permit 192.0.2.0/24 le -1",
        "ip prefix-list P seq 10 permit 192.0.2.0/24 le 01",
    ],
)
def test_malformed_or_out_of_bounds_prefix_length_ranges_fail(line):
    with pytest.raises(ConfigError):
        parse_frr_rip(line + "\nrouter rip\n version 2\n network Ethernet0\n")


@pytest.mark.parametrize(
    "entry,family",
    [
        (PrefixEntry(10, "permit", "192.0.2.0/24", ge=True), "ipv4"),
        (PrefixEntry(10, "permit", "192.0.2.0/24", le=33), "ipv4"),
        (PrefixEntry(10, "permit", "2001:db8::/32", ge=129), "ipv6"),
        (PrefixEntry(10, "permit", "192.0.2.0/24", ge=28, le=27), "ipv4"),
        (PrefixEntry(10, "permit", "192.0.2.0/24", ge=23), "ipv4"),
    ],
)
def test_invalid_typed_prefix_length_ranges_fail(entry, family):
    config = FrrRipConfig(
        (PrefixList(family, "P", (entry,)),),
        (RipProtocol("rip" if family == "ipv4" else "ripng", ("Ethernet0",), version=2 if family == "ipv4" else None),),
    )
    with pytest.raises(ConfigError):
        validate_frr_rip(config)


def test_passive_and_timers_are_context_scoped_and_normalized():
    config = parse_frr_rip(
        "router rip\n version 2\n network Ethernet0\n network Ethernet4\n"
        " passive-interface Ethernet4\n timers basic 30 180 120\n"
        "!\nrouter ripng\n network Ethernet0\n network Ethernet4\n"
        " passive-interface Ethernet4\n timers basic 30 180 120\n"
    )
    assert [item.kind for item in config.protocols] == ["rip", "ripng"]
    assert config.protocols[0].timers == (30, 180, 120)
    assert config.protocols[1].passive_interfaces == ("Ethernet4",)
    assert parse_frr_rip(render_frr_rip(config)) == config


@pytest.mark.parametrize(
    "text",
    [
        "router rip\n version 1\n network Ethernet0\n",
        "router rip\n network Ethernet0\n",
        "router ripng\n version 2\n network Ethernet0\n",
        "router rip\n version 2\n network Ethernet0\n timers basic 0 180 120\n",
        "router ripng\n network Ethernet0\n timers basic 30 0 120\n",
        "router rip\n version 2\n network Ethernet0\n rosetta-unsupported-tail\n",
        "router ripng\n network Ethernet0\n rosetta-unsupported-tail\n",
        "router rip\n version 2\n distribute-list prefix MISSING in Ethernet0\n network Ethernet0\n",
        "ip prefix-list P seq 10 permit 2001:db8::/32\nrouter rip\n version 2\n network Ethernet0\n",
        "ipv6 prefix-list P seq 10 permit 192.0.2.0/24\nrouter ripng\n network Ethernet0\n",
        "ip prefix-list P seq 10 permit 192.0.2.0/24\nrouter rip\n version 2\n network Ethernet4\n distribute-list prefix P in Ethernet0\n",
        "ip prefix-list P seq 10 permit 192.0.2.0/24\nrouter rip\n version 2\n network Ethernet0\n distribute-list prefix P in Ethernet0\n distribute-list prefix P in Ethernet0\n",
        "ip prefix-list P seq 10 permit 192.0.2.1/24\nrouter rip\n version 2\n network Ethernet0\n distribute-list prefix P in Ethernet0\n",
        "router rip vrf PARTNER\n version 2\n network Ethernet0\n",
        " router rip\n version 2\n network Ethernet0\n",
        "router rip\n  network Ethernet0\n version 2\n",
        "router rip\n version 2\n network Ethernet0\n\tpassive-interface Ethernet0\n",
        "router rip\n version 2\n network Ethernet0\n\u2028unknown\n",
    ],
)
def test_context_reference_and_malformed_inputs_fail_closed(text):
    with pytest.raises(ConfigError):
        parse_frr_rip(text)


def test_invalid_typed_profiles_are_rejected():
    invalid = [
        FrrRipConfig((), ()),
        FrrRipConfig(
            (PrefixList("ipv4", "P", ()),), (RipProtocol("rip", ("Ethernet0",), version=2),)
        ),
        FrrRipConfig(
            (PrefixList("ipv4", "P", (PrefixEntry(0, "permit", "192.0.2.0/24"),)),),
            (RipProtocol("rip", ("Ethernet0",), version=2),),
        ),
        FrrRipConfig(
            (),
            (RipProtocol("rip", ("Ethernet0",), passive_interfaces=("Ethernet4",), version=2),),
        ),
        FrrRipConfig(
            (),
            (RipProtocol("rip", ("Ethernet0",), timers=(30, 0, 120), version=2),),
        ),
        FrrRipConfig(
            (PrefixList("ipv4", "P", (PrefixEntry(10, "permit", "192.0.2.0/24"),)),),
            (
                RipProtocol(
                    "rip",
                    ("Ethernet0",),
                    filters=(DistributeFilter("ipv6", "P", "in", "Ethernet0"),),
                    version=2,
                ),
            ),
        ),
        FrrRipConfig(
            (PrefixList("ipv4", "P", (PrefixEntry(10, "permit", "192.0.2.0/24"),)),),
            (
                RipProtocol(
                    "rip",
                    ("Ethernet0",),
                    filters=(DistributeFilter("ipv4", "P", "in", "Ethernet0"),),
                    version=2,
                ),
                RipProtocol("rip", ("Ethernet4",), version=2),
            ),
        ),
    ]
    for config in invalid:
        with pytest.raises(ConfigError):
            validate_frr_rip(config)


def test_dual_stack_attachments_resolve_even_with_shared_names():
    text = (CASES.parent / "dual-stack-partner.cfg").read_text()
    cfg = parse_frr_rip(text)
    assert len(cfg.prefix_lists) == 4 and len(cfg.protocols) == 2
    assert parse_frr_rip(render_frr_rip(cfg)) == cfg
    for family, process in zip(("ipv4", "ipv6"), cfg.protocols, strict=True):
        assert process.passive_interfaces == ("Ethernet4",)
        assert process.timers == (30, 180, 120)
        assert len(process.filters) == 2 and all(item.family == family for item in process.filters)
    with pytest.raises(ConfigError):
        parse_frr_rip(text.split("\n", 1)[1])


@pytest.mark.parametrize(
    "name",
    [
        "Serial0",
        "ATM0",
        "pppoe0",
        "Ethernet0.0",
        "eth1.4095",
        "eth2.01",
        "eth04",
        "eth1.217.55",
        "Ethernet99999999",
        "eth1.217/24",
        "dead::beef/64",
        "fe80::%eth0/64",
    ],
)
def test_interface_name_cannot_mask_bad_prefix_or_legacy_media(name):
    with pytest.raises(ConfigError):
        parse_frr_rip(f"router rip\n version 2\n network {name}\n")


@pytest.mark.parametrize("name", ["eth0.217", "Ethernet4.1", "PortChannel1.99", "bond3.4094"])
def test_single_tag_ethernet_names_preserve_vid(name):
    source = f"router rip\n version 2\n network {name}\n"
    assert render_frr_rip(parse_frr_rip(source)) == source


def test_floating_point_version_is_not_valid_frr_syntax():
    from dataclasses import replace

    cfg = parse_frr_rip("router rip\n version 2\n network eth0\n")
    with pytest.raises(ConfigError):
        render_frr_rip(replace(cfg, protocols=(replace(cfg.protocols[0], version=2.0),)))
