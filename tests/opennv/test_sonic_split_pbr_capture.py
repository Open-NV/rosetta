"""Provenance and forwarding checks for the five packaged-FRR PBR trials."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.sonic.split.pbr import guest, run

ROOT = Path(__file__).resolve().parents[2]
TRIALS = ROOT / "fixtures/captures/sonic/split/pbr"
DIGESTS = (
    "bd63150c9971d5cd57627911614d53f840b4924ac4df673ec4906a3b7c885d5a",
    "aa60232cc6c6c8a6d425fa849fab1e62cd05ff6b87823e752533628a97984cfc",
    "c3bbd5e849036213daf73f31b7c1e42c307fc63dd5f8997d16e0c217422aacea",
    "5b9e69f270cc9efc80c04eea75914057b3c8137690c7ec04ef615689b3ce6981",
    "011c1d43bc5004adcd65b72e943a524d01061cea248ef56db0b006e0348e052d",
)


@pytest.mark.parametrize("number", range(1, 6))
def test_replay_policy_trials(number):
    path = TRIALS / f"trial-{number}" / "provenance.json"
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == DIGESTS[number - 1]
    record = json.loads(raw)
    assert record["trial"] == number and record["removed"]
    assert not record["normal_startup"] and not record["config_db_applied"]
    assert record["guest_sha256"] == record["runner_sha256"]["lab/sonic/split/pbr/guest.py"]
    assert record["image_config_id"] == run.IMAGE and record["network"] == "none"
    result = run.check(record["observations"])
    if number < 5:
        assert record["exit_code"] != 0
        assert result["phase"] == "failed" and result["step"] == "policy-withdraw"
        if number == 4:
            assert result["diagnosis"]["policy_state"] == "detached"
            assert result["diagnosis"]["return_code"] == 0
        return
    assert record["exit_code"] == 0 and result["phase"] == "complete"
    assert result["policy_sha256"] == run.sha(guest.POLICY)
    assert result["attached"] == guest.POLICY
    assert result["detached"] == guest.POLICY.split("interface Ethernet0")[0]
    assert [
        result[k]["matched"]["interface"] for k in ("baseline", "pbr_selected", "policy_removed")
    ] == ["Ethernet4", "Ethernet8", "Ethernet4"]
    for phase in ("baseline", "pbr_selected", "policy_removed"):
        assert result[phase]["control"] == {"interface": "Ethernet4", "sequences": [1, 2, 3]}
        assert result[phase]["matched"]["sequences"] == [1, 2, 3]


@pytest.mark.parametrize(
    "edits",
    [
        {"marker": "raw data"},
        {"return_code": False},
        {"frr_exited": [0, 0, 0]},
        {"policy_state": "other"},
        {"reason": "raw data"},
    ],
)
def test_reject_unknown_or_unbounded_diagnostics(edits):
    path = TRIALS / "trial-4/provenance.json"
    supplied = json.loads(path.read_text())["observations"]
    supplied["diagnosis"].update(edits)
    with pytest.raises(ValueError):
        run.check(supplied)
