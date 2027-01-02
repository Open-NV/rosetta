"""Reproduce both cEOS forwarding discrepancies without turning them into passes."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.eos.link import nat_frames, nat_traffic

SAVED = Path(__file__).resolve().parents[2] / "fixtures/captures/eos/nat-static"


@pytest.mark.parametrize("trial,phases", [(1, nat_frames.PHASES), (2, nat_frames.EXTENDED)])
def test_recorded_switch_configuration_and_udp_controls(trial, phases):
    folder = SAVED / f"traffic-{trial}"
    meta = json.loads((folder / "provenance.json").read_text())
    raw = (folder / "observations.json").read_bytes()
    assert meta["observations_sha256"] == hashlib.sha256(raw).hexdigest()
    assert meta["result"] == "mismatch" and meta["runner_exit"] == 1 and meta["removed"]
    assert meta["resources"]["network"] == "none"
    assert (
        meta["runner_sha256"]["lab/eos/link/nat-static.cfg"]
        == hashlib.sha256(nat_traffic.SOURCE.read_bytes()).hexdigest()
    )
    data = json.loads(raw)
    active = {"configured", "source-only", "destination-only"}
    assert nat_traffic.compare(data, phases) == {
        phase: 12 if phase in active else 0 for phase in phases
    }
    with pytest.raises(ValueError, match="Unexpected UDP deliveries"):
        nat_traffic.check(data, phases)
    for row in data["rounds"]:
        labels = [p[1] for p in row["traffic"]]
        assert labels == ["unseen" if row["phase"] in active else "unchanged"] * 12
        if row["phase"] == "source-only":
            assert [r.strip() for r in row["selected"] if "ip nat" in r] == [nat_traffic.RULES[0]]
        if row["phase"] == "destination-only":
            assert [r.strip() for r in row["selected"] if "ip nat" in r] == [nat_traffic.RULES[1]]


@pytest.mark.parametrize(
    "fault",
    [
        "wrong-parent",
        "wrong-phase",
        "missing-stage",
        "missing-probe",
        "digest",
        "wrong-missing",
        "extra-rule",
        "partial",
    ],
)
def test_tampering_cannot_be_mistaken_for_a_forwarding_discrepancy(fault):
    report = json.loads((SAVED / "traffic-2/observations.json").read_text())
    rows = report["rounds"]
    if fault == "wrong-parent":
        contents = rows[1]["selected"]
        source_rule = "   " + nat_traffic.RULES[0]
        contents.remove(source_rule)
        contents.insert(contents.index("interface Ethernet2"), source_rule)
    elif fault == "wrong-phase":
        rows[3], rows[5] = rows[5], rows[3]
    elif fault == "missing-stage":
        rows.pop()
    elif fault == "missing-probe":
        rows[1]["traffic"].pop()
    elif fault == "digest":
        rows[0]["traffic"][0][2] = rows[2]["traffic"][0][2]
    elif fault == "wrong-missing":
        rows[1]["traffic"][0][2] = "ff"
    elif fault == "extra-rule":
        rows[2]["selected"].append("   " + nat_traffic.RULES[0])
    else:
        report["complete"] = False
    with pytest.raises(ValueError):
        nat_traffic.compare(report)
