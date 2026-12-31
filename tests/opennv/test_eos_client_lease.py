"""Replay the translated CLI, server counters, learned addresses and connected routes."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from lab.eos.dhcp_client import probe
from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "fixtures/captures/eos/client-lease"
TRIAL = json.loads((OUT / "observations.json").read_bytes())
STEPS = (
    ("baseline", None),
    ("first", "192.0.2.10/24"),
    ("clear", None),
    ("second", "192.0.2.20/24"),
    ("reset", None),
)


def test_translated_trial_and_dependencies_are_pinned():
    meta = json.loads((OUT / "provenance.json").read_bytes())
    assert meta["removed"] is True and TRIAL["complete"] is True
    assert meta["container"] == {
        "network": "none",
        "cpu_limit": 1,
        "memory_limit_bytes": 3 * 1024**3,
        "mounts": 0,
    }
    start, finish = (datetime.fromisoformat(meta[k]) for k in ("started_utc", "finished_utc"))
    assert (
        start
        <= datetime.fromisoformat(TRIAL["started"])
        < datetime.fromisoformat(TRIAL["finished"])
        < finish
    )
    assert [s["stage"] for s in TRIAL["stages"]] == [name for name, _ in STEPS]
    assert set(meta["example_sha256"]) == {"examples/vyos-dhcp.set", "examples/eos-dhcp.cfg"}
    assert set(meta["artifact_sha256"]) == {"observations.json"}
    for base, key in ((ROOT, "example_sha256"), (OUT, "artifact_sha256")):
        for name, digest in meta[key].items():
            assert hashlib.sha256((base / name).read_bytes()).hexdigest() == digest


@pytest.mark.parametrize("index", range(len(STEPS)))
def test_routes_follow_leases_and_withdrawals(index):
    row = TRIAL["stages"][index]
    stage, lease = STEPS[index]
    cfg = ["interface Ethernet2", "no switchport"]
    if lease:
        cfg.append("ip address dhcp")
        assert row["accepted"] == cfg == list(probe.client_example())
        assert probe.validate_counts(row["exchange"]) == {
            "discover": 1,
            "offer": 1,
            "request": 1,
            "ack": 1,
            "decline": 0,
        }
        text = cfg[0] + "\n " + "\n ".join(cfg[1:]) + "\n!\n"
        assert probe.project(text) == cfg
        data = to_openconfig(parse("eos", text), platform="eos")
        assert lease.split("/")[0] not in json.dumps(data)
        candidate = from_openconfig(data, platform="vyos", interface_map={"Ethernet2": "eth0"})
        assert translate("vyos", candidate) == (ROOT / "examples/vyos-dhcp.set").read_text()
    else:
        assert "exchange" not in row
        assert row["accepted"] == list(probe.SETUP if stage == "baseline" else probe.WITHDRAW)
    assert (
        row["readback"]
        == row["repeat"]
        == {
            "config": cfg,
            "address": lease,
            "connected": lease is not None,
        }
    )


def test_projection_rejects_other_addresses_and_misleading_results():
    assert probe.address("Ethernet2   unassigned  up  up") is None
    assert probe.address("Et2 192.0.2.10/24 up up") == "192.0.2.10/24"
    for raw in ("Et3 unassigned", "Et2 192.0.2.99/24", "Et2 unassigned\nEt2 192.0.2.10/24"):
        with pytest.raises(probe.CampaignError):
            probe.address(raw)
    with pytest.raises(probe.CampaignError):
        probe.project("interface Ethernet2\n ip address 192.0.2.10/24")
    counts = TRIAL["stages"][1]["exchange"]
    for invalid in ({"ack": True}, {"ack": 2}, {"offer": 0}, {"extra": 1}, {"request": 65}):
        with pytest.raises(probe.CampaignError):
            probe.validate_counts({**counts, **invalid})
