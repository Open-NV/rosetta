"""Recheck cEOS application priorities and actual LLDP advertisements."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.eos.campaign import run as campaign
from lab.eos.campaign.validate_report import validate_report
from lab.eos.dcbx import frames, review, run
from opennv_rosetta import parse, translate
from opennv_rosetta.device_check import check_device

BASE = Path(__file__).resolve().parents[2] / "fixtures/captures/eos/dcbx"
DOT1 = bytes.fromhex("0080c2")


def test_final_readback_distinguishes_changes_to_the_same_traffic_class_and_port():
    path = BASE / "campaign.json"
    assert (
        hashlib.sha256(path.read_bytes()).hexdigest()
        == "e1a69d612bab131177c8720bbba59877480c77254dbaf6d4c0babd37a378bf33"
    )
    cases = validate_report(path)
    assert len(cases) == 10
    assert all(n == "roundtrip" and not unrun for _, _, _, unrun, n in cases)
    assert {name: status for name, status, *_ in cases if status != "passed"} == {
        "application-iscsi": "readback_mismatch",
        "ethernet1-dcbx-mode-ieee": "readback_mismatch",
    }
    _, plans, markers = campaign.get_case_set("eos-dcbx-v1")
    assert len(plans) == len(markers) == 10
    for plan in plans:
        assert plan["source"] == "https://www.arista.com/en/um-eos/eos-dcbx-and-flow-control"


def tlv(kind, data):
    return ((kind << 9) | len(data)).to_bytes(2, "big") + data


def packet(*optional):
    return (
        frames.LLDP_DEST
        + bytes.fromhex("020000000011")
        + frames.LLDP_TYPE
        + tlv(1, b"\x04" + bytes.fromhex("020000000011"))
        + tlv(2, b"\x05Ethernet1")
        + tlv(3, b"\x00\x25")
        + b"".join(optional)
        + b"\x00\x00"
    )


def test_peer_observer_distinguishes_ordinary_lldp_ieee_and_cee():
    plain = {"ttl": 37, "apps": [], "pfc": None, "cee": False}
    assert frames.decode(packet()) == plain
    assert frames.decode(packet(tlv(127, bytes.fromhex("001b2102")))) == dict(plain, cee=True)
    pfc = tlv(127, DOT1 + b"\x0b\x08\x08")
    app = tlv(127, DOT1 + bytes.fromhex("0c00 a20cbc a2035c 618906"))
    assert frames.decode(packet(app, pfc)) == dict(
        plain, apps=[[1, 35078, 3], [2, 860, 5], [2, 3260, 5]], pfc=8
    )


@pytest.mark.parametrize(
    "bad",
    [
        b"",
        packet()[:-1],
        packet()[1:],
        packet(tlv(3, b"\x00\x25")),
        packet(tlv(127, DOT1 + b"\x0c\x00\x61")),
        packet(tlv(127, DOT1 + b"\x0b\x08")),
        packet(tlv(127, DOT1 + b"\x0b\x08\x01") * 2),
    ],
)
def test_truncated_or_duplicate_status_cannot_pass_as_a_control(bad):
    assert frames.decode(bad) is None


def test_projection_excludes_other_interfaces_and_unknown_output():
    text = (
        "dcbx application iscsi priority 5\ninterface Ethernet2\n dcbx mode ieee\n"
        "interface Ethernet1\n dcbx mode cee\n dcbx unmapped example\n description private\n"
    )
    assert run.selected(text) == (
        "dcbx application iscsi priority 5\ninterface Ethernet1\n dcbx mode cee\n!\n",
        1,
    )


def actual():
    data = (BASE / "observations.json").read_bytes()
    assert (
        hashlib.sha256(data).hexdigest()
        == "3dfbafb251e0448ff95ec80015845b94e52d57b719e3d091697b54a9aad557c7"
    )
    return json.loads(data)


def test_receiving_port_observed_both_iscsi_priorities_but_no_pfc_bit():
    report = actual()
    assert review.issues(report) == [
        "pfc/pfc-readback",
        "pfc/advertised-pfc",
        "cee/pfc-readback",
        "disabled/pfc-readback",
        "cleared/pfc-readback",
        "cleared/advertised-pfc",
    ]
    stages = report["phases"]
    assert sum(len(stage["frames"]) for stage in stages.values()) == 16
    assert all(not stage["rejections"] and not stage["unrecognized"] for stage in stages.values())
    for frame in stages["iscsi"]["frames"]:
        assert frame["apps"] == [[2, 860, 5], [2, 3260, 5]]
    for name in ("split", "pfc"):
        for frame in stages[name]["frames"]:
            assert frame["apps"] == [
                [1, 35078, 3],
                [1, 35092, 3],
                [2, 860, 3],
                [2, 3260, 4],
                [3, 4791, 3],
                [4, 443, 6],
            ]
            assert frame["pfc"] == 0
    assert all(f["cee"] for f in stages["cee"]["frames"])
    assert all(not f["apps"] for f in stages["cleared"]["frames"])


def test_lost_application_and_lost_control_are_detected_independently():
    report = actual()
    stages = report["phases"]
    stages["iscsi"]["frames"][0]["apps"].pop()
    stages["disabled"]["frames"].clear()
    problems = review.issues(report)
    assert "iscsi/advertised-applications" in problems
    assert "disabled/lldp-control" in problems
    stages["iscsi"]["frames"][0]["apps"][0][2] = True
    with pytest.raises(ValueError):
        review.issues(report)


def test_unrequested_or_corrupt_data_does_not_count_as_readback():
    report = actual()
    report["phases"]["split"]["commands"].append("lldp run")
    with pytest.raises(ValueError):
        review.issues(report)
    report = actual()
    report["phases"]["split"]["selected"] += "hostname unrelated\n"
    with pytest.raises(ValueError):
        review.issues(report)


def test_real_switch_readbacks_round_trip_and_compare_by_selector_and_protocol():
    phases = actual()["phases"]
    for stage in phases.values():
        if stage["selected"]:
            data = parse("eos", stage["selected"])
            assert parse("eos", translate("eos", data)) == data
    intended = "\n".join((*run.SPLIT, *run.OTHER, run.PORT, " " + run.IEEE, "!", ""))
    returned = phases["split"]["selected"]
    assert check_device("eos", intended, readback=returned).comparison == "equivalent-model"
    changed = intended.replace("860 priority 3", "860 priority 2")
    assert check_device("eos", changed, readback=returned).comparison == "different"
    wanted = intended.replace("!\n", "".join(" " + cmd + "\n" for cmd in run.PFC) + "!\n")
    checked = check_device("eos", wanted, readback=phases["pfc"]["selected"])
    assert checked.comparison == "different" and not checked.passed_offline_checks
