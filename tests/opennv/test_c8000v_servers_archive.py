"""Real guest checkpoints remain independent of the simulated serial driver."""

import json
from pathlib import Path

import pytest

from lab.c8000v import replay_servers as replay
from opennv_rosetta import ConfigError, check_device, parse, translate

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


def test_trial_14_preserves_early_mismatch_and_complete_final_projection():
    folder = CAPTURES / "c8000v-trial-14"
    trial = json.loads((folder / "result.json").read_text())
    assert trial["runner_commit"] == "7914ee584f5f21daa6d0323b98cd478324c1bc22"
    assert trial["release"] == "17.18.5" and trial["evidence"] == "readback"
    assert trial["verified_lines"] == {"baseline": 10, "rpki": 0, "final": 12}
    assert (
        replay.verify_status((folder / "status.txt").read_bytes()) == trial["status"] == "complete"
    )
    early = replay.verify_checkpoint_status((folder / "rpki-status.txt").read_bytes())
    assert early == trial["rpki_checkpoint"] == "readback-mismatch"
    assert not (folder / "rpki-readback.cfg").exists()
    assert not (folder / "rpki.txt").exists()
    assert trial["planned_inputs"] == ["lab/c8000v/servers/dhcp.cfg", "lab/c8000v/servers/rpki.cfg"]
    for path in trial["planned_inputs"]:
        assert (folder / Path(path).name).read_bytes() == (ROOT / path).read_bytes()
    baseline = replay.verify_dhcp((folder / "baseline.txt").read_bytes())
    assert baseline == (folder / "baseline-readback.cfg").read_text()
    assert baseline == (CAPTURES / "c8000v-trial-13/baseline-readback.cfg").read_text()
    verified = replay.verify_final((folder / "final.txt").read_bytes())
    assert verified == (folder / "final-readback.cfg").read_text()
    assert (
        verified
        == baseline + "router bgp 64512\n bgp rpki server tcp 192.0.2.200 port 3323 refresh 600\n"
    )
    report = check_device("iosxe", verified, readback=translate("iosxe", parse("iosxe", verified)))
    assert report.comparison == "equivalent-model" and report.candidate.round_trip
    assert not report.passed_offline_checks
    assert "rpki-cache-reachability-and-origin-policy-review-required" in report.candidate.issues


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("refresh 600", "refresh 601"),
        ("port 3323", "port 3324"),
        ("lease 0 8", "lease 0 4"),
        ("option 150 ip 192.0.2.60", "option 150 ip 192.0.2.61"),
        ("192.0.2.200", "192.0.2.201"),
    ],
)
def test_dhcp_and_rpki_drift_is_detected_in_real_projection(old, new):
    folder = CAPTURES / "c8000v-trial-14"
    native = (folder / "final-readback.cfg").read_text()
    modified = native.replace(old, new)
    assert check_device("iosxe", native, readback=modified).comparison == "different"
    projected = (folder / "final.txt").read_text()
    assert projected.endswith(native)
    with pytest.raises(ConfigError):
        replay.verify_final((projected.removesuffix(native) + modified).encode())
