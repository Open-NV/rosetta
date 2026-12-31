"""Replay both incomplete attempts and each cEOS DHCP relay control offline."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from lab.eos.smart_relay import probe
from opennv_rosetta import ROOT, check_device, parse, translate

BASE = Path(__file__).resolve().parents[2]
OUT = BASE / "fixtures/captures/eos/smart-relay"
TRIAL = json.loads((OUT / "observations.json").read_bytes())
# Global state, local override and gateway sequence, independent of the worker.
STATES = {
    "baseline": (None, None, "PPPPPPP"),
    "global": (True, None, "PPPSSSP"),
    "port-off": (True, False, "PPPPPPP"),
    "inherit": (True, None, "PPPSSSP"),
    "port-on": (None, True, "PPPSSSP"),
    "reset": (None, None, None),
}


def test_only_the_last_attempt_reported_packets():
    finished = None
    for index, folder in enumerate((OUT / "attempt-1", OUT / "attempt-2", OUT)):
        meta = json.loads((folder / "provenance.json").read_bytes())
        saved = (folder / "observations.json").read_bytes()
        assert meta["artifact_sha256"]["observations.json"] == hashlib.sha256(saved).hexdigest()
        assert meta["archive_sha512"] in (BASE / "lab/eos/run.sh").read_text()
        assert meta["removed"] and meta["container"]["network"] == "none"
        record = json.loads(saved)
        assert record["complete"] == (index == 2)
        assert record["before"] == ["interface Ethernet2", "interface Ethernet3"]
        if finished:
            assert finished < datetime.fromisoformat(record["started"])
        finished = datetime.fromisoformat(record["finished"])
        if index < 2:
            assert len(record["stages"]) == 1
            row = record["stages"][0]
            assert row["stage"] == "baseline" and "traffic" not in row and "repeat" not in row
    assert [s["stage"] for s in TRIAL["stages"]] == list(STATES)
    assert TRIAL["stages"][0]["readback"] == TRIAL["stages"][-1]["repeat"]


@pytest.mark.parametrize("row", TRIAL["stages"], ids=STATES)
def test_scoped_configuration_and_client_gateway_for_each_request(row):
    stage = row["stage"]
    default, override, gateways = STATES[stage]
    assert row["accepted"] == list(probe.PLAN[stage])
    assert row["readback"] == row["repeat"]
    # This release returned no matching status line. Never infer a status from it.
    assert row["readback"]["status"] == {}
    lines = row["readback"]["config"]
    text = "\n".join(lines) + "\n"
    assert probe.select_config(text) == lines
    candidate = parse("eos", text)
    relay = candidate[ROOT]["dhcp-relay"]
    assert relay.get("global", {}).get("smart-relay") is default
    assert relay.get("address-selection", []) == (
        []
        if override is None
        else [
            {"interface": "Ethernet2", "profile": "eos", "family": "ipv4", "smart-relay": override}
        ]
    )
    assert len(relay["relay"]) == 1
    assert relay["relay"][0]["interface"] == "Ethernet2"
    assert relay["relay"][0]["servers"] == ["203.0.113.2"]
    assert {
        item["name"]: item["config"]["address"]
        for item in candidate[ROOT]["interfaces"]["interface"]
    } == {
        "Ethernet2": ["192.0.2.1/24", "198.51.100.1/24"],
        "Ethernet3": ["203.0.113.1/30"],
    }
    rendered = translate("eos", candidate)
    assert check_device("eos", rendered, readback=text).passed_offline_checks
    if gateways is None:
        assert "traffic" not in row
        return
    observed = probe.validate(row["traffic"])
    assert observed["resolved"] is True
    assert [s["forwarded"] for s in observed["sends"]] == [
        ["primary" if label == "P" else "secondary"] for label in gateways
    ]
    assert observed["gateways"] == {
        "primary": gateways.count("P"),
        "secondary": gateways.count("S"),
        "unexpected": 0,
    }
