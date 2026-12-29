"""Retain omitted direction and encapsulation for both autonomous SM-X profiles."""

from __future__ import annotations

import json
import sys
from itertools import product
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, cli, parse, translate
from opennv_rosetta.mirroring import Projection, render, validate
from opennv_rosetta.native import inspect

SOURCE = Path(__file__).parents[2] / "fixtures/supplements/iosxe-smx-span.json"
PLAN = json.loads(SOURCE.read_text(encoding="utf-8"))


def test_complete_local_source_and_encapsulation_matrix():
    assert PLAN["profile"] == "iosxe"
    assert PLAN["platforms"] == ["sm-x-16g4m2x", "sm-x-40g8m2x"]
    assert len({r["id"] for r in PLAN["cases"]}) == len(PLAN["cases"]) == 24
    actual = {(r["id"].split("-")[2], r["direction"], r["encapsulation"]) for r in PLAN["cases"]}
    assert actual == set(
        product(("interface", "vlan"), (None, "rx", "tx", "both"), (None, "replicate", "dot1q"))
    )


@pytest.mark.parametrize("platform", PLAN["platforms"])
@pytest.mark.parametrize("row", PLAN["cases"], ids=lambda r: r["id"])
def test_smx_span_fields(platform, row):
    projection = Projection("iosxe", platform=platform)
    for statement in inspect("iosxe", row["native"]).statements:
        assert projection.consume(statement)
    data = projection.data()
    source = (
        {"sequence": 1, "kind": "interface", "interface": "GigabitEthernet1/0/1"}
        if "-interface-" in row["id"]
        else {"sequence": 1, "kind": "vlan", "vlan": 214}
    )
    if row["direction"]:
        source["direction"] = row["direction"]
    destination = {"kind": "interface", "interface": "GigabitEthernet1/0/2"}
    if row["encapsulation"]:
        destination["encapsulation"] = row["encapsulation"]
    expected = {"id": 1, "kind": "local", "mirror-source": [source], "destination": destination}
    assert data == {"profile": "iosxe", "platform": platform, "mirror-session": [expected]}
    validate(data)
    assert render("iosxe", data).splitlines() == row["native"].splitlines()

    model = parse("iosxe", row["native"], mirror_platform=platform)
    assert model == {ROOT: {"mirroring": data}}
    assert translate("iosxe", model).splitlines() == row["native"].splitlines()
    report = check_device("iosxe", row["native"], readback=row["native"], mirror_platform=platform)
    assert report.comparison == "identical"
    assert "iosxe-smx-intra-module-and-tag-handling-review-required" in report.candidate.issues
    assert not report.passed_offline_checks
    if row["encapsulation"]:
        with pytest.raises(ConfigError):
            parse("iosxe", row["native"])
        assert not check_device("iosxe", row["native"]).candidate.round_trip
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", model)


@pytest.mark.parametrize("other", ["ios", "iosxe_sdwan", "eos", "nxos", "iosxr", "vyos", "sonic"])
def test_cross_profile_module_hint_is_rejected(other):
    with pytest.raises(ConfigError):
        parse(other, "{}" if other == "sonic" else "", mirror_platform="sm-x-16g4m2x")


def test_empty_mirror_section_does_not_create_a_session():
    text = "hostname LAB-EDGE\n"
    assert parse("iosxe", text, mirror_platform="sm-x-16g4m2x") == parse("iosxe", text)


def test_mirror_cli_scope_round_trip_and_readback_diff(tmp_path, monkeypatch, capsys):
    text = "hostname LAB-EDGE\n" + PLAN["cases"][1]["native"]
    file = tmp_path / "span.cfg"
    observed = tmp_path / "observed.cfg"
    file.write_text(text)
    observed.write_text(text.replace("encapsulation replicate", "encapsulation dot1q"))
    scope = ["--mirror-platform", "sm-x-40g8m2x"]
    monkeypatch.setattr(sys, "argv", ["rosetta", "parse", "iosxe", str(file), *scope])
    cli.main()
    model = json.loads(capsys.readouterr().out)
    assert model[ROOT]["mirroring"]["platform"] == scope[1]
    assert parse("iosxe", translate("iosxe", model), mirror_platform=scope[1]) == model
    monkeypatch.setattr(
        sys,
        "argv",
        ["rosetta", "check-device", "iosxe", str(file), "--readback", str(observed), *scope],
    )
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 1
    result = json.loads(capsys.readouterr().out)
    assert result["comparison"] == "different"
    assert result["candidate"]["round_trip"] and result["readback"]["round_trip"]
