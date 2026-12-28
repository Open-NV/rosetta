from types import SimpleNamespace

import pytest

from opennv_rosetta.ethernet_breakout import Projection, render, validate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect


@pytest.mark.parametrize(
    ("profile", "native", "expected"),
    [
        (
            "iosxe",
            "hw-module breakout module 1 port 1-2 switch 1\n",
            {
                "profile": "iosxe",
                "module-breakout": [{"module": 1, "port-range": "1-2", "switch": 1}],
            },
        ),
        (
            "iosxe",
            "hw-module breakout module 1 port 1 switch 2\n",
            {
                "profile": "iosxe",
                "module-breakout": [{"module": 1, "port-range": "1", "switch": 2}],
            },
        ),
        (
            "eos",
            "hardware port-group 1 select Et15/1-4\n",
            {"profile": "eos", "port-group": [{"group": 1, "mode": "Et15/1-4"}]},
        ),
        (
            "eos",
            "hardware port-group 1 select Et17-20\n",
            {"profile": "eos", "port-group": [{"group": 1, "mode": "Et17-20"}]},
        ),
    ],
)
def test_documented_examples_roundtrip(profile, native, expected):
    projection = Projection(profile)
    statements = inspect(profile, native).statements
    assert len(statements) == 1
    assert projection.consume(statements[0])
    assert projection.data() == expected

    second = Projection(profile)
    for statement in inspect(profile, render(profile, expected)).statements:
        assert second.consume(statement)
    assert second.data() == expected


def test_non_global_statement_is_not_consumed():
    statement = SimpleNamespace(
        parents=("interface TenGigabitEthernet1/0/1",),
        command="hw-module breakout module 1 port 1 switch 1",
    )
    assert not Projection("iosxe").consume(statement)


@pytest.mark.parametrize(
    ("profile", "command"),
    [
        ("iosxe", "hw-module breakout module 2 port 1 switch 1"),
        ("iosxe", "hw-module breakout module 1 port 1-5 switch 1"),
        ("iosxe", "hw-module breakout module 1 port 2-1 switch 1"),
        ("iosxe", "hw-module breakout module 1 port 1 switch 0"),
        ("iosxe", "hw-module breakout module 1 port 1 switch 1 extra"),
        ("eos", "hardware port-group 2 select Et15/1-4"),
        ("eos", "hardware port-group 1 select Et15/1-8"),
        ("eos", "hardware port-group 1 select Ethernet15/1-4"),
    ],
)
def test_malformed_or_unqualified_forms_fail_closed(profile, command):
    statement = inspect(profile, command + "\n").statements[0]
    with pytest.raises(ConfigError):
        Projection(profile).consume(statement)


def test_overlapping_cisco_port_ranges_are_rejected():
    projection = Projection("iosxe")
    first = inspect("iosxe", "hw-module breakout module 1 port 1-2 switch 1\n").statements[0]
    assert projection.consume(first)
    second = inspect("iosxe", "hw-module breakout module 1 port 2 switch 1\n").statements[0]
    with pytest.raises(ConfigError):
        projection.consume(second)


