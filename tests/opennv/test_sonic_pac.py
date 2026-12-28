import json
from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.sonic_pac import PacCommand, PacConfig, parse, render, validate

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "fixtures" / "cli" / "sonic.json"


def _fixture():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_pac_fixture_replays_without_execution_and_round_trips():
    fixture = _fixture()
    assert fixture["source"] == "https://github.com/sonic-net/SONiC/pull/1655"
    assert fixture["verification"] == [
        "show authentication interface",
        "show authentication clients",
        "show mab interface",
        "show dot1x",
    ]
    parsed = parse(fixture["native"])
    assert render(parsed) == fixture["native"]
    assert parse(render(parsed)) == parsed


@pytest.mark.parametrize(
    "text",
    [
        "config interface mab Ethernet1 enable -a pap\n",
        "config dot1x system-auth-control enable\nconfig interface authentication reauth-period Ethernet1 120\n",
        "config dot1x system-auth-control enable\nconfig interface authentication reauth-period Ethernet1 120\nconfig interface authentication periodic Ethernet1 enable\n",
        "config dot1x system-auth-control enable\nconfig interface mab Ethernet1 enable -a chap\n",
        "config dot1x system-auth-control enable\nconfig interface mab Ethernet1 enable -a pap --password fake\n",
        "config dot1x system-auth-control enable\nconfig interface authentication max-users Ethernet1 5\n",
        "config dot1x system-auth-control enable\nconfig interface authentication reauth-period Ethernet1 121\n",
        "config dot1x system-auth-control enable\nconfig interface authentication host-mode Ethernet1 single-host\n",
        "config dot1x system-auth-control enable\nconfig interface authentication host-mode Ethernet1 multi-auth\nconfig interface authentication port-control Ethernet1 auto\n",
        "config dot1x system-auth-control enable\nconfig interface mab Ethernet1 enable -a pap\nconfig interface mab Ethernet1 enable -a pap\n",
        "config dot1x system-auth-control enable\nconfig interface mab Ethernet01 enable -a pap\n",
        "config dot1x system-auth-control enable\nconfig interface mab Ethernet1 enable -a pap extra\n",
        "config dot1x system-auth-control enable\nconfig interface authentication priority Ethernet1 dot1x # comment\n",
    ],
)
def test_parser_rejects_unknown_or_out_of_order_pac_commands(text):
    with pytest.raises(ConfigError):
        parse(text)


def test_parser_rejects_credential_markers_without_echoing_input():
    text = "config dot1x system-auth-control enable\nconfig interface mab Ethernet1 enable --password sentinel\n"
    with pytest.raises(ConfigError) as error:
        parse(text)
    assert "sentinel" not in str(error.value)


@pytest.mark.parametrize(
    "config",
    [
        PacConfig(()),
        PacConfig((PacCommand("system-auth-control"), PacCommand("unknown", "Ethernet1"))),
        PacConfig((PacCommand("system-auth-control"), PacCommand([], "Ethernet1"))),
        PacConfig((PacCommand("system-auth-control"), PacCommand("mab", "Ethernet1", 1))),
        PacConfig(
            (PacCommand("system-auth-control"), PacCommand("reauth-period", "Ethernet1", 120))
        ),
        PacConfig(
            (
                PacCommand("system-auth-control"),
                PacCommand("periodic", "Ethernet1"),
                PacCommand("reauth-period", "Ethernet1", True),
            )
        ),
    ],
)
def test_typed_pac_config_fails_closed(config):
    with pytest.raises(ConfigError):
        validate(config)


def test_parser_rejects_empty_text_and_nul():
    for text in ("", "\x00"):
        with pytest.raises(ConfigError):
            parse(text)


def test_periodic_reauthentication_sequence_is_accepted():
    text = (
        "config dot1x system-auth-control enable\n"
        "config interface authentication periodic Ethernet1 enable\n"
        "config interface authentication reauth-period Ethernet1 120\n"
    )
    assert render(parse(text)) == text


@pytest.mark.parametrize("count", [1, 5, 6, 15, 16])
@pytest.mark.parametrize("seconds", [1, 60, 120, 3600, 65535])
def test_pinned_timer_and_user_limits(count, seconds):
    native = (
        _fixture()["native"]
        .replace("Ethernet1 120", f"Ethernet1 {seconds}")
        .replace("Ethernet1 6\n", f"Ethernet1 {count}\n")
    )
    model = parse(native)
    assert render(model) == native
    assert [c.number for c in model.commands if c.number is not None] == [seconds, count]


@pytest.mark.parametrize(
    "source,bad",
    [
        ("Ethernet1 120", "Ethernet1 65536"),
        ("Ethernet1 120", "Ethernet1 0"),
        ("Ethernet1 6", "Ethernet1 17"),
        ("Ethernet1 6", "Ethernet1 0"),
        ("host-mode Ethernet1", "host-mode Ethernet2"),
    ],
)
def test_timer_and_user_dependencies(source, bad):
    with pytest.raises(ConfigError):
        parse(_fixture()["native"].replace(source, bad))


def test_separate_from_sonic_config_db_and_linked_to_feature():
    import csv

    from opennv_rosetta import parse as parse_device

    fixture = _fixture()
    with pytest.raises(ConfigError):
        parse_device("sonic", fixture["native"])
    with (ROOT / "inventory/gaps.csv").open() as stream:
        indexed = [r for r in csv.DictReader(stream) if r["setup_cli_examples"]]
    assert [(r["platform"], r["feature"], r["setup_cli_examples"]) for r in indexed] == [
        ("sonic", fixture["feature"], "fixtures/cli/sonic.json")
    ]


def test_conflicting_db_examples_are_distinct_and_require_review():
    from opennv_rosetta import check_device, inspect, translate
    from opennv_rosetta import parse as parse_device

    rows = json.loads((ROOT / "fixtures/research/sonic.json").read_text())
    cases = [r for r in rows if r["id"].startswith("sonic-pac-db-")]
    assert len(cases) == 4
    variants = set()
    for case in cases:
        cfg = json.loads(case["native"])
        variants.add(
            (
                cfg["HOSTAPD_GLOBAL_CONFIG"]["global"]["dot1x_system_auth_control"],
                cfg["PAC_PORT_CONFIG"]["Ethernet4"]["host_control_mode"],
            )
        )
        assert inspect("sonic", case["native"]).native() == case["native"]
        device = parse_device("sonic", case["native"])
        assert json.loads(translate("sonic", device)) == cfg
        report = check_device("sonic", case["native"])
        assert not report.passed_offline_checks
        assert "sonic-pac-release-and-dialect-unverified" in report.candidate.issues
    assert variants == {("enable", "multi_auth"), ("true", "multi-auth")}
