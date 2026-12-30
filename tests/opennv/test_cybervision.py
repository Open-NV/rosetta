"""Offline Manager feature profile coverage for Ethernet sources."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta.cli import main
from opennv_rosetta.cybervision import EXAMPLE, SCHEMA, SOURCE, check_cybervision, parse_cybervision
from opennv_rosetta.model import ConfigError

ROOT = Path(__file__).parents[2] / "fixtures/manager-cybervision"


def read(name):
    return (ROOT / f"{name}.json").read_text()


@pytest.mark.parametrize("name", ["vlan", "routed", "example-shape"])
def test_documented_structure_kept_in_roundtrip(name):
    text = read(name)
    model = parse_cybervision(text)
    assert model.payload() == json.loads(text)
    assert parse_cybervision(json.dumps(model.payload())) == model
    result = check_cybervision(text, read("routed-bindings") if name == "routed" else None)
    assert result["schema-form"] == (name != "example-shape")
    assert result["source-count"] == (2 if name == "example-shape" else 1)
    assert result["controller-verified"] is False


@pytest.mark.parametrize(
    "value",
    [
        "Vlan0",
        "Vlan4095",
        "Vlan0001",
        "GigabitEthernet00/0",
        "Loopback0",
        "GigabitEthernet1/0\nno shutdown",
        "GigabitEthernet 0/1",
        "",
        "Tunnel10",
        "uplink",
        None,
        1,
        [],
    ],
)
def test_resolved_interface_is_ethernet_only(value):
    bindings = json.loads(read("routed-bindings"))
    bindings["uplink"] = value
    with pytest.raises(ConfigError):
        check_cybervision(read("routed"), json.dumps(bindings))


@pytest.mark.parametrize(
    "key,value",
    [
        ("sensor_ip", "192.0.2.1"),
        ("vpg5", "192.0.3.1"),
        ("sensor_ip", "192.0.2.0"),
        ("vpg5", "192.0.2.255"),
        ("sensor_ip", "127.0.0.1"),
        ("sensor_ip", "::1"),
        ("sensor_ip", "224.0.0.1"),
        ("sensor_mask", "255.0.255.0"),
        ("sensor_mask", "24"),
        ("sensor_mask", "0.0.0.255"),
        ("sensor_mask", "255.255.255.255"),
        ("sensor_ip", False),
        ("vpg5", "{{unresolved}}"),
        ("unreferenced", "192.0.2.11"),
    ],
)
def test_invalid_or_unused_values(key, value):
    bindings = json.loads(read("routed-bindings"))
    bindings[key] = value
    with pytest.raises(ConfigError):
        check_cybervision(read("routed"), json.dumps(bindings))


@pytest.mark.parametrize(
    "key,value",
    [
        ("captureInterfaceIP", {"optionType": "default"}),
        ("virtualPortGroup6Ip", {"optionType": "global", "value": "192.0.2.4"}),
        ("cvcId", {"optionType": "global", "value": "private"}),
        ("cvcId", {"optionType": "variable", "value": "bad"}),
        ("captureInterfaceSubnetMask", {"optionType": "variable", "value": "{{mask}}"}),
        ("captureInterfaceIP", {"optionType": "global", "value": "203.0.113.31"}),
        (
            "virtualPortGroup5Ip",
            {"optionType": "global", "value": "198.51.100.1", "extra": "discard me"},
        ),
        ("cvcId", {"optionType": "global"}),
        ("cvcId", {"optionType": []}),
        ("token", "PRIVATE-CANARY"),
        (EXAMPLE, []),
        (SCHEMA, []),
        (SCHEMA, [{}]),
        (SCHEMA, [{"optionType": "global", "value": "Vlan217"}]),
    ],
)
def test_fail_closed_on_mixed_keys_and_invalid_options(key, value):
    obj = json.loads(read("vlan"))
    obj["data"]["virtualApplication"][key] = value
    with pytest.raises(ConfigError):
        parse_cybervision(json.dumps(obj))


def test_all_fields_required_and_sources_unique_after_expansion():
    obj = json.loads(read("routed"))
    app = obj["data"]["virtualApplication"]
    for key in list(app):
        value = app.pop(key)
        with pytest.raises(ConfigError):
            parse_cybervision(json.dumps(obj))
        app[key] = value
    app[SCHEMA].append({SOURCE: {"optionType": "global", "value": "GigabitEthernet0/0/1"}})
    with pytest.raises(ConfigError):
        check_cybervision(json.dumps(obj), read("routed-bindings"))
    with pytest.raises(ConfigError):
        check_cybervision(read("routed"))
    with pytest.raises(ConfigError):
        check_cybervision(read("routed"), '{"uplink":"Vlan1","uplink":"Vlan2"}')


@pytest.mark.parametrize("name,code", [("vlan", 0), ("example-shape", 1), ("routed", 2)])
def test_cli_distinguishes_schema_example_and_unresolved(monkeypatch, capsys, name, code):
    monkeypatch.setattr(sys, "argv", ["rosetta", "check-cybervision", str(ROOT / f"{name}.json")])
    if code:
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == code
    else:
        main()
    stdout, stderr = capsys.readouterr()
    for token in ["192.0.2.", "10000000-1111", "EXTRANET", "Vlan217", "GigabitEthernet"]:
        assert token not in stdout + stderr
    if code != 2:
        assert json.loads(stdout)["schema-form"] == (code == 0)


def test_private_inputs_not_echoed_by_cli(tmp_path, monkeypatch, capsys):
    obj = json.loads(read("vlan"))
    obj["data"]["virtualApplication"]["cvcId"]["value"] = "PRIVATE-CANARY"
    path = tmp_path / "x.json"
    path.write_text(json.dumps(obj))
    monkeypatch.setattr(sys, "argv", ["rosetta", "check-cybervision", str(path)])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    stdout, stderr = capsys.readouterr()
    assert "PRIVATE-CANARY" not in stdout + stderr


@pytest.mark.parametrize("bad", ["0" * 4500, "1" * 4600, "[]" * 30, "[[[[[[", "NaN"])
def test_malformed_inputs_fail_without_diagnostics(bad):
    with pytest.raises(ConfigError):
        parse_cybervision(bad)
    with pytest.raises(ConfigError):
        check_cybervision(read("vlan"), bad)


def test_invalid_global_address_even_before_other_bindings_are_resolved():
    obj = json.loads(read("vlan"))
    app = obj["data"]["virtualApplication"]
    app["virtualPortGroup5Ip"] = {"optionType": "variable", "value": "{{vpg5}}"}
    app["collectionInterfaceIP"]["value"] = "198.51.100.3"
    with pytest.raises(ConfigError):
        parse_cybervision(json.dumps(obj))


@pytest.mark.parametrize(
    ("profile", "bindings", "context", "code"),
    [
        ("routed", "routed-bindings", "context-ir1101", 0),
        ("dual-source", None, "context-ir8340", 0),
        ("example-shape", None, "context-ir8340", 1),
        ("dual-source", None, "context-ir1835", 2),
        ("routed", "routed-bindings", "context-ir8340", 2),
    ],
)
def test_context_gate_keeps_schema_uncertainty_and_rejects_conflicts(
    profile, bindings, context, code, monkeypatch, capsys
):
    args = [
        "rosetta",
        "check-cybervision",
        str(ROOT / f"{profile}.json"),
        "--context",
        str(ROOT / f"{context}.json"),
    ]
    if bindings:
        args.extend(["--bindings", str(ROOT / f"{bindings}.json")])
    monkeypatch.setattr(sys, "argv", args)
    if code:
        with pytest.raises(SystemExit) as err:
            main()
        assert err.value.code == code
    else:
        main()
    out, err = capsys.readouterr()
    if code == 2:
        assert not out
    else:
        result = json.loads(out)
        assert result["platform-check"]["prerequisites-only"] is True
        assert result["platform-check"]["controller-ready"] is False
        assert result["controller-verified"] is False
        assert result["schema-form"] is (code == 0)
    assert all(
        secret not in out + err for secret in ("192.0.2.", "EXTRANET", "GigabitEthernet", "Vlan217")
    )


@pytest.mark.parametrize(
    "malformed",
    [
        b'{"model":"IR1101","model":"IR8340"}',
        b"\xff",
        b" " * 2049,
        b'""',
        b'{"note":"PRIVATE-CANARY"}',
    ],
)
def test_bad_context_is_rejected_without_echo(malformed, tmp_path, monkeypatch, capsys):
    source = tmp_path / "context"
    source.write_bytes(malformed)
    monkeypatch.setattr(
        sys,
        "argv",
        ["rosetta", "check-cybervision", str(ROOT / "dual-source.json"), "--context", str(source)],
    )
    with pytest.raises(SystemExit) as err:
        main()
    assert err.value.code == 2
    out, error = capsys.readouterr()
    assert not out and "PRIVATE-CANARY" not in error
