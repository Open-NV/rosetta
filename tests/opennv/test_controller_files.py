"""Saved Controller documents must remain separate from local edge configuration."""

import csv
import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, validate
from opennv_rosetta import controller as central
from opennv_rosetta.cli import main

BASE = Path(__file__).parents[2]
EXAMPLES = BASE / "fixtures/controller"
RESULTS = {
    "aar": ("app-route-policy", 2, []),
    "omp": ("control-policy", 1, []),
    "sig": ("data-policy", 1, []),
    "regional-sig": ("data-policy", 1, []),
    "tags": ("data-policy", 1, ["external-tag-instance", "vpn-list"]),
}


@pytest.mark.parametrize("name", RESULTS)
def test_controller_audit_cli(name, monkeypatch, capsys):
    filename = EXAMPLES / f"{name}.cfg"
    native = filename.read_text()
    kind, count, unresolved = RESULTS[name]
    model = central.parse(native)
    assert model[central.ROOT]["policy"][0]["kind"] == kind
    assert central.parse(central.render(model)) == model
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native)
    with pytest.raises(ConfigError):
        validate(model)
    monkeypatch.setattr(sys, "argv", ["rosetta", "audit-controller", str(filename)])
    if unresolved:
        with pytest.raises(SystemExit) as stopped:
            main()
        assert stopped.value.code == 1
    else:
        main()
    out, err = capsys.readouterr()
    assert not err
    result = json.loads(out)
    assert result == central.audit(native)
    assert result["round_trip"] and result["policies"] == 1
    assert result["sequences"] == count
    assert result["attachments"] == int(not unresolved)
    assert result["unresolved"] == unresolved
    assert "controller-release-site-scope-and-activation" in result["reviews"]
    assert not any(
        token in out for token in ["BRANCH-A", "192.0.2.", "FINANCE", "PARTNER", "SELECT-PATH"]
    )


def test_invalid_controller_input_does_not_escape_into_cli_errors(monkeypatch, capsys, tmp_path):
    filename = tmp_path / "PRIVATE-PATH"
    filename.write_text("policy\n app-route-policy PRIVATE-VALUE\n  unsupported\n")
    monkeypatch.setattr(sys, "argv", ["rosetta", "audit-controller", str(filename)])
    with pytest.raises(SystemExit) as status:
        main()
    assert status.value.code == 2
    out, err = capsys.readouterr()
    assert not out and "PRIVATE" not in err


def test_aar_strict_and_omitted_intent_are_not_interchangeable():
    model = central.parse((EXAMPLES / "aar.cfg").read_text())
    seq = model[central.ROOT]["policy"][0]["sequence"]
    assert [row["id"] for row in seq] == [10, 20]
    assert seq[0]["action"] == {"sla-class": "VOICE", "strict": True}
    assert seq[1]["action"] == {"sla-class": "OTHER"}
    assert model[central.ROOT]["sla-class"][0] == {
        "name": "VOICE",
        "latency": 125,
        "jitter": 25,
        "loss": 1,
    }
    assert "jitter" not in model[central.ROOT]["sla-class"][1]
    corrupt = deepcopy(model)
    corrupt[central.ROOT]["policy"][0]["sequence"][0]["action"]["strict"] = False
    with pytest.raises(ConfigError):
        central.render(corrupt)


def test_every_controller_example_has_a_separate_qualification_link():
    rows = list(csv.DictReader((BASE / "inventory/gaps.csv").read_text().splitlines()))
    expected = {
        "Application-aware routing": [
            "aar",
            "applications",
            "aar-voice-data",
            "aar-path-preference",
            "aar-dns-direction",
            "aar-tags",
        ],
        "Central data policy": [
            "tags",
            "sig",
            "regional-sig",
            "services",
            "joint",
            "central-data-voice-sig",
            "central-sig-fallback",
            "central-nat-transport",
            "central-tags",
        ],
        "Central control policy": ["omp", "joint"],
        "Cloud and security integration": [
            "sig",
            "regional-sig",
            "central-data-voice-sig",
            "central-sig-fallback",
        ],
    }
    assert {p.stem for p in EXAMPLES.glob("*.cfg")} == set(RESULTS)
    assert {
        row["feature"]: [Path(name).stem for name in row["controller_files"].split()]
        for row in rows
        if row["controller_files"]
    } == expected
    indexed = {BASE / name for row in rows for name in row["controller_files"].split()}
    assert indexed == set(EXAMPLES.rglob("*.cfg"))
    for row in rows:
        if row["controller_files"]:
            assert row["platform"] == "iosxe_sdwan"
            for relative in row["controller_files"].split():
                path = (BASE / relative).resolve()
                assert path.is_relative_to(EXAMPLES) and path.is_file()


@pytest.mark.parametrize("direction", ["from-service", "all"])
def test_two_named_site_lists_cannot_double_apply_the_same_direction(direction):
    text = (EXAMPLES / "sig.cfg").read_text()
    text = text.replace(" lists\n", " lists\n  site-list ALIAS site-id 301\n")
    conflict = text.replace(
        "apply-policy\n",
        f"apply-policy\n site-list ALIAS data-policy INTERNET {direction}\n",
    )
    with pytest.raises(ConfigError):
        central.parse(conflict)
    distinct = conflict.replace("ALIAS site-id 301", "ALIAS site-id 302")
    assert central.audit(distinct)["attachments"] == 2
