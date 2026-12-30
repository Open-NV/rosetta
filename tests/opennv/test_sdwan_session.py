import json
from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.sdwan_session import (
    SDWANSession,
    SDWANStage,
    parse_sdwan_session,
    render_sdwan_session,
)

ROOT = Path(__file__).resolve().parents[2]
PREVIEW = next(
    case["native"]
    for case in json.loads((ROOT / "fixtures/hardware/iosxe_sdwan.json").read_text())
    if case.get("id") == "iosxe-sdwan-system-preview"
)


def test_pending_hardware_preview_round_trips_without_commit():
    session = parse_sdwan_session(PREVIEW)
    assert len(session.stages) == 1
    assert session.stages[0].committed is False
    assert not session.ended
    assert "commit" not in render_sdwan_session(session)


def test_multiple_stages_and_explicit_end_are_preserved():
    source = "config-transaction\n ip name-server 192.0.2.53\ncommit\n ip domain name lab.example\ncommit\nend\n"
    session = parse_sdwan_session(source)
    assert [stage.committed for stage in session.stages] == [True, True]
    assert session.ended
    assert parse_sdwan_session(render_sdwan_session(session)) == session


def test_body_indentation_is_normalized():
    session = parse_sdwan_session("config-transaction\n    ip name-server 192.0.2.53\n")
    expected = parse("iosxe_sdwan", "ip name-server 192.0.2.53")
    assert session.stages[0].candidate == expected


@pytest.mark.parametrize(
    "source",
    [
        " ip name-server 192.0.2.53",
        "config-transaction\n",
        "config-transaction\ncommit\n",
        "config-transaction\n ip name-server 192.0.2.53\nend\n",
        "config-transaction\n ip name-server 192.0.2.53\ncommit\nend\ncommit\n",
        "config-transaction\n ip name-server 192.0.2.53\ncommit force\n",
        "config-transaction\n ip name-server 192.0.2.53\nconfig-transaction\n",
        "config-transaction\n ip name-server 192.0.2.53\n show running-config\n",
        "config-transaction\n ! comment\n ip name-server 192.0.2.53\n",
        "config-transaction\n ip name-server 192.0.2.53\ncommit\ncommit\n",
    ],
)
def test_rejects_unsupported_or_empty_session_syntax(source):
    with pytest.raises(ConfigError):
        parse_sdwan_session(source)


def test_render_rejects_empty_or_boundary_injected_models():
    clean = parse_sdwan_session(PREVIEW).stages[0].candidate
    with pytest.raises(ConfigError):
        render_sdwan_session(SDWANSession((SDWANStage({}, False),)))
    injected = {**clean}
    injected["opennv-rosetta:device"] = {"raw-cli": ["commit"]}
    with pytest.raises(ConfigError):
        render_sdwan_session(SDWANSession((SDWANStage(injected, False),)))


@pytest.mark.parametrize("trailer", ["commit", "commit\nend", ""])
def test_implicit_and_explicit_boundaries_never_change(trailer):
    source = "config-transaction\nsystem\n site-id 71\n upgrade-confirm 30\n!\n" + trailer
    session = parse_sdwan_session(source.replace("\n", "\r\n"))
    assert session.ended is trailer.endswith("end")
    assert session.stages[0].committed is bool(trailer)
    assert parse_sdwan_session(render_sdwan_session(session)) == session


def test_explicit_mode_exits_cannot_end_the_transaction_silently():
    source = "config-transaction\nsystem\n site-id 17\nexit\ncommit"
    session = parse_sdwan_session(source)
    assert parse_sdwan_session(render_sdwan_session(session)) == session
    for bad in ("ip name-server 192.0.2.53\nexit", "system\n site-id 17\nexit\nexit"):
        with pytest.raises(ConfigError):
            parse_sdwan_session("config-transaction\n" + bad + "\ncommit")


def test_mode_separators_after_commit_are_not_pending_changes():
    raw = "config-transaction\n!\nsystem\n site-id 17\n!\ncommit\n!\nend\n"
    session = parse_sdwan_session(raw)
    assert session.ended and len(session.stages) == 1 and session.stages[0].committed
    assert parse_sdwan_session(render_sdwan_session(session)) == session


def test_preserve_order_and_repeated_setting_across_separate_stages():
    raw = "config-transaction\nsystem\n site-id 2\ncommit\nsystem\n site-id 12\n"
    session = parse_sdwan_session(raw)
    assert [stage.committed for stage in session.stages] == [True, False]
    assert [
        stage.candidate["opennv-rosetta:device"]["sd-wan"]["config"]["site-id"]
        for stage in session.stages
    ] == [2, 12]
    assert parse_sdwan_session(render_sdwan_session(session)) == session
    with pytest.raises(ConfigError):
        render_sdwan_session(SDWANSession(tuple(reversed(session.stages))))
    with pytest.raises(ConfigError):
        render_sdwan_session(SDWANSession(session.stages, ended=True))


@pytest.mark.parametrize(
    "command",
    [
        "  commit",
        "rollback 1",
        "request platform software sdwan bootstrap-config save",
        "show configuration",
        "end\ncommit",
        "commit\nend\nsystem\n site-id 2",
        "commit\x0bcommit",
        "banner login ^bad^",
        "commit confirmed",
        "commit\n!\ncommit",
        "abort",
        "do show clock",
    ],
)
def test_reject_hidden_or_unmodeled_operations(command):
    with pytest.raises(ConfigError):
        parse_sdwan_session(f"config-transaction\nsystem\n site-id 4\n{command}")


def test_device_and_addon_inputs_stay_separate_from_saved_sessions():
    from opennv_rosetta import parse_cli_addon

    raw = (ROOT / "fixtures/devices/sdwan-onboarding/ethernet-committed.cfg").read_text()
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", raw)
    with pytest.raises(ConfigError):
        parse_cli_addon(raw)
