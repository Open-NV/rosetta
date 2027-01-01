from __future__ import annotations

import pytest

from opennv_rosetta import pfc
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect

CASES = {
    "eos": (
        "interface Ethernet1\n"
        " priority-flow-control on\n"
        " priority-flow-control priority 3 no-drop\n"
        " priority-flow-control priority 4 drop\n",
        {
            "profile": "eos",
            "interface": [
                {
                    "name": "Ethernet1",
                    "mode": "on",
                    "priority": [
                        {"id": 3, "disposition": "no-drop"},
                        {"id": 4, "disposition": "drop"},
                    ],
                }
            ],
        },
    ),
    "nxos": (
        "interface Ethernet1/1\n priority-flow-control mode auto\n",
        {"profile": "nxos", "interface": [{"name": "Ethernet1/1", "mode": "auto"}]},
    ),
    "iosxr": (
        "interface HundredGigE0/0/0/0\n priority-flow-control mode on\n",
        {"profile": "iosxr", "interface": [{"name": "HundredGigE0/0/0/0", "mode": "on"}]},
    ),
}


@pytest.mark.parametrize("profile", CASES)
def test_existing_hardware_native_forms_project_and_render(profile):
    native, expected = CASES[profile]
    projection = pfc.Projection(profile)
    for statement in inspect(profile, native).statements:
        if statement.command.startswith("priority-flow-control"):
            assert projection.consume(statement)
    assert projection.data() == expected
    assert pfc.render(profile, expected) == native


def test_existing_pfc_hardware_fixture_commands_are_covered():
    import json
    from pathlib import Path

    fixture_dir = Path(__file__).parents[2] / "fixtures/hardware"
    for profile in ("eos", "nxos", "iosxr"):
        rows = json.loads((fixture_dir / f"{profile}.json").read_text())
        case = next(row for row in rows if row["feature"] == "Lossless Ethernet")
        projection = pfc.Projection(profile)
        for statement in inspect(profile, case["native"]).statements:
            if statement.command.startswith("priority-flow-control"):
                assert projection.consume(statement)
        assert projection.data() is not None


@pytest.mark.parametrize(
    ("profile", "native"),
    [
        ("eos", "interface Ethernet1\n priority-flow-control mode on\n"),
        ("eos", "interface Ethernet1\n priority-flow-control priority 8 no-drop\n"),
        ("eos", "interface Ethernet1\n priority-flow-control priority 3 keep\n"),
        ("eos", "interface Ethernet1\n priority-flow-control on\n priority-flow-control on\n"),
        ("nxos", "interface Ethernet1/1\n priority-flow-control mode negotiate\n"),
        (
            "nxos",
            "interface Ethernet1/1\n priority-flow-control mode on\n priority-flow-control mode off\n",
        ),
        ("iosxr", "interface TenGigE0/0/0/0\n priority-flow-control mode on\n"),
        ("iosxr", "interface HundredGigE0/0/0/0\n priority-flow-control mode off\n"),
        ("iosxr", "priority-flow-control mode on\n"),
    ],
)
def test_unmodeled_or_invalid_native_fails_closed(profile, native):
    projection = pfc.Projection(profile)
    with pytest.raises(ConfigError):
        for statement in inspect(profile, native).statements:
            if statement.command.startswith("priority-flow-control"):
                projection.consume(statement)
        projection.data()


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "ios", "interface": [{"name": "Ethernet1", "mode": "on"}]},
        {"profile": "nxos", "interface": [{"name": "Ethernet1/1", "mode": "on", "priority": []}]},
        {"profile": "eos", "interface": [{"name": "Ethernet1", "mode": "off"}]},
        {"profile": "eos", "interface": [{"name": "Ethernet1"}]},
        {"profile": "eos", "interface": [{"name": "Ethernet1", "priority": []}]},
        {"profile": "nxos", "interface": [{"name": "Ethernet1/1"}]},
        {"profile": "iosxr", "interface": [{"name": "HundredGigE0/0/0/0"}]},
        {"profile": "iosxr", "interface": [{"name": "HundredGigE0/0/0/0", "mode": "off"}]},
        {
            "profile": "eos",
            "interface": [
                {
                    "name": "Ethernet1",
                    "mode": "on",
                    "priority": [{"id": 3, "disposition": ["no-drop"]}],
                }
            ],
        },
        {
            "profile": "eos",
            "interface": [
                {
                    "name": "Ethernet1",
                    "mode": "on",
                    "priority": [
                        {"id": 3, "disposition": "no-drop"},
                        {"id": 3, "disposition": "drop"},
                    ],
                }
            ],
        },
    ],
)
def test_invalid_typed_candidates_reject(data):
    with pytest.raises(ConfigError):
        pfc.validate(data)