def test_duplicate_eos_group_is_rejected():
    projection = Projection("eos")
    first = inspect("eos", "hardware port-group 1 select Et15/1-4\n").statements[0]
    projection.consume(first)
    second = inspect("eos", "hardware port-group 1 select Et17-20\n").statements[0]
    with pytest.raises(ConfigError):
        projection.consume(second)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": ["eos"], "port-group": [{"group": 1, "mode": "Et15/1-4"}]},
        {"profile": "eos", "port-group": [{"group": 1, "mode": ["Et15/1-4"]}]},
        {"profile": "eos", "port-group": [{"group": 2, "mode": "Et15/1-4"}]},
        {"profile": "iosxe", "module-breakout": []},
    ],
)
def test_invalid_typed_data_is_rejected(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_cross_profile_render_is_rejected():
    data = {"profile": "eos", "port-group": [{"group": 1, "mode": "Et15/1-4"}]}
    with pytest.raises(ConfigError):
        render("iosxe", data)


@pytest.mark.parametrize("profile", ["iosxe", "eos"])
def test_sourced_hardware_fixture_variants_roundtrip(profile):
    import json
    from pathlib import Path

    from opennv_rosetta import parse, translate

    path = Path(__file__).resolve().parents[2] / "fixtures" / "hardware" / (profile + ".json")
    cases = [
        item for item in json.loads(path.read_text()) if item["feature"] == "Breakout and lanes"
    ]
    assert len(cases) >= 2
    for case in cases:
        model = parse(profile, case["native"])
        assert model["opennv-rosetta:device"]["ethernet-breakout"]["profile"] == profile
        assert parse(profile, translate(profile, model)) == model


@pytest.mark.parametrize(
    "selection", ["1-1", "2-2", "4-2", "3-5", "4-4", "01", "1,2", "2-3-4", "0"]
)
def test_invalid_ranges_rejected_on_parse_and_render(selection):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse("iosxe", f"hw-module breakout module 1 port {selection} switch 1\n")
    with pytest.raises(ConfigError):
        render(
            "iosxe",
            {
                "profile": "iosxe",
                "module-breakout": [{"switch": 1, "module": 1, "port-range": selection}],
            },
        )


@pytest.mark.parametrize(
    "selection", ["1", "2", "3", "4", "1-2", "1-3", "1-4", "2-3", "2-4", "3-4"]
)
def test_module_port_choices_preserve_stack_member_and_reject_overlap(selection):
    from opennv_rosetta import parse, translate

    native = f"hw-module breakout module 1 port {selection} switch 8\n"
    assert translate("iosxe", parse("iosxe", native)).strip() == native.strip()
    with pytest.raises(ConfigError):
        parse("iosxe", native + f"hw-module breakout module 1 port {selection[-1]} switch 8\n")


@pytest.mark.parametrize(
    ("profile", "native"),
    [
        ("nxos", "interface breakout module 1 port 1 map 10g-4x\n"),
        ("nxos", "interface breakout module 1 port 52-53 map 10g-4x\n"),
        ("nxos", "interface breakout module 1 port 1 map 25g-4x\n"),
        ("iosxr", "hw-module port-range 0 1 location 0/RP0/CPU0 mode 4x25\n"),
        ("iosxr", "hw-module port-range 2 3 location 0/RP0/CPU0 mode 4x10\n"),
        ("iosxe_sdwan", "hw-module subslot 0/2 breakout 10g port native_port_0\n"),
        ("iosxe_sdwan", "hw-module subslot 0/2 breakout 10g port native_port_4\n"),
        ("iosxe_sdwan", "hw-module subslot 0/2 breakout 10g port all\n"),
    ],
)
def test_added_platform_commands_parse_and_roundtrip(profile, native):
    from opennv_rosetta import parse, translate

    first = parse(profile, native)
    assert first["opennv-rosetta:device"]["ethernet-breakout"]["profile"] == profile
    assert parse(profile, translate(profile, first)) == first


@pytest.mark.parametrize(
    ("profile", "native"),
    [
        ("nxos", "interface breakout module 2 port 1 map 10g-4x\n"),
        ("nxos", "interface breakout module 1 port 2-2 map 10g-4x\n"),
        ("nxos", "interface breakout module 1 port 2-1 map 10g-4x\n"),
        ("nxos", "interface breakout module 1 port 1 map 100g-1x\n"),
        ("iosxr", "hw-module port-range 1 2 location 0/RP0/CPU0 mode 4x25\n"),
        ("iosxr", "hw-module port-range 0 2 location 0/RP0/CPU0 mode 4x25\n"),
        ("iosxr", "hw-module port-range 0 1 location 0/0/CPU0 mode 4x25\n"),
        ("iosxr", "hw-module port-range 0 1 location 0/RP0/CPU0 mode 4x100\n"),
        ("iosxe_sdwan", "hw-module subslot 0/3 breakout 10g port native_port_0\n"),
        ("iosxe_sdwan", "hw-module subslot 0/2 breakout 25g port native_port_0\n"),
        ("iosxe_sdwan", "hw-module subslot 0/2 breakout 10g port native_port_3\n"),
    ],
)
def test_added_platform_malformed_and_out_of_scope_forms_fail_closed(profile, native):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize(
    ("profile", "first", "second"),
    [
        (
            "nxos",
            "interface breakout module 1 port 1-3 map 10g-4x\n",
            "interface breakout module 1 port 3 map 25g-4x\n",
        ),
        (
            "iosxr",
            "hw-module port-range 0 1 location 0/RP0/CPU0 mode 4x25\n",
            "hw-module port-range 0 1 location 0/RP0/CPU0 mode 4x10\n",
        ),
        (
            "iosxe_sdwan",
            "hw-module subslot 0/2 breakout 10g port all\n",
            "hw-module subslot 0/2 breakout 10g port native_port_4\n",
        ),
    ],
)
def test_added_platform_conflicts_fail_closed(profile, first, second):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse(profile, first + second)


def test_added_platform_profiles_keep_native_hardware_example_sources():
    import json
    from pathlib import Path

    from opennv_rosetta import parse, translate

    root = Path(__file__).resolve().parents[2] / "fixtures" / "hardware"
    expected = {"nxos": 1, "iosxr": 1, "iosxe_sdwan": 1}
    for profile, minimum in expected.items():
        cases = [
            case
            for case in json.loads((root / f"{profile}.json").read_text())
            if case["feature"] == "Breakout and lanes"
        ]
        assert len(cases) >= minimum
        for case in cases:
            model = parse(profile, case["native"])
            assert parse(profile, translate(profile, model)) == model


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "nxos", "nxos-breakout": [{"module": 1, "port-range": "1", "map": []}]},
        {
            "profile": "iosxr",
            "xr-port-range": [{"start-port": 0, "end-port": 1, "location": [], "mode": "4x25"}],
        },
        {
            "profile": "iosxe_sdwan",
            "sdwan-subslot-breakout": [{"subslot": "0/2", "speed": "10g", "port-id": []}],
        },
    ],
)
def test_added_profiles_reject_unhashable_typed_fields(data):
    with pytest.raises(ConfigError):
        validate(data)
