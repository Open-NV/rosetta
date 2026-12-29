"""CLI round trips for the explicitly unqualified C-NIM candidate."""

import json
import sys

import pytest

from opennv_rosetta import cli
from opennv_rosetta.managed_cnim_storm import ROOT, parse

NATIVE = (
    "interface GigabitEthernet0/1/0\n"
    " storm-control broadcast level 100.00 0.00\n"
    " storm-control multicast level 70.00 50.00\n"
)


def invoke(action, path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["rosetta", action, str(path)])
    cli.main()
    return capsys.readouterr().out


def test_parse_translate_round_trip_uses_candidate_wrapper_and_omits_action_null(
    tmp_path, monkeypatch, capsys
):
    native_path = tmp_path / "candidate.set"
    native_path.write_bytes(NATIVE.replace("\n", "\r\n").encode("ascii"))
    wrapper = json.loads(invoke("parse-cnim-storm", native_path, monkeypatch, capsys))
    assert set(wrapper) == {ROOT}
    assert "action" not in wrapper[ROOT]

    json_path = tmp_path / "candidate.json"
    json_path.write_text(json.dumps(wrapper), encoding="ascii")
    assert invoke("translate-cnim-storm", json_path, monkeypatch, capsys) == NATIVE


@pytest.mark.parametrize(
    "payload",
    [
        b'{"opennv-managed-cnim-storm:candidate":{"action":null}}',
        b'{"opennv-managed-cnim-storm:candidate":{},"extra":true}',
        b'{"opennv-managed-cnim-storm:candidate":{"action":"trap","action":"shutdown"}}',
        b'{"opennv-managed-cnim-storm:candidate":',
        b"\xffsecret-candidate",
        b"{}" * 1025,
    ],
)
def test_translate_rejects_null_duplicate_bad_wrapper_and_oversize_without_echo(
    tmp_path, monkeypatch, capsys, payload
):
    path = tmp_path / "input.json"
    path.write_bytes(payload)
    with pytest.raises(SystemExit) as error:
        invoke("translate-cnim-storm", path, monkeypatch, capsys)
    assert error.value.code == 2
    result = capsys.readouterr()
    assert not result.out
    assert "secret-candidate" not in result.err
    assert 'action":"trap' not in result.err


@pytest.mark.parametrize(
    "payload",
    [
        NATIVE.replace("\n", "\v", 1),
        NATIVE.replace("\n", "\u2028", 1),
        NATIVE.replace("\n", "\r", 1),
        "interface GigabitEthernet0/1/0\n storm-control broadcast level 100.01 0.00\n",
        NATIVE + "x" * 2048,
    ],
)
def test_parse_rejects_ambiguous_separators_range_and_oversized_input_without_echo(
    tmp_path, monkeypatch, capsys, payload
):
    path = tmp_path / "candidate.set"
    path.write_text(payload, encoding="utf-8")
    with pytest.raises(SystemExit) as error:
        invoke("parse-cnim-storm", path, monkeypatch, capsys)
    assert error.value.code == 2
    result = capsys.readouterr()
    assert not result.out
    assert "x" * 64 not in result.err


def test_translate_accepts_only_the_exact_candidate_wrapper(tmp_path, monkeypatch, capsys):
    candidate = parse(NATIVE)
    path = tmp_path / "candidate.json"
    for payload in (
        json.dumps(candidate),
        json.dumps({ROOT: candidate, "other": True}),
    ):
        path.write_text(payload, encoding="ascii")
        with pytest.raises(SystemExit):
            invoke("translate-cnim-storm", path, monkeypatch, capsys)
        assert not capsys.readouterr().out


def test_translate_rejects_explicit_null_action_on_a_complete_candidate(
    tmp_path, monkeypatch, capsys
):
    candidate = parse(NATIVE)
    candidate["action"] = None
    path = tmp_path / "candidate.json"
    path.write_text(json.dumps({ROOT: candidate}), encoding="ascii")
    with pytest.raises(SystemExit) as error:
        invoke("translate-cnim-storm", path, monkeypatch, capsys)
    assert error.value.code == 2
    result = capsys.readouterr()
    assert not result.out
    assert "Traceback" not in result.err
