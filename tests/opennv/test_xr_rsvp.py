import json
from pathlib import Path

import pytest
from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.native import Statement, inspect
from opennv_rosetta.xr_rsvp import Projection, render, validate


def project(native):
    projection = Projection("iosxr")
    statements = inspect("iosxr", native).statements
    projection.prepare(statements)
    for statement in statements:
        projection.consume(statement)
    return projection.data()


@pytest.mark.parametrize(
    ("native", "expected"),
    [
        (
            "rsvp\n interface TenGigE0/0/0/1\n  bandwidth 100\n",
            {
                "profile": "iosxr",
                "rsvp-interface": [
                    {"interface": "TenGigE0/0/0/1", "mode": "total", "total-kbps": 100}
                ],
            },
        ),
        (
            "rsvp\n interface TenGigE0/0/0/2\n  bandwidth 1000 100 sub-pool 150\n",
            {
                "profile": "iosxr",
                "rsvp-interface": [
                    {
                        "interface": "TenGigE0/0/0/2",
                        "mode": "prestandard",
                        "total-kbps": 1000,
                        "max-flow-kbps": 100,
                        "sub-pool-kbps": 150,
                    }
                ],
            },
        ),
        (
            "rsvp\n interface TenGigE0/0/0/3\n  bandwidth rdm 7500 1000\n",
            {
                "profile": "iosxr",
                "rsvp-interface": [
                    {
                        "interface": "TenGigE0/0/0/3",
                        "mode": "rdm",
                        "total-kbps": 7500,
                        "max-flow-kbps": 1000,
                    }
                ],
            },
        ),
        (
            "rsvp\n interface TenGigE0/0/0/4\n  bandwidth rdm 7500 1000 bc1 500\n",
            {
                "profile": "iosxr",
                "rsvp-interface": [
                    {
                        "interface": "TenGigE0/0/0/4",
                        "mode": "rdm",
                        "total-kbps": 7500,
                        "max-flow-kbps": 1000,
                        "bc1-kbps": 500,
                    }
                ],
            },
        ),
        (
            "rsvp\n interface TenGigE0/0/0/5\n  bandwidth mam 7500 1000\n",
            {
                "profile": "iosxr",
                "rsvp-interface": [
                    {
                        "interface": "TenGigE0/0/0/5",
                        "mode": "mam",
                        "total-kbps": 7500,
                        "max-flow-kbps": 1000,
                    }
                ],
            },
        ),
        (
            "rsvp\n interface TenGigE0/0/0/6\n  bandwidth mam max-reservable-bw 400 bc0 300 bc1 200\n",
            {
                "profile": "iosxr",
                "rsvp-interface": [
                    {
                        "interface": "TenGigE0/0/0/6",
                        "mode": "mam",
                        "max-reservable-kbps": 400,
                        "bc0-kbps": 300,
                        "bc1-kbps": 200,
                    }
                ],
            },
        ),
        (
            "rsvp\n interface TenGigE0/0/0/7\n  bandwidth mam 7500\n",
            {
                "profile": "iosxr",
                "rsvp-interface": [
                    {"interface": "TenGigE0/0/0/7", "mode": "mam", "total-kbps": 7500}
                ],
            },
        ),
    ],
)
def test_documented_asr9000_forms_round_trip(native, expected):
    data = project(native)
    assert data == expected
    assert project(render("iosxr", data)) == data


def test_existing_asr9000_research_fixtures_are_kbps_totals():
    path = Path(__file__).parents[2] / "fixtures/research/iosxr.json"
    fixtures = {row["id"]: row for row in json.loads(path.read_text(encoding="utf-8"))}
    for fixture_id, value in (
        ("iosxr-mpls-rsvp-interface-bandwidth", 100),
        ("iosxr-mpls-te-link-bandwidth", 1000),
    ):
        model = parse("iosxr", fixtures[fixture_id]["native"])
        row = model[ROOT]["xr-rsvp"]["rsvp-interface"][0]
        assert row["total-kbps"] == value
        assert row["mode"] == "total"


