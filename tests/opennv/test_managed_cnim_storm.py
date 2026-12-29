import json
from pathlib import Path

import pytest
from yangson.datamodel import DataModel
from yangson.exceptions import YangsonException

from opennv_rosetta.managed_cnim_storm import CandidateError, parse, render_candidate, validate

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "fixtures/supplements/iosxe-sdwan-cnim-storm.json"
YANG_DIR = ROOT / "opennv_rosetta/yang"
NATIVE = (
    "interface GigabitEthernet0/1/2\n"
    " storm-control broadcast level 70.00 50.00\n"
    " storm-control multicast level 70.00 50.00\n"
    " storm-control unicast level 70.00 50.00\n"
    " storm-control action trap\n"
)


def test_documented_candidate_round_trip():
    model = parse(NATIVE)
    assert model["platform"] == "C8300"
    assert model["module"] == "C-NIM-8T"
    assert model["iosxe-minimum"] == "17.11.1"
    assert model["manager-minimum"] == "20.11"
    assert model["template-status"] == "unqualified"
    assert render_candidate(model) == NATIVE


def _yang_model():
    library = {
        "ietf-yang-library:modules-state": {
            "module-set-id": "opennv-managed-cnim-storm-test",
            "module": [
                {
                    "name": "opennv-managed-cnim-storm",
                    "revision": "2026-12-29",
                    "namespace": "urn:opennv:managed-cnim-storm",
                    "conformance-type": "implement",
                }
            ],
        }
    }
    return DataModel(json.dumps(library), [str(YANG_DIR)])


def test_standalone_yang_accepts_the_python_model_and_rejects_bad_bounds():
    data = parse(NATIVE)
    instance = _yang_model().from_raw({"opennv-managed-cnim-storm:candidate": data})
    instance.validate()
    bad = {**data, "threshold": [{"kind": "broadcast", "high": "40.00", "low": "50.00"}]}
    with pytest.raises(YangsonException):
        _yang_model().from_raw({"opennv-managed-cnim-storm:candidate": bad}).validate()
    bad = {**data, "threshold": [{"kind": "broadcast", "high": "100.01", "low": "99.99"}]}
    with pytest.raises(YangsonException):
        _yang_model().from_raw({"opennv-managed-cnim-storm:candidate": bad}).validate()


def test_supplement_replays_documented_and_intentionally_out_of_scope_cases():
    supplement = json.loads(FIXTURE.read_text())
    assert supplement["profile"] == "iosxe_sdwan"
    assert supplement["qualification_status"] == "unknown"
    assert supplement["version_context"]["pairing_claim"] is False
    assert len(supplement["cases"]) >= 8
    assert {row["expected"] for row in supplement["cases"]} == {"accept", "reject"}
    assert all(row["id"] and row["reason"] and row["native"] for row in supplement["cases"])
    for row in supplement["cases"]:
        if row["expected"] == "accept":
            model = parse(row["native"])
            yang_model = _yang_model().from_raw({"opennv-managed-cnim-storm:candidate": model})
            yang_model.validate()
            assert render_candidate(model) == row["native"], row["id"]
            assert parse(render_candidate(model)) == model, row["id"]
        else:
            with pytest.raises(CandidateError, match="candidate"):
                parse(row["native"])


@pytest.mark.parametrize(
    "bad",
    [
        NATIVE.replace("GigabitEthernet0/1/2", "GigabitEthernet0/0/2"),
        NATIVE.replace("level 70.00 50.00", "level 101.00 50.00", 1),
        NATIVE.replace("level 70.00 50.00", "level 40.00 50.00", 1),
        NATIVE.replace("storm-control action trap\n", "storm-control action shutdown\n" * 2),
        "interface GigabitEthernet0/1/2\n storm-control action trap\n",
        NATIVE + " shutdown\n",
        "interface GigabitEthernet0/1/8\n storm-control broadcast level 70.00 50.00\n",
    ],
)
def test_malformed_or_out_of_scope_cli_fails_closed(bad):
    with pytest.raises(CandidateError):
        parse(bad)


@pytest.mark.parametrize(
    "change",
    [
        {"platform": "C8200"},
        {"module": "C-NIM-4X"},
        {"iosxe-minimum": "17.10.1"},
        {"manager-minimum": "20.10"},
        {"template-status": "qualified"},
        {"port": "GigabitEthernet0/1/8"},
        {"action": "shutdown now"},
        {"action": None},
        {"action": []},
        {"unexpected": True},
    ],
)
def test_wrong_typed_metadata_is_rejected(change):
    model = parse(NATIVE)
    model.update(change)
    with pytest.raises(CandidateError):
        validate(model)


def test_unhashable_traffic_kind_is_rejected_as_candidate_error():
    model = parse(NATIVE)
    model["threshold"][0]["kind"] = ["broadcast"]
    with pytest.raises(CandidateError):
        validate(model)


@pytest.mark.parametrize(
    "high,low",
    [
        ("100.01", "99.99"),
        ("100.99", "99.99"),
        ("101", "50"),
        ("100.00", "100.01"),
    ],
)
def test_percentage_ceiling_matches_yang_and_rejects_over_100(high, low):
    native = f"interface GigabitEthernet0/1/0\n storm-control broadcast level {high} {low}\n"
    with pytest.raises(CandidateError):
        parse(native)


def test_zero_and_seven_are_valid_port_offsets_and_eight_is_out_of_range():
    for offset in (0, 7):
        native = (
            f"interface GigabitEthernet0/1/{offset}\n storm-control broadcast level 100.00 0.00\n"
        )
        model = parse(native)
        assert model["port"] == f"GigabitEthernet0/1/{offset}"
        _yang_model().from_raw({"opennv-managed-cnim-storm:candidate": model}).validate()
    with pytest.raises(CandidateError):
        parse("interface GigabitEthernet0/1/8\n storm-control broadcast level 70 50\n")


def test_optional_action_is_omitted_from_model_and_yang_payload():
    native = "interface GigabitEthernet0/1/7\n storm-control unicast level 70.00 50.00\n"
    model = parse(native)
    assert "action" not in model
    yang_model = _yang_model().from_raw({"opennv-managed-cnim-storm:candidate": model})
    yang_model.validate()
    assert render_candidate(model) == native


def test_crlf_is_accepted_but_ambiguous_line_separators_are_rejected():
    native = "interface GigabitEthernet0/1/0\n storm-control broadcast level 70.00 50.00\n"
    assert render_candidate(parse(native.replace("\n", "\r\n"))) == native
    for separator in ("\r", "\v", "\f", "\x1c", "\x85", "\u2028", "\u2029"):
        with pytest.raises(CandidateError):
            parse(native.replace("\n", separator, 1))


@pytest.mark.parametrize(
    "candidate",
    [
        None,
        [],
        {"platform": [], "module": "C-NIM-8T"},
        {
            "platform": "C8300",
            "module": "C-NIM-8T",
            "iosxe-minimum": "17.11.1",
            "manager-minimum": "20.11",
            "template-status": "unqualified",
            "port": [],
            "threshold": [],
        },
        {
            "platform": "C8300",
            "module": "C-NIM-8T",
            "iosxe-minimum": "17.11.1",
            "manager-minimum": "20.11",
            "template-status": "unqualified",
            "port": "GigabitEthernet0/1/0",
            "threshold": [{"kind": "broadcast", "high": [70], "low": "50"}],
        },
    ],
)
def test_malformed_public_values_raise_candidate_error(candidate):
    with pytest.raises(CandidateError):
        validate(candidate)
