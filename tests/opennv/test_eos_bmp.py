"""Adversarial and round-trip coverage for EOS BMP monitoring stations."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate, validate

ROOT = Path(__file__).resolve().parents[2]
CASES = [
    row
    for row in json.loads((ROOT / "fixtures/research/eos.json").read_text())
    if row["feature"].startswith("bmp-")
    and row["id"].startswith("eos-bmp-")
    and row["id"] != "eos-bmp-enable-no-station"
]
SOURCE = "https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp"


def routing(model):
    return model["opennv-rosetta:device"]["routing"]


def test_documented_eos_bmp_research_cases_round_trip():
    cases = CASES
    assert len(cases) == 6
    assert all(case["source"] == SOURCE for case in cases)

    for case in cases:
        model = parse("eos", case["native"])
        rendered = translate("eos", model)
        assert parse("eos", rendered) == model, case["id"]


def test_eos_bmp_active_and_passive_station_semantics():
    active = parse("eos", next(c["native"] for c in CASES if c["id"] == "eos-bmp-active-vrf"))
    target = routing(active)["bmp"]["bmp-target"][0]
    assert target == {
        "name": "S1",
        "address": "192.0.2.10",
        "eos-vrf": "MGMT",
        "eos-mode": "active",
        "port": 5000,
    }

    passive = parse("eos", next(c["native"] for c in CASES if c["id"] == "eos-bmp-passive-address"))
    target = routing(passive)["bmp"]["bmp-target"][0]
    assert target["eos-mode"] == "passive"
    assert "port" not in target
    assert target["address"] == "2001:db8::10"


def test_eos_bmp_keepalive_and_exports_remain_distinct():
    cases = {case["id"]: case["native"] for case in CASES}
    keepalive = routing(parse("eos", cases["eos-bmp-station-keepalive"]))["bmp"]
    assert keepalive["bmp-target"][0]["eos-keepalive"] == {
        "idle": 600,
        "interval": 60,
        "probes": 8,
    }

    local_rib = routing(parse("eos", cases["eos-bmp-local-rib-and-addpath"]))["bmp"]
    assert local_rib["eos-export-bestpaths"] is True
    assert local_rib["bmp-target"][0]["eos-additional-paths"] is True
    station_override = routing(parse("eos", cases["eos-bmp-station-bestpath-override"]))["bmp"]
    assert station_override["bmp-target"][0]["eos-bestpaths"] is True
    assert station_override["eos-export-bestpaths"] is True


@pytest.mark.parametrize(
    "native",
    [
        "router bgp 64512\n   monitoring station BAD\n      connection address 0.0.0.0\n",
        "router bgp 64512\n   monitoring station BAD\n      connection address 224.0.0.1\n",
        "router bgp 64512\n   monitoring station BAD\n      connection mode active port 0\n      connection address 192.0.2.1\n",
        "router bgp 64512\n   monitoring station BAD\n      connection mode active port 65536\n      connection address 192.0.2.1\n",
        "router bgp 64512\n   monitoring station BAD\n      connection address 192.0.2.1 vrf bad/vrf\n",
        "router bgp 64512\n   connection mode active port 5000\n",
        "router bgp 64512\n   monitoring station BAD\n      export-policy received routes pre-policy\n",
    ],
)
def test_eos_bmp_rejects_invalid_or_mis_scoped_station_settings(native):
    with pytest.raises(ConfigError):
        parse("eos", native)


def test_eos_bmp_model_validation_rejects_mode_port_mismatch_and_unknown_fields():
    model = parse(
        "eos",
        "router bgp 64512\n   monitoring station S1\n      connection address 192.0.2.10\n",
    )
    bmp = routing(model)["bmp"]
    bmp["bmp-target"][0]["port"] = 5000
    with pytest.raises(ConfigError):
        validate(model)

    bmp["bmp-target"][0].pop("port")
    bmp["bmp-target"][0]["future-secret"] = "should-not-be-rendered"
    with pytest.raises(ConfigError) as exc:
        validate(model)
    assert "should-not-be-rendered" not in str(exc.value)
