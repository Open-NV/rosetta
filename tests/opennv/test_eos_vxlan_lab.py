"""Replay the actual cEOS tenant captures without starting a guest."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.eos.vxlan import probe

CAPTURES = Path(__file__).resolve().parents[2] / "fixtures/captures/eos/vxlan-tenants"


@pytest.mark.parametrize("trial,mode,flood", [(1, "vxlan-traffic", 6), (2, "vxlan-translated", 12)])
def test_tenant_delivery_receipt(trial, mode, flood):
    folder = CAPTURES / f"trial-{trial}"
    record = json.loads((folder / "provenance.json").read_text())
    translated = trial == 2
    assert record["trial"] == trial and record["mode"] == mode
    assert record["result"] == "matched" and record["removed"]
    assert record["network"] == "none" and not record["host_mounts"]
    expected = {"candidate.cfg", "observed.cfg", "exchange.json"}
    assert set(record["capture_sha256"]) == expected
    for name in expected:
        actual = hashlib.sha256((folder / name).read_bytes()).hexdigest()
        assert actual == record["capture_sha256"][name]
    candidate = (folder / "candidate.cfg").read_text()
    assert probe.candidate(translated) == candidate
    observed = (folder / "observed.cfg").read_text()
    assert probe.extract("hostname LAB\n!\n" + observed, translated) == observed
    assert ("no shutdown" in candidate) == translated
    assert "no shutdown" not in observed
    assert json.loads((folder / "exchange.json").read_text()) == {
        "received": {"flood": flood, "inbound": 6, "unmapped": 0, "return": 6},
        "readback_sha256": record["capture_sha256"]["observed.cfg"],
    }


@pytest.mark.parametrize(
    "before,after",
    [
        ("vni 10130", "vni 10120"),
        ("access vlan 130", "access vlan 120"),
        ("192.0.2.100", "192.0.2.102"),
        ("192.0.2.99 ", ""),
        ("vxlan source-interface Loopback20", "vxlan source-interface Loopback2"),
        ("interface Vxlan1", "interface Vxlan1\n   shutdown"),
        ("interface Ethernet2", "interface Ethernet2\n   switchport access vlan 120"),
        ("interface Ethernet2", "interface Ethernet3"),
    ],
)
def test_reject_tenant_configuration_drift(before, after):
    observed = (CAPTURES / "trial-2/observed.cfg").read_text()
    assert before in observed
    with pytest.raises(probe.CampaignError):
        probe.extract(observed.replace(before, after, 1), True)
