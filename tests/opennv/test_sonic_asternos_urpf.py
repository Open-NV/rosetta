"""Keep AsterNOS distribution uRPF examples isolated and fail closed."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest
from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from opennv_rosetta import ConfigError, cli
from opennv_rosetta import parse as parse_device
from opennv_rosetta import sonic_asternos_urpf as urpf

SOURCE = Path(__file__).parents[2] / "fixtures/distribution/sonic-asternos.json"
CASES = json.loads(SOURCE.read_text(encoding="utf-8"))
YANG = Path(__file__).parents[2] / "opennv_rosetta/yang/opennv-sonic-asternos-urpf.yang"


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_vendor_cases_round_trip_only_in_explicit_asternos_profile(
    case, tmp_path, monkeypatch, capsys
):
    assert case["feature"] == "Reverse path validation"
    assert case["source"].startswith("https://docs.asternos.com/enterprise/v")
    assert case["scope"] and case["release_context"] and case["assumption"] and case["verification"]
    parsed = urpf.parse(case["native"], case["profile"])
    assert parsed == case["expected"]
    assert urpf.render(parsed) == case["native"] + "\n"
    assert urpf.parse(urpf.render(parsed), case["profile"]) == parsed
    with pytest.raises(ConfigError):
        parse_device("sonic", case["native"])

    input_path = tmp_path / "input.txt"

    def invoke(action, body):
        input_path.write_text(body, encoding="ascii")
        monkeypatch.setattr(
            sys,
            "argv",
            ["rosetta", action, str(input_path), case["profile"]],
        )
        cli.main()
        output = capsys.readouterr()
        assert not output.err
        return output.out

    parsed_cli = invoke("parse-asternos-urpf", case["native"])
    assert json.loads(parsed_cli) == case["expected"]
    assert invoke("translate-asternos-urpf", parsed_cli) == case["native"] + "\n"


def test_v6_strict_and_loose_modes_are_documented_and_distinct():
    strict, loose = CASES[:2]
    assert strict["profile"] == loose["profile"] == urpf.V6
    assert urpf.parse(strict["native"], urpf.V6)[urpf.ROOT]["interface"][0]["mode"] == "strict"
    assert urpf.parse(loose["native"], urpf.V6)[urpf.ROOT]["interface"][0]["mode"] == "loose"


def test_v5_removal_form_does_not_leak_into_v6():
    native = CASES[2]["native"]
    assert urpf.parse(native, urpf.V5)[urpf.ROOT]["interface"][0]["mode"] == "disabled"
    with pytest.raises(ConfigError):
        urpf.parse(native, urpf.V6)


def test_multiple_documented_ethernet_contexts_round_trip_without_scope_leakage():
    native = "interface ethernet 1\n ip urpf strict\ninterface ethernet 2\n ip urpf loose\n"
    model = urpf.parse(native, urpf.V6)
    assert [row["mode"] for row in model[urpf.ROOT]["interface"]] == ["strict", "loose"]
    assert urpf.render(model) == native


@pytest.mark.parametrize(
    "native",
    [
        "",
        "interface ethernet 0\n ip urpf strict",
        "interface Ethernet 1\n ip urpf strict",
        "interface ethernet 1\n ip urpf strict extra",
        "interface ethernet 1\n ip urpf disable",
        "interface ethernet 1\n no ip urpf",
        "interface ethernet 1\n show interface urpf",
        "show interface urpf",
        "interface ethernet 1\n ip urpf strict\n exit",
        "interface ethernet 1\n ip urpf strict\ninterface ethernet 1\n ip urpf loose",
        "interface ethernet 1\n ip urpf strict\nprivate-token",
    ],
)
def test_native_parser_rejects_unsupported_or_malformed_forms(native):
    with pytest.raises(ConfigError):
        urpf.parse(native, urpf.V6)


@pytest.mark.parametrize("profile", ["sonic", "asternos-enterprise-v7", None, True])
def test_parser_rejects_unknown_or_untyped_profiles(profile):
    with pytest.raises(ConfigError):
        urpf.parse("interface ethernet 1\n ip urpf strict", profile)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda model: model.update(extra="token"),
        lambda model: model[urpf.ROOT].update(extra="token"),
        lambda model: model[urpf.ROOT].update(profile="sonic"),
        lambda model: model[urpf.ROOT]["interface"].append({"name": "Ethernet1", "mode": "loose"}),
        lambda model: model[urpf.ROOT]["interface"][0].update(extra="value"),
        lambda model: model[urpf.ROOT]["interface"][0].update(name="Ethernet0"),
        lambda model: model[urpf.ROOT]["interface"][0].update(mode="disabled"),
        lambda model: model[urpf.ROOT]["interface"][0].update(mode=True),
        lambda model: model[urpf.ROOT]["interface"].clear(),
    ],
)
def test_render_rejects_mutated_or_unrepresentable_model(mutate):
    model = deepcopy(CASES[0]["expected"])
    mutate(model)
    with pytest.raises(ConfigError):
        urpf.render(model)


@pytest.mark.parametrize(
    ("action", "profile", "body"),
    [
        (
            "parse-asternos-urpf",
            urpf.V6,
            "interface ethernet 1\n ip urpf strict private-secret-token",
        ),
        (
            "parse-asternos-urpf",
            urpf.V6,
            "interface ethernet 1\n no ip urpf",
        ),
        (
            "translate-asternos-urpf",
            urpf.V6,
            '{"opennv-sonic-asternos-urpf:urpf":{"profile":"asternos-enterprise-v6",'
            '"interface":[{"name":"Ethernet1","mode":true}]}}',
        ),
        (
            "translate-asternos-urpf",
            urpf.V6,
            '{"opennv-sonic-asternos-urpf:urpf":{"profile":"asternos-enterprise-v6",'
            '"profile":"asternos-enterprise-v6","interface":[]}}',
        ),
        (
            "translate-asternos-urpf",
            urpf.V6,
            '{"opennv-sonic-asternos-urpf:urpf":{"profile":"asternos-enterprise-v5",'
            '"interface":[{"name":"Ethernet1","mode":"disabled"}]}}',
        ),
        ("translate-asternos-urpf", urpf.V6, "not-json private-secret-token"),
    ],
)
def test_cli_rejects_bad_native_and_encoded_models_without_echoing_input(
    action, profile, body, tmp_path, monkeypatch, capsys
):
    path = tmp_path / "input.txt"
    path.write_text(body, encoding="ascii")
    monkeypatch.setattr(sys, "argv", ["rosetta", action, str(path), profile])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2
    captured = capsys.readouterr()
    assert not captured.out
    assert "private-secret-token" not in captured.err
    assert "Cannot read or validate an AsterNOS uRPF input" in captured.err


def test_native_sonic_cli_does_not_accept_asternos_interface_commands(
    tmp_path, monkeypatch, capsys
):
    path = tmp_path / "input.txt"
    path.write_text("interface ethernet 1\n ip urpf strict", encoding="ascii")
    monkeypatch.setattr(sys, "argv", ["rosetta", "parse", "sonic", str(path)])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2
    captured = capsys.readouterr()
    assert not captured.out
    assert "AsterNOS" not in captured.err


def _yang_datamodel(tmp_path):
    library = tmp_path / "asternos-yang-library.json"
    library.write_text(
        json.dumps(
            {
                "ietf-yang-library:modules-state": {
                    "module-set-id": "opennv-asternos-urpf-test",
                    "module": [
                        {
                            "name": "opennv-sonic-asternos-urpf",
                            "revision": "2026-12-29",
                            "conformance-type": "implement",
                        }
                    ],
                }
            }
        ),
        encoding="utf-8",
    )
    return DataModel.from_file(str(library), [str(YANG.parent)])


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_distribution_yang_accepts_fixture_instances(tmp_path, case):
    model = _yang_datamodel(tmp_path)
    model.from_raw(case["expected"]).validate(ctype=ContentType.config)


def test_distribution_yang_restricts_v5_removal_to_v5_profile(tmp_path):
    model = _yang_datamodel(tmp_path)
    disabled = {
        urpf.ROOT: {
            "profile": urpf.V6,
            "interface": [{"name": "Ethernet1", "mode": "disabled"}],
        }
    }
    with pytest.raises(YangsonException):
        model.from_raw(disabled).validate(ctype=ContentType.config)
    disabled[urpf.ROOT]["profile"] = urpf.V5
    model.from_raw(disabled).validate(ctype=ContentType.config)


def test_dedicated_yang_module_passes_pyang():
    pyang = shutil.which("pyang")
    if pyang is None:
        candidate = Path(sys.executable).with_name("pyang")
        if candidate.is_file():
            pyang = str(candidate)
    if pyang is None:
        pytest.skip("pyang is not installed")
    result = subprocess.run(
        [pyang, "-p", str(YANG.parent), str(YANG)],
        capture_output=True,
        check=False,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert not result.stdout
