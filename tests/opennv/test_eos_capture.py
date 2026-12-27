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


def test_running_routing_state_retains_every_parent_and_setting():
    folder = FOLDER / "routing"
    raw = (folder / "candidate.cfg").read_text()
    assert [line.lstrip(" ") for line in raw.splitlines()] == (
        folder / "candidate.txt"
    ).read_text().splitlines()
    readback = (folder / "running-readback.cfg").read_text()
    assert len(readback.splitlines()) == 16
    # Establish expected values independently of parser output and test both orders.
    loop = {
        "name": "Loopback101",
        "config": {
            "name": "Loopback101",
            "description": "LAB-ROSETTA-BGP-ROUTER-ID",
            "address": ["192.0.2.10/32"],
        },
    }
    port = {
        "name": "Ethernet1",
        "config": {
            "name": "Ethernet1",
            "description": "LAB-ROSETTA-BGP-PEER-LINK",
            "routed": True,
            "address": ["192.0.2.101/30"],
        },
    }
    for native, interfaces in [(raw, [loop, port]), (readback, [port, loop])]:
        expected = {
            ROOT: {
                "system": {"config": {"hostname": "ROSETTA-EOS-BGP", "ipv4-routing": True}},
                "interfaces": {"interface": interfaces},
                "routing": {
                    "static-route": [{"prefix": "198.51.100.0/24", "next-hop": "Null0"}],
                    "bgp": {
                        "config": {"local-as": 64512, "router-id": "192.0.2.101"},
                        "neighbor": [{"address": "192.0.2.102", "config": {"remote-as": 64513}}],
                        "afi-safi": [
                            {
                                "name": "ipv4-unicast",
                                "peer": [{"address": "192.0.2.102", "config": {"activate": True}}],
                                "network": ["198.51.100.0/24"],
                            }
                        ],
                    },
                },
            }
        }
        assert parse("eos", native) == expected
        assert parse("eos", translate("eos", expected)) == expected
    record = json.loads((folder / "provenance.json").read_text())
    assert (
        record["archive_sha512"]
        == json.loads((FOLDER / "provenance.json").read_text())["archive_sha512"]
    )
    assert record["container_removed_after_capture"] and not record["session_establishment_tested"]
    assert "attempt 7" in (folder / "initial-rejection.txt").read_text()
