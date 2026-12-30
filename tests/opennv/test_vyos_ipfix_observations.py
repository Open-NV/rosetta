"""Replay sanitized observations from one isolated VyOS trial."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

from lab.vyos.observability import bundle, probe, report
from opennv_rosetta import parse, translate
from opennv_rosetta.model import ROOT as ROOT_KEY

ROOT = Path(__file__).resolve().parents[2]
RECORDS = ROOT / "fixtures/captures/vyos/ipfix"
# Shared launchers evolve. Pin their exact bytes at the recorded revision.
HISTORICAL = {
    "lab/vyos/run-container.sh": "420b6242db5eb15bd20e9dcb53f0c407dece3ba7e884d9386626f0634353da27",
    "lab/vyos/macsec/run.exp": "ffe20d6c770b0733ae188bb5eaa20dc98d04c7b246eb6692d13bcfe74125c6a6",
    "lab/vyos/run.sh": "2258a8018e275d940bb12831e012c2911c9cc8eb836b0e4bc826ece331f4b86e",
    "lab/vyos/run-container.py": "783a4bcefd280f214b7c50e18ab6069343ddf92eb4e079c9b7e5c56497f72b73",
}


def test_artifact_identity_and_observations():
    raw = (RECORDS / "provenance.json").read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "537133db9407f08a32e7442af4dabdf577fbef2ac6dfd776b91d18209653b210"
    )
    info = json.loads(raw)
    assert info["runner_revision"] == "bc1e1d41e7a3c2dabbe171af57cdfcf047e6597a"
    for path, digest in info["runner_sha256"].items():
        assert digest == (
            HISTORICAL[path]
            if path in HISTORICAL
            else sha256((ROOT / path).read_bytes()).hexdigest()
        )
    assert {
        path.name: sha256(path.read_bytes()).hexdigest()
        for path in RECORDS.iterdir()
        if path.name != "provenance.json"
    } == info["artifact_sha256"]
    data = json.loads((RECORDS / "trial.json").read_text())
    assert data["iso_sha256"] == "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
    assert data["minisign_verified"] is True
    assert data["probe_sha256"] == sha256(bundle.archive(ipfix=True)).hexdigest()
    assert (
        data["status"] == "matched" and data["exit_code"] == 0 and data["last_step"] == "complete"
    )
    cfg = (RECORDS / "running-readback.set").read_text()
    assert data["readback_sha256"] == sha256(cfg.encode("ascii")).hexdigest()
    assert (
        report.decode_mask(probe.encode_readback(cfg.splitlines(), ipfix=True), ipfix=True) == cfg
    )
    model = parse("vyos", cfg)
    assert model == parse("vyos", probe.IPFIX) == parse("vyos", translate("vyos", model))
    device = model[ROOT_KEY]
    system = device["system"]["config"]
    flow = device["flow-export"]
    assert system["time-zone"] == {"name": "Etc/UTC"}
    assert system["pre-login-banner"] == "Isolated observation lab."
    assert system["post-login-banner"] == "Test session established."
    assert flow["version"] == 10
    assert flow["active-timeout"] == 1800 and flow["inactive-timeout"] == 15
    assert flow["sampling-rate"] == 1000
    assert flow["flow-collector"] == [
        {"flow-address": "192.0.2.240", "port": 4739},
        {"flow-address": "2001:db8:100::10", "port": 4740},
    ]
    assert [r["flow-name"] for r in flow["flow-interface"]] == ["eth0", "eth1"]