def test_nxos_active_pfc_conflicts_with_explicit_link_pause():
    data = {"profile": "nxos", "interface": [{"name": "Ethernet1/1", "mode": "on"}]}
    rows = [
        {
            "name": "Ethernet1/1",
            "config": {"ethernet": {"profile": "nxos", "receive-pause": True}},
        }
    ]
    with pytest.raises(ConfigError):
        pfc.validate_pause_conflicts(data, rows)
    pfc.validate_pause_conflicts(
        {"profile": "nxos", "interface": [{"name": "Ethernet1/1", "mode": "off"}]}, rows
    )
    pfc.validate_pause_conflicts(
        {"profile": "nxos", "interface": [{"name": "Ethernet1/1", "mode": "on"}]},
        [{"name": "Ethernet1/1", "config": {"ethernet": {"send-pause": False}}}],
    )


def test_other_profiles_leave_pause_interaction_for_platform_review():
    pfc.validate_pause_conflicts(
        {"profile": "eos", "interface": [{"name": "Ethernet1", "mode": "on"}]},
        [{"name": "Ethernet1", "config": {"ethernet": {"receive-pause": True}}}],
    )


def test_cross_profile_render_is_rejected():
    data = {"profile": "nxos", "interface": [{"name": "Ethernet1/1", "mode": "auto"}]}
    with pytest.raises(ConfigError):
        pfc.render("eos", data)


@pytest.mark.parametrize("mode", ["auto", "on"])
def test_pause_and_active_pfc_conflict_on_same_nexus_port_only(mode):
    from opennv_rosetta import parse, translate

    first = (
        "interface Ethernet1/1\n description TRANSIT\n priority-flow-control mode " + mode + "\n"
    )
    with pytest.raises(ConfigError):
        parse("nxos", first + " flowcontrol receive on\n")
    separate = first + " flowcontrol receive off\ninterface Ethernet1/2\n flowcontrol receive on\n"
    model = parse("nxos", separate)
    native = translate("nxos", model)
    assert native.count("interface Ethernet1/1\n") == 1
    assert parse("nxos", native) == model


def test_single_interface_stanza_per_port_including_unsorted_priorities():
    from opennv_rosetta import parse, translate

    cli = (
        "interface Ethernet2\n description LAB ETH\n priority-flow-control on\n"
        " priority-flow-control priority 5 no-drop\n priority-flow-control priority 1 drop\n"
        "interface Ethernet3\n priority-flow-control on\n"
    )
    model = parse("eos", cli)
    output = translate("eos", model)
    assert output.count("interface Ethernet") == 2
    assert parse("eos", output) == model


@pytest.mark.parametrize("priority", range(8))
@pytest.mark.parametrize("disposition", ["drop", "no-drop"])
def test_priority_only_is_a_fragment_and_never_enables_eos_pfc(priority, disposition):
    from opennv_rosetta import check_device, parse, translate

    command = f"priority-flow-control priority {priority} {disposition}"
    native = f"interface Ethernet1\n {command}\n"
    model = parse("eos", native)
    row = model["opennv-rosetta:device"]["pfc"]["interface"][0]
    assert row == {"name": "Ethernet1", "priority": [{"id": priority, "disposition": disposition}]}
    output = translate("eos", model)
    assert output == native + "!\n"
    assert parse("eos", output) == model
    result = check_device("eos", native, readback=output)
    assert not result.passed_offline_checks
    for item in (result.candidate, result.readback):
        assert "eos-pfc-enablement-unspecified" in item.issues
        assert "pfc-queue-and-peer-review-required" in item.issues
    row["mode"] = None
    with pytest.raises(ConfigError):
        translate("eos", model)


def test_explicit_pfc_mode_is_scoped_to_its_own_port():
    from opennv_rosetta import check_device, parse, translate

    fragment = "interface Ethernet1\n priority-flow-control priority 5 no-drop\n"
    enabled = "interface Ethernet2\n priority-flow-control on\n priority-flow-control priority 5 no-drop\n"
    for text in (fragment + enabled, enabled + fragment):
        model = parse("eos", text)
        result = translate("eos", model)
        assert result.count("priority-flow-control on") == 1
        assert fragment in result and enabled in result
        assert "eos-pfc-enablement-unspecified" in check_device("eos", text).candidate.issues
    assert "eos-pfc-enablement-unspecified" not in check_device("eos", enabled).candidate.issues
