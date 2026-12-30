import json
from pathlib import Path

import pytest
from yangson.datamodel import DataModel
from yangson.exceptions import YangsonException

from opennv_rosetta.managed_cnim_snooping import CandidateError, parse, render_candidate, validate

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "fixtures/supplements/iosxe-sdwan-cnim-snooping.json"
YANG_DIR = ROOT / "opennv_rosetta/yang"
NATIVE = (
    "ip dhcp snooping\n"
    "ip dhcp snooping vlan 10\n"
    "interface GigabitEthernet0/1/2\n"
    " ip dhcp snooping trust\n"
    "interface GigabitEthernet0/1/3\n"
    " no ip dhcp snooping trust\n"
)


def _yang_model():
    library = {
        "ietf-yang-library:modules-state": {
            "module-set-id": "opennv-managed-cnim-snooping-test",
            "module": [
                {
                    "name": "opennv-managed-cnim-snooping",
                    "revision": "2026-12-29",
                    "namespace": "urn:opennv:managed-cnim-snooping",
                    "conformance-type": "implement",
                }
            ],
        }
    }
    return DataModel(json.dumps(library), [str(YANG_DIR)])


def test_documented_candidate_round_trip():
    model = parse(NATIVE)
    assert model["platform"] == "C8300"
    assert model["module"] == "C-NIM-8T"
    assert model["iosxe-minimum"] == "17.11.1a"
    assert model["manager-minimum"] == "20.11.1"
    assert model["template-status"] == "unqualified"
    assert render_candidate(model) == NATIVE
    _yang_model().from_raw({"opennv-managed-cnim-snooping:candidate": model}).validate()


def test_supplement_replays_documented_and_out_of_scope_cases():
    supplement = json.loads(FIXTURE.read_text())
    assert supplement["profile"] == "iosxe_sdwan"
    assert supplement["qualification_status"] == "unknown"
    assert supplement["version_context"]["pairing_claim"] is False
    assert len(supplement["cases"]) >= 8
    assert {row["expected"] for row in supplement["cases"]} == {"accept", "reject"}
    for row in supplement["cases"]:
        if row["expected"] == "accept":
            model = parse(row["native"])
            _yang_model().from_raw({"opennv-managed-cnim-snooping:candidate": model}).validate()
            assert render_candidate(model) == row["native"], row["id"]
            assert parse(render_candidate(model)) == model, row["id"]
        else:
            with pytest.raises(CandidateError):
                parse(row["native"])


@pytest.mark.parametrize(
    "native",
    [
        "",
        "ip dhcp snooping vlan 10\n",
        "ip dhcp snooping\ninterface GigabitEthernet0/1/2\n",
        "ip dhcp snooping\ninterface GigabitEthernet0/1/8\n ip dhcp snooping trust\n",
        "ip dhcp snooping\nip dhcp snooping vlan 0\n",
        "ip dhcp snooping\nip dhcp snooping vlan 4095\n",
        "ip dhcp snooping\nip dhcp snooping vlan 10\nip dhcp snooping vlan 10\n",
        "ip dhcp snooping\ninterface GigabitEthernet0/1/2\n ip dhcp snooping limit rate 100\n",
        "ip dhcp snooping\ninterface GigabitEthernet0/1/2\n ip dhcp snooping trust\n ip dhcp snooping trust\n",
        "ip dhcp snooping\nno ip dhcp snooping\n",
        "ip dhcp snooping\ninterface GigabitEthernet0/1/2\n ip dhcp snooping trust\n shutdown\n",
        "ip dhcp snooping\ninterface GigabitEthernet0/1/2\n\tip dhcp snooping trust\n",
    ],
)
def test_malformed_or_out_of_scope_cli_fails_closed(native):
    with pytest.raises(CandidateError):
        parse(native)


@pytest.mark.parametrize(
    "change",
    [
        {"platform": "C8200"},
        {"module": "C-NIM-4X"},
        {"iosxe-minimum": "17.11.1"},
        {"manager-minimum": "20.11"},
        {"template-status": "qualified"},
        {"enabled": False},
        {"ports": [{"port": "GigabitEthernet0/1/8", "trust": "trusted"}]},
        {"ports": [{"port": "GigabitEthernet0/1/2", "trust": "maybe"}]},
        {"unexpected": True},
    ],
)
def test_wrong_typed_metadata_is_rejected(change):
    model = parse(NATIVE)
    model.update(change)
    with pytest.raises(CandidateError):
        validate(model)


def test_yang_rejects_invalid_vlan_and_empty_scope():
    model = parse(NATIVE)
    bad_vlan = {**model, "vlans": ["4095"]}
    with pytest.raises(YangsonException):
        _yang_model().from_raw({"opennv-managed-cnim-snooping:candidate": bad_vlan}).validate()
    empty = {**model, "vlans": [], "ports": []}
    with pytest.raises(YangsonException):
        _yang_model().from_raw({"opennv-managed-cnim-snooping:candidate": empty}).validate()


def test_crlf_is_accepted_and_ambiguous_line_separators_are_rejected():
    assert render_candidate(parse(NATIVE.replace("\n", "\r\n"))) == NATIVE
    for separator in ("\r", "\v", "\f", "\x1c", "\x85", "\u2028", "\u2029"):
        with pytest.raises(CandidateError):
            parse(NATIVE.replace("\n", separator, 1))
