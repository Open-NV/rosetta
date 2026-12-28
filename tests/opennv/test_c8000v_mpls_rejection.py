"""Trial 8 records a command rejection without inferring its cause."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).parents[2]
TRIAL = ROOT / "fixtures/captures/iosxe/c8000v-trial-8"


def test_trial_eight_stops_at_rejected_mpls_ldp_router_id():
    record = json.loads((TRIAL / "result.json").read_text(encoding="utf-8"))
    planned = (TRIAL / "planned-input.cfg").read_text(encoding="ascii")
    expected_confirmed = [
        "configure terminal",
        "hostname ROSETTA-C8000V",
        "interface Loopback102",
        "description LAB-MPLS-LDP-ID",
        "ip address 198.51.100.102 255.255.255.255",
        "no shutdown",
        "exit",
    ]
    rejected = "mpls ldp router-id Loopback102"

    assert planned == (ROOT / "lab/c8000v/mpls.cfg").read_text(encoding="ascii")
    assert record["platform"] == "iosxe" and record["release"] == "17.18.5"
    assert (
        record["image_sha512"]
        == json.loads(
            (ROOT / "fixtures/captures/iosxe/c8000v-trial-7/result.json").read_text(
                encoding="utf-8"
            )
        )["image_sha512"]
    )
    assert record["runner_commit"] == "929475341857202935685a3c96739ef9a50f9da9"
    assert record["evidence"] == "incomplete"
    assert [item["index"] for item in record["commands"]] == list(range(7))
    assert [item["command"] for item in record["commands"]] == expected_confirmed
    assert all(item["confirmation"] == "prompt-confirmed" for item in record["commands"])
    assert record["rejected_command"] == {
        "index": 7,
        "command": rejected,
    }
    assert record["rejection_category"] in {
        "invalid",
        "incomplete",
        "ambiguous",
        "error",
        "unknown",
    }
    assert record["rejection_category"] == "unknown"
    assert record["readback"] == {"outcome": "not-attempted", "verified_lines": []}
    assert record["planned_input"] == "lab/c8000v/mpls.cfg"
    assert not (TRIAL / "running-readback.cfg").exists()