@pytest.mark.parametrize(
    "native",
    [
        "rsvp\n",
        "rsvp\n interface TenGigE0/0/0/1\n",
        "rsvp\n interface TenGigE0/0/0/1\n  bandwidth -1\n",
        "rsvp\n interface TenGigE0/0/0/1\n  bandwidth 4294967296\n",
        "rsvp\n interface TenGigE0/0/0/1\n  bandwidth 100 20\n",
        "rsvp\n interface TenGigE0/0/0/1\n  bandwidth 100 20 sub-pool 10 extra\n",
        "rsvp\n interface TenGigE0/0/0/1\n  bandwidth rdm 100\n",
        "rsvp\n interface TenGigE0/0/0/1\n  bandwidth mam max-reservable-bw 400 bc0 300\n",
        "rsvp\n interface TenGigE0/0/0/1\n  bandwidth 100\n  bandwidth 200\n",
        "rsvp\n interface TenGigE0/0/0/1\n  bandwidth 100\ninterface TenGigE0/0/0/2\n bandwidth 200\n",
    ],
)
def test_malformed_or_mis_scoped_forms_reject(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)


@pytest.mark.parametrize(
    "row",
    [
        {"interface": "TenGigE0/0/0/1", "mode": "total", "total-kbps": True},
        {"interface": ["TenGigE0/0/0/1"], "mode": "total", "total-kbps": 1},
        {"interface": "TenGigE0/0/0/1", "mode": "total", "total-kbps": 1, "extra": 1},
        {
            "interface": "TenGigE0/0/0/1",
            "mode": "prestandard",
            "total-kbps": 10,
            "max-flow-kbps": 4,
        },
    ],
)
def test_typed_model_is_closed_and_type_strict(row):
    with pytest.raises(ConfigError):
        validate({"profile": "iosxr", "rsvp-interface": [row]})


def test_tunnel_bandwidth_and_named_path_context_are_outside_this_projection():
    native = "interface tunnel-te 1\n bandwidth 100\n"
    projection = Projection("iosxr")
    for statement in inspect("iosxr", native).statements:
        assert not projection.consume(statement)
    assert projection.data() is None


def test_main_parser_renderer_and_device_gate_round_trip():
    native = "rsvp\n interface TenGigE0/0/0/2\n  bandwidth 1000 100 sub-pool 150\n !\n!\n"
    model = parse("iosxr", native)
    assert model[ROOT]["xr-rsvp"] == project(native)
    assert parse("iosxr", translate("iosxr", model)) == model
    checked = check_device("iosxr", native)
    assert "xr-rsvp-bandwidth-capacity-and-topology-review-required" in checked.candidate.issues
    assert not checked.passed_offline_checks


def test_new_rsvp_and_unrelated_xr_te_clauses_survive_one_round_trip():
    native = (
        "rsvp\n interface TenGigE0/0/0/2\n  bandwidth 100\n !\n!\n"
        "mpls traffic-eng\n interface HundredGigE0/0/0/0\n !\n!\n"
    )
    model = parse("iosxr", native)
    assert model[ROOT]["xr-rsvp"]["rsvp-interface"][0]["total-kbps"] == 100
    assert model[ROOT]["xr-te"]["te-interface"] == [{"interface": "HundredGigE0/0/0/0"}]
    assert parse("iosxr", translate("iosxr", model)) == model


@pytest.mark.parametrize(
    "native",
    [
        "rsvp\n interface TenGigE0/0/0/2\n  bandwidth 100\n!\nrsvp\n",
        "rsvp\n interface TenGigE0/0/0/2\n  bandwidth 100\n"
        " interface TenGigE0/0/0/3\n  bandwidth 100 mbps 20 mbps sub-pool 10 mbps\n",
        "rsvp\n interface TenGigE0/0/0/2\n  bandwidth 100\n"
        " interface TenGigE0/0/0/2\n  bandwidth 100 mbps 20 mbps sub-pool 10 mbps\n",
    ],
)
def test_duplicate_roots_and_mixed_cross_module_interfaces_reject(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)


