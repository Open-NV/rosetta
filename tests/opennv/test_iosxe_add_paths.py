"""Keep AF selection, capabilities and per-peer advertisement independent."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

SOURCES = [("ipv4", "192.0.2.31"), ("ipv6", "2001:db8::31")]


def config(family, address, *commands):
    return (
        f"router bgp 64512\n neighbor {address} remote-as 64513\n"
        f" address-family {family} unicast\n  neighbor {address} activate\n"
        + "".join("  " + line.replace("PEER", address) + "\n" for line in commands)
        + " exit-address-family\n"
    )


@pytest.mark.parametrize("family,address", SOURCES)
@pytest.mark.parametrize("roles", ["send", "receive", "send receive"])
@pytest.mark.parametrize(
    "selection,advertise,expected",
    [
        ("all", "all", {"advertise-all": True}),
        ("group-best", "group-best", {"advertise-group-best": True}),
        ("best 2", "best 2", {"advertise-best": 2}),
        ("best 3", "best 3", {"advertise-best": 3}),
        (
            "all best 3 group-best",
            "best 2 group-best all",
            {"advertise-best": 2, "advertise-group-best": True, "advertise-all": True},
        ),
    ],
)
def test_separate_selection_and_advertisement(
    family, address, roles, selection, advertise, expected
):
    native = config(
        family,
        address,
        "bgp additional-paths send receive",
        f"bgp additional-paths select {selection}",
        f"neighbor PEER additional-paths {roles}",
        f"neighbor PEER advertise additional-paths {advertise}",
    )
    model = parse("iosxe", native)
    af = model[ROOT]["routing"]["bgp"]["afi-safi"][0]
    assert af["path-selection"]["send"] and af["path-selection"]["receive"]
    assert af["peer"][0]["config"]["iosxe-add-paths"] == {
        **dict.fromkeys(roles.split(), True),
        **expected,
    }
    rendered = translate("iosxe", model)
    assert f"  neighbor {address} advertise additional-paths {advertise}\n" in rendered
    assert parse("iosxe", rendered) == model
    result = check_device("iosxe", native)
    assert "iosxe-add-path-negotiation-and-advertisement-review-required" in result.candidate.issues
    assert not result.passed_offline_checks
    for other in ("ios", "iosxe_sdwan", "iosxr", "nxos", "eos", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            translate(other, model)


@pytest.mark.parametrize(
    "command",
    [
        "bgp additional-paths receive",
        "neighbor PEER additional-paths send",
        "neighbor PEER advertise additional-paths best 2",
    ],
)
def test_no_implicit_negotiation_or_selection(command):
    native = config(*SOURCES[1], command)
    model = parse("iosxe", native)
    rendered = translate("iosxe", model)
    assert rendered.count("additional-paths") == 1
    assert command.replace("PEER", SOURCES[1][1]) in rendered
    assert not check_device("iosxe", native).passed_offline_checks
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native)


@pytest.mark.parametrize(
    "commands",
    [
        ["bgp additional-paths receive send"],
        ["bgp additional-paths receive", "bgp additional-paths send"],
        ["bgp additional-paths select all best 0"],
        ["bgp additional-paths select best 3 best 2"],
        ["bgp additional-paths select group-best", "bgp additional-paths select all"],
        ["bgp additional-paths select best 3 group-best xyz"],
        ["neighbor PEER additional-paths send", "neighbor PEER additional-paths receive"],
        ["neighbor PEER additional-paths all"],
        ["neighbor PEER advertise additional-paths"],
        ["neighbor PEER advertise additional-paths best 1"],
        ["neighbor PEER advertise additional-paths best 4"],
        ["neighbor PEER advertise additional-paths all all"],
        [
            "neighbor PEER advertise additional-paths best 2",
            "neighbor PEER advertise additional-paths all",
        ],
        ["neighbor 2001:db8::32 additional-paths send"],
    ],
)
def test_reject_invalid_or_ambiguous_controls(commands):
    with pytest.raises(ConfigError):
        parse("iosxe", config(*SOURCES[1], *commands))


@pytest.mark.parametrize(
    "bad", [{}, {"advertise-all": False}, {"advertise-best": 4}, {"send": False}, {"unknown": True}]
)
def test_reject_invalid_models(bad):
    model = parse("iosxe", config(*SOURCES[0], "neighbor PEER additional-paths send"))
    family = model[ROOT]["routing"]["bgp"]["afi-safi"][0]
    family["peer"][0]["config"]["iosxe-add-paths"] = bad
    with pytest.raises(ConfigError):
        translate("iosxe", model)


def test_complete_add_path_scope_matrix():
    from tools.add_path_matrix import sweep

    assert sweep() == {
        "distinct_round_trips": 4608,
        "input_sha256": "2142960bde0807287324841786bdfe0a5d35eafcf538411ac83c2d1f7c4ca94d",
    }


@pytest.mark.parametrize("family,address", SOURCES)
@pytest.mark.parametrize(
    "selection,advertisement,uncovered",
    [
        ("group-best all", "best 3", True),
        ("group-best", "best 2", True),
        ("best 2", "best 3", True),
        ("best 3", "best 2", False),
        ("all", "group-best", True),
        ("best 3 group-best", "all", True),
        ("best 3 group-best all", "group-best best 2", False),
    ],
)
def test_advertisement_requires_matching_methods(
    family, address, selection, advertisement, uncovered
):
    native = config(
        family,
        address,
        "bgp additional-paths send receive",
        f"bgp additional-paths select {selection}",
        f"neighbor PEER advertise additional-paths {advertisement}",
    )
    result = check_device("iosxe", native)
    assert result.candidate.round_trip
    assert (
        "iosxe-add-path-advertisement-outside-selection" in result.candidate.issues
    ) == uncovered
    assert "iosxe-add-path-advertisement-without-explicit-send" not in result.candidate.issues
    assert not result.passed_offline_checks


@pytest.mark.parametrize("family,address", SOURCES)
@pytest.mark.parametrize(
    "roles,peer,changed,missing_send",
    [
        ("send receive", "receive", True, True),
        ("receive", "send", True, False),
        ("send", "send", False, False),
        ("receive", "receive", False, True),
    ],
)
def test_per_peer_capabilities_take_precedence(family, address, roles, peer, changed, missing_send):
    native = config(
        family,
        address,
        f"bgp additional-paths {roles}",
        "bgp additional-paths select all",
        f"neighbor PEER additional-paths {peer}",
        "neighbor PEER advertise additional-paths all",
    )
    result = check_device("iosxe", native)
    assert result.candidate.round_trip
    assert ("iosxe-add-path-peer-capability-override" in result.candidate.issues) == changed
    assert (
        "iosxe-add-path-advertisement-without-explicit-send" in result.candidate.issues
    ) == missing_send
    assert "iosxe-add-path-advertisement-outside-selection" not in result.candidate.issues
    assert not result.passed_offline_checks
