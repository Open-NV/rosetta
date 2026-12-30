"""One rejected C8000V trial must never count as a working firewall or VPN."""

import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from lab.c8000v import security_report as report

ROOT = Path(__file__).resolve().parents[2]
TRIAL = ROOT / "fixtures/captures/iosxe/c8000v-security/trial-1"


def test_security_evidence_and_boundaries():
    raw = (TRIAL / "provenance.json").read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "f027b5dcc7f3b65db56c9e1d073b802cb5e4fec8aeb31000793200519f1c1e57"
    )
    info = json.loads(raw)
    assert info["runner_revision"] == "ac0406cdf8e23bd7e391e58293783d84643b753a"
    assert info["runner_sha256"][info["candidate"]] == report.SHA256
    assert info["release"] == "17.18.5" and info["platform"] == "iosxe"
    assert datetime.fromisoformat(info["started_utc"]) < datetime.fromisoformat(
        info["finished_utc"]
    )
    assert info["exit_code"] == 0 and info["status"] == "projection-complete"
    assert not any(
        info[key + "_tested"] for key in ("peer", "forwarding", "managed", "persistence")
    )
    projection = TRIAL / "projection.txt"
    assert info["artifact_sha256"] == {
        "projection.txt": sha256(projection.read_bytes()).hexdigest()
    }
    assert info["command_results"] == report.summary(projection)
    assert info["command_results"]["confirmed"] == 0
    assert info["command_results"]["counts"] == {"preexisting": 2, "rejected": 11, "skipped": 29}
    packages, rows = report.replay(projection)
    assert packages == ["unknown"] * 4
    assert {name for name, row in rows.items() if row["diagnostic"] == "invalid"} == {
        "inside",
        "outside",
        "web",
        "dns",
        "streams",
        "policy",
        "proposal",
        "ike-policy",
        "ike-profile",
        "transform",
        "profile",
    }
    assert {name for name, row in rows.items() if row["diagnostic"] == "dependency"} == {
        "pair",
        "lan-zone",
        "wan-zone",
    }
    assert report.selected(projection) == ""
    assert not (TRIAL / "selected.cfg").exists()
    assert len(report.plan()) == len(rows) == 42
