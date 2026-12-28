"""Real guest checkpoints remain independent of the simulated serial driver."""

import json
from pathlib import Path

import pytest

from lab.c8000v import replay_servers as replay
from opennv_rosetta import ConfigError

ROOT = Path(__file__).resolve().parents[2]
CAPTURES = ROOT / "fixtures/captures/iosxe"


@pytest.mark.parametrize(
    ("number", "revision", "status"),
    [
        (12, "3e7b91b242cfe46bfb6c8075856f39483d710eea", "final-incomplete-target-pool"),
        (13, "9e9435166967945656520846905de035281a1477", "final-incomplete-ethernet-lan"),
    ],
)
def test_dhcp_verified_before_incomplete_rpki_probe(number, revision, status):
    folder = CAPTURES / f"c8000v-trial-{number}"
    trial = json.loads((folder / "result.json").read_text())
    assert trial["runner_commit"] == revision
    assert trial["release"] == "17.18.5" and trial["evidence"] == "partial-readback"
    assert trial["verified_lines"] == {"baseline": 10, "final": 0}
    assert trial["status"] == replay.verify_status((folder / "status.txt").read_bytes()) == status
    assert trial["planned_inputs"] == ["lab/c8000v/servers/dhcp.cfg", "lab/c8000v/servers/rpki.cfg"]
    for path in trial["planned_inputs"]:
        assert (folder / Path(path).name).read_bytes() == (ROOT / path).read_bytes()
    raw = (folder / "baseline.txt").read_bytes()
    lines = replay.verify_dhcp(raw)
    assert lines == (folder / "baseline-readback.cfg").read_text()
    assert len(lines.splitlines()) == 10
    assert not list(folder.glob("final*"))
    with pytest.raises(ConfigError):
        replay.verify_final(raw)
    with pytest.raises(ConfigError):
        replay.verify_dhcp(raw.replace(b" lease 0 8\n", b""))


def test_retry_preserved_exact_dhcp_readback():
    assert (CAPTURES / "c8000v-trial-12/baseline-readback.cfg").read_bytes() == (
        CAPTURES / "c8000v-trial-13/baseline-readback.cfg"
    ).read_bytes()
