import json
from copy import deepcopy
from pathlib import Path

from opennv_rosetta import ROOT, parse, translate

FOLDER = Path(__file__).parents[2] / "fixtures/captures/eos"


def test_eos_command_stream_only_gains_indentation():
    commands = (FOLDER / "candidate.txt").read_text().splitlines()
    formatted = (FOLDER / "candidate.cfg").read_text()
    assert commands == [line.lstrip(" ") for line in formatted.splitlines()]
    assert commands.count("no shutdown") == 1
    assert "router bgp 64512" not in commands


def test_eos_actual_readback_omits_explicit_enable_only():
    expected = json.loads((FOLDER / "expected.json").read_text())
    readback = (FOLDER / "running-readback.cfg").read_text()
    assert parse("eos", readback) == expected
    assert len(readback.splitlines()) == 5
    assert "no shutdown" not in readback
    candidate = deepcopy(expected)
    candidate[ROOT]["interfaces"]["interface"][0]["config"]["enabled"] = True
    assert parse("eos", (FOLDER / "candidate.cfg").read_text()) == candidate
    for data in (expected, candidate):
        assert parse("eos", translate("eos", data)) == data


def test_eos_capture_links_and_failure_evidence():
    record = json.loads((FOLDER / "provenance.json").read_text())
    assert record["candidate_file"] == "candidate.txt"
    assert record["readback_file"] == "running-readback.cfg"
    assert record["readback_lines"] == (FOLDER / record["readback_file"]).read_text().splitlines()
    assert record["archive_checksum_verified"] and len(record["archive_sha512"]) == 128
    assert record["container_removed_after_capture"]
    failure = record["bgp_trial"]
    assert failure["available_in_captured_guest_mode"] is False
    trial = (FOLDER / failure["file"]).read_text()
    assert failure["candidate"] in trial and failure["actual_response"] in trial
    assert "router bgp" not in (FOLDER / "running-readback.cfg").read_text()
