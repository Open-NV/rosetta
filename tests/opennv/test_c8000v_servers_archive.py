"""Real guest checkpoints remain independent of the simulated serial driver."""

import json
from pathlib import Path

import pytest

from lab.c8000v import replay_servers as replay
from opennv_rosetta import ConfigError

ROOT = Path(__file__).resolve().parents[2]
TRIAL = ROOT / "fixtures/captures/iosxe/c8000v-trial-12"


def test_dhcp_verified_before_incomplete_rpki_probe():
    trial = json.loads((TRIAL / "result.json").read_text())
    assert trial["runner_commit"] == "3e7b91b242cfe46bfb6c8075856f39483d710eea"
    assert trial["release"] == "17.18.5" and trial["evidence"] == "partial-readback"
    assert trial["verified_lines"] == {"baseline": 10, "final": 0}
    assert (
        trial["status"]
        == replay.verify_status((TRIAL / "status.txt").read_bytes())
        == "final-incomplete-target-pool"
    )
    assert trial["planned_inputs"] == ["lab/c8000v/servers/dhcp.cfg", "lab/c8000v/servers/rpki.cfg"]
    for path in trial["planned_inputs"]:
        assert (TRIAL / Path(path).name).read_bytes() == (ROOT / path).read_bytes()
    raw = (TRIAL / "baseline.txt").read_bytes()
    lines = replay.verify_dhcp(raw)
    assert lines == (TRIAL / "baseline-readback.cfg").read_text()
    assert len(lines.splitlines()) == 10
    assert not list(TRIAL.glob("final*"))
    with pytest.raises(ConfigError):
        replay.verify_final(raw)
    with pytest.raises(ConfigError):
        replay.verify_dhcp(raw.replace(b" lease 0 8\n", b""))