def test_xr_rsvp_stays_separate_from_existing_xr_te_mbps_form():
    native = (
        "rsvp\n interface TenGigE0/0/0/2\n  bandwidth 100 mbps 20 mbps sub-pool 10 mbps\n !\n!\n"
    )
    model = parse("iosxr", native)
    assert "xr-rsvp" not in model[ROOT]
    assert model[ROOT]["xr-te"]["rsvp"][0]["total"] == 100
    assert parse("iosxr", translate("iosxr", model)) == model


def test_unrelated_bandwidth_context_is_not_claimed_after_rsvp_root():
    projection = Projection("iosxr")
    statements = (
        Statement(1, (), "rsvp"),
        Statement(2, ("rsvp",), "interface TenGigE0/0/0/2"),
        Statement(3, ("rsvp", "interface TenGigE0/0/0/2"), "bandwidth 100"),
        Statement(4, ("interface Bundle-Ether10",), "bandwidth 200"),
    )
    projection.prepare(statements)
    consumed = [projection.consume(statement) for statement in statements]
    assert consumed == [True, True, True, False]
    assert projection.data()["rsvp-interface"][0]["total-kbps"] == 100


@pytest.mark.parametrize(
    "interface", ["Bundle-Ether10", "GigabitEthernet0/0/0/1", "HundredGigE0/0/0/3.10"]
)
def test_only_evidenced_ethernet_and_bundle_families_are_accepted(interface):
    native = f"rsvp\n interface {interface}\n  bandwidth 100\n"
    assert project(native)["rsvp-interface"][0]["interface"] == interface


def test_serial_and_unknown_interface_families_reject():
    with pytest.raises(ConfigError):
        project("rsvp\n interface POS0/0/0/0\n  bandwidth 100\n")


def test_main_parser_rejects_cross_profile_configuration():
    with pytest.raises(ConfigError):
        parse("nxos", "rsvp\n interface TenGigE0/0/0/1\n  bandwidth 100\n")


def test_main_yang_accepts_typed_payload_and_rejects_other_interface_families(tmp_path):
    yang_dir = Path(__file__).parents[2] / "opennv_rosetta/yang"
    library = tmp_path / "yang-library.json"
    library.write_text(
        json.dumps(
            {
                "ietf-yang-library:modules-state": {
                    "module-set-id": "xr-rsvp-test",
                    "module": [
                        {
                            "name": "opennv-rosetta",
                            "revision": "2026-12-29",
                            "conformance-type": "implement",
                        }
                    ],
                }
            }
        ),
        encoding="utf-8",
    )
    yang = DataModel.from_file(str(library), [str(yang_dir)])
    native = "rsvp\n interface TenGigE0/0/0/2\n  bandwidth 1000 100 sub-pool 150\n"
    payload = parse("iosxr", native)
    yang.from_raw(payload).validate(ctype=ContentType.config)
    payload[ROOT]["xr-rsvp"]["rsvp-interface"][0]["interface"] = "POS0/0/0/0"
    with pytest.raises(YangsonException):
        yang.from_raw(payload).validate(ctype=ContentType.config)


def test_two_typed_rsvp_owners_cannot_emit_competing_roots():
    kbps = parse("iosxr", "rsvp\n interface TenGigE0/0/0/1\n  bandwidth 100\n")
    mbps = parse(
        "iosxr",
        "rsvp\n interface TenGigE0/0/0/7\n  bandwidth 10000 mbps 2000 mbps sub-pool 1000 mbps\n",
    )
    with pytest.raises(ConfigError):
        translate("iosxr", {ROOT: {**kbps[ROOT], **mbps[ROOT]}})
