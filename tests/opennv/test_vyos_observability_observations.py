"""Replay sanitized observations from one isolated VyOS trial."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

from lab.vyos.observability import probe, report
from opennv_rosetta import parse, translate
from opennv_rosetta.model import ROOT as ROOT_KEY

ROOT = Path(__file__).resolve().parents[2]
RECORDS = ROOT / "fixtures/captures/vyos/observability"
# Shared launchers evolve. Pin their exact bytes at the recorded revision.
HISTORICAL = {
    "lab/vyos/run.sh": "1ecc38a0e30691d85a77488b4bf854f38c484c7db107775ddf0d0697dde5bf78",
    "lab/vyos/run-container.sh": "9fc326d5a36897caf1f1dc135d9a180f87444f6326b1fbbbd1820d3c75f6feb0",
    "lab/vyos/run-container.py": "cdbca4615311ca1021459809acb7101472508e13e07b33377eab4c46c00847bd",
    "lab/vyos/macsec/run.exp": "2c8a58012f8bbd12e2dcbeac0f9e1834aa2849a04d5b5ee7e6f325f0efd69bf6",
    "lab/vyos/observability/bundle.py": "57cd20006961734c2fe4026a165d0779aefe34406341678cfa31575f2331ec6b",
    "lab/vyos/observability/probe.py": "c126690130d38f59f84227fd84239b3fe2e07cffbc0b33f280855b40ef72e573",
    "lab/vyos/observability/report.py": "ecfcdf51b5b0cad10baafc6b3a31d0c72bd88f28c2203799fc51c82f0ae5a6da",
}


def test_artifact_identity_and_observations():
    raw = (RECORDS / "provenance.json").read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "a36b50cca381215920f56b1e6de88d2d18f97236ad0803674b1a3f233977dca3"
    )
    info = json.loads(raw)
    assert info["runner_revision"] == "c901962b7d090a383637082040d89c1773f276dc"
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
    assert (
        data["probe_sha256"] == "a0f05faf201dcb575c0cc0a4288bf027859edda219d18484818d0809ce6a9a46"
    )
    assert (
        data["status"] == "matched" and data["exit_code"] == 0 and data["last_step"] == "complete"
    )
    cfg = (RECORDS / "running-readback.set").read_text()
    assert data["readback_sha256"] == sha256(cfg.encode("ascii")).hexdigest()
    assert (
        report.decode_mask(probe.encode_readback(cfg.splitlines(), ipfix=False), ipfix=False) == cfg
    )
    model = parse("vyos", cfg)
    assert model == parse("vyos", probe.CANDIDATE) == parse("vyos", translate("vyos", model))
    device = model[ROOT_KEY]
    system = device["system"]["config"]
    flow = device["flow-export"]
    assert system["time-zone"] == {"name": "Etc/UTC"}
    assert system["pre-login-banner"] == "Authorized lab configuration only."
    assert "post-login-banner" not in system
    assert flow["version"] == 9 and flow["flow-interface"] == [{"flow-name": "eth0"}]
    assert flow["flow-collector"] == [{"flow-address": "192.0.2.240", "port": 4739}]
    assert device["routing"]["bmp"] == {"profile": "vyos", "frr-enabled": True}
