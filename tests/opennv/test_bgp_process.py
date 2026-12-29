"""Typed global BGP process timers and graceful-restart settings."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.bgp_process import parse_cli
from opennv_rosetta.model import ROOT

BASE = Path(__file__).parents[2]


def round_trip(profile, text):
    model = parse(profile, text)
    rendered = translate(profile, model)
    assert parse(profile, rendered) == model
    return model, rendered


def test_ios_fixture_neighbor_timer_and_global_gr_round_trip():
    model, rendered = round_trip(
        "ios",
        "router bgp 64512\n neighbor 192.0.2.2 remote-as 64513\n"
        " neighbor 192.0.2.2 timers 30 90\n bgp graceful-restart\n",
    )
    bgp = model[ROOT]["routing"]["bgp"]
    assert bgp["neighbor"][0]["config"]["keepalive"] == 30
    assert bgp["config"]["process-tuning"] == {"profile": "ios", "graceful-restart": True}
    assert "bgp graceful-restart" in rendered


def test_nxos_global_timer_and_restart_round_trip():
    model, rendered = round_trip(
        "nxos",
        "router bgp 64512\n timers bgp 30 90\n graceful-restart\n",
    )
    assert model[ROOT]["routing"]["bgp"]["config"]["process-tuning"] == {
        "profile": "nxos",
        "keepalive-interval": 30,
        "hold-time": 90,
        "graceful-restart": True,
    }
    assert "timers bgp 30 90" in rendered and "graceful-restart" in rendered


def test_vyos_stale_path_and_neighbor_gr_round_trip():
    model, rendered = round_trip(
        "vyos",
        "set protocols bgp system-as '64512'\n"
        "set protocols bgp parameters graceful-restart stalepath-time '360'\n"
        "set protocols bgp neighbor '192.0.2.31' remote-as '64513'\n"
        "set protocols bgp neighbor '192.0.2.31' graceful-restart 'enable'\n",
    )
    bgp = model[ROOT]["routing"]["bgp"]
    assert bgp["config"]["process-tuning"] == {"profile": "vyos", "stale-path-time": 360}
    assert "stalepath-time '360'" in rendered
    policy = model[ROOT]["vyos-bgp-policy"]
    assert policy["neighbor"][0]["graceful-restart"] is True


def test_eos_process_timer_and_stale_path_round_trip():
    model, rendered = round_trip(
        "eos",
        "router bgp 64512\n timers bgp 15 45\n graceful-restart\n"
        " graceful-restart stalepath-time 300\n",
    )
    tuning = model[ROOT]["routing"]["bgp"]["config"]["process-tuning"]
    assert tuning == {
        "profile": "eos",
        "keepalive-interval": 15,
        "hold-time": 45,
        "graceful-restart": True,
        "stale-path-time": 300,
    }
    assert "timers bgp 15 45" in rendered
    assert "graceful-restart stalepath-time 300" in rendered


def test_global_timer_ranges_are_profile_specific():
    assert parse_cli("ios", "timers bgp 65535 65535") is not None
    assert parse_cli("nxos", "timers bgp 3600 3600") is not None
    assert parse_cli("eos", "timers bgp 15 45") is not None
    assert parse_cli("iosxe_sdwan", "timers bgp 30 90") is not None
    for profile, text in (("ios", "timers bgp 65536 90"), ("nxos", "timers bgp 3601 90")):
        with pytest.raises(ConfigError):
            parse(profile, f"router bgp 64512\n {text}\n")
    with pytest.raises(ConfigError):
        parse("eos", "router bgp 64512\n timers bgp 15 2\n")
    with pytest.raises(ConfigError):
        parse(
            "vyos",
            "set protocols bgp system-as 64512\n"
            "set protocols bgp parameters graceful-restart stalepath-time 3601\n",
        )


def test_ios_graceful_restart_timers_are_independent_from_explicit_enable():
    model, rendered = round_trip(
        "ios",
        "router bgp 64512\n"
        " bgp graceful-restart restart-time 130\n"
        " bgp graceful-restart stalepath-time 350\n",
    )
    tuning = model[ROOT]["routing"]["bgp"]["config"]["process-tuning"]
    assert tuning == {"profile": "ios", "restart-time": 130, "stale-path-time": 350}
    assert " bgp graceful-restart\n" not in rendered
    assert " bgp graceful-restart restart-time 130" in rendered
    assert " bgp graceful-restart stalepath-time 350" in rendered


def test_ios_explicit_gr_enable_is_preserved_with_timer_commands():
    model, rendered = round_trip(
        "iosxe",
        "router bgp 64512\n bgp graceful-restart\n"
        " bgp graceful-restart restart-time 130\n"
        " bgp graceful-restart stalepath-time 350\n",
    )
    assert model[ROOT]["routing"]["bgp"]["config"]["process-tuning"] == {
        "profile": "iosxe",
        "graceful-restart": True,
        "restart-time": 130,
        "stale-path-time": 350,
    }
    assert rendered.count("bgp graceful-restart") == 3


def test_graceful_restart_timers_validate_native_ranges():
    for profile, command in (
        ("ios", "bgp graceful-restart restart-time 0"),
        ("nxos", "graceful-restart stalepath-time 3601"),
    ):
        with pytest.raises(ConfigError):
            parse(profile, f"router bgp 64512\n {command}\n")


def test_process_tuning_rejects_translation_to_another_native_profile():
    model = parse("nxos", "router bgp 64512\n timers bgp 30 90\n")
    with pytest.raises(ConfigError):
        translate("ios", model)


@pytest.mark.parametrize(
    ("profile", "case_id"),
    [
        ("ios", "ios-bgp-timers"),
        ("nxos", "nxos-bgp-timers-restart"),
        ("vyos", "vyos-bgp-graceful-restart-stale-path"),
    ],
)
def test_named_research_fixtures_round_trip(profile, case_id):
    rows = json.loads((BASE / f"fixtures/research/{profile}.json").read_text())
    case = next(row for row in rows if row["id"] == case_id)
    model, rendered = round_trip(profile, case["native"])
    assert model[ROOT]["routing"]["bgp"]["config"]["process-tuning"]
    assert rendered


@pytest.mark.parametrize("profile", ["ios", "iosxe", "iosxe_sdwan"])
@pytest.mark.parametrize("minimum", [0, 30, 90])
def test_minimum_acceptable_hold_time(profile, minimum):
    model, rendered = round_trip(profile, f"router bgp 64512\n timers bgp 30 90 {minimum}\n")
    assert model[ROOT]["routing"]["bgp"]["config"]["process-tuning"]["minimum-hold-time"] == minimum
    assert f"timers bgp 30 90 {minimum}" in rendered


@pytest.mark.parametrize(
    ("profile", "settings"),
    [
        ("ios", "timers bgp 30 90 91"),
        ("iosxe", "timers bgp 30 90 65536"),
        ("eos", "timers bgp 15 45 30"),
        ("nxos", "timers bgp 15 45 30"),
        ("eos", "timers bgp 3601 7200"),
        ("eos", "timers bgp 15 7201"),
        ("ios", "timers bgp 30 90\n timers bgp 30 100"),
        ("nxos", "graceful-restart restart-time 60\n graceful-restart restart-time 150"),
    ],
)
def test_process_timers_fail_closed(profile, settings):
    with pytest.raises(ConfigError):
        parse(profile, "router bgp 64512\n " + settings + "\n")


def test_nexus_tuning_alone_does_not_add_enable_command():
    _, rendered = round_trip(
        "nxos",
        "router bgp 64512\n graceful-restart restart-time 60\n graceful-restart stalepath-time 250\n",
    )
    assert " graceful-restart" not in rendered.splitlines()


@pytest.mark.parametrize("pair", ["0 0", "1 3", "3600 7200"])
def test_eos_upper_and_lower_limits(pair):
    round_trip("eos", f"router bgp 64512\n timers bgp {pair}\n")


@pytest.mark.parametrize("state", [True, False])
def test_cedge_restart_bound_to_template_profile(state):
    cmd = "bgp graceful-restart" if state else "no bgp graceful-restart"
    model, _ = round_trip("iosxe_sdwan", "router bgp 64512\n " + cmd + "\n timers bgp 30 90 45\n")
    tuning = model[ROOT]["routing"]["bgp"]["config"]["process-tuning"]
    assert tuning["profile"] == "iosxe_sdwan" and tuning["graceful-restart"] is state
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    for unsupported in [
        "bgp graceful-restart restart-time 120",
        "bgp graceful-restart stalepath-time 300",
        "bgp graceful-restart\n no bgp graceful-restart",
    ]:
        with pytest.raises(ConfigError):
            parse("iosxe_sdwan", "router bgp 64512\n " + unsupported + "\n")
