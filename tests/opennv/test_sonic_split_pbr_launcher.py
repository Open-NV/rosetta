"""No guest needed to replay the fixed source-routing trial and check the lab boundary."""

import copy
import json

import pytest

from lab.sonic import frr_lab
from lab.sonic.split.pbr import guest, run


def result():
    return {
        **run.expected(),
        "attached": guest.POLICY,
        "detached": guest.POLICY.split("interface Ethernet0")[0],
    }


def test_worker_checks_pinned_source_and_policy():
    args = run.inputs()
    assert args[:2] == ["-I", "-c"]
    assert run.sha(args[2]) == run.WORKER_SHA
    assert run.check(result()) == result()


@pytest.mark.parametrize("phase", ["baseline", "pbr_selected", "policy_removed"])
@pytest.mark.parametrize("source", ["matched", "control"])
@pytest.mark.parametrize("key", ["interface", "sequences"])
def test_probes_cannot_change_link_or_reuse_the_same_packet(phase, source, key):
    raw = result()
    item = raw[phase][source]
    if key == "interface":
        item[key] = "Ethernet8" if item[key] == "Ethernet4" else "Ethernet4"
    else:
        item[key] = [1, 1, 3]
    with pytest.raises(ValueError):
        run.check(raw)


@pytest.mark.parametrize(
    "text",
    [
        guest.POLICY.replace("Ethernet0", "Ethernet4"),
        guest.POLICY.replace("203.0.113.6", "203.0.113.2"),
        guest.POLICY.replace("LAB-IN seq 10", "LAB-IN seq 11"),
        guest.POLICY + "interface Ethernet4\n pbr-policy LAB-IN\n",
        guest.POLICY + guest.POLICY,
    ],
)
def test_readback_ownership_and_values(text):
    with pytest.raises(ValueError):
        guest.scoped_readback(text, True)
    with pytest.raises(ValueError):
        run.check({**result(), "detached": guest.POLICY})


def test_launcher_saves_only_bounded_output_after_guest_removal(tmp_path, monkeypatch):
    events = []

    def execute(args, label, *, timeout, pbr):
        assert args == run.inputs() and label == run.LABEL and timeout == 125 and pbr is True
        events.append("exit")
        return result()

    monkeypatch.setattr(frr_lab, "execute", execute)
    run.run(tmp_path / "pbr")
    trial = json.loads((tmp_path / "pbr/trial.json").read_text())
    assert events == ["exit"] and trial["observations"] == result()
    assert not trial["normal_startup"] and not trial["config_db_applied"]
    assert trial["network"] == "none" and trial["read_only_root"]


def test_no_diagnostic_leaks_and_exact_sequence_numbers():
    error = {"phase": "failed", "step": "policy-install"}
    assert run.check(error) == error
    bad_result = copy.deepcopy(result())
    bad_result["pbr_selected"]["matched"]["sequences"][0] = True
    for bad in [bad_result, {**error, "detail": "unexpected"}, {**error, "step": "unknown"}]:
        with pytest.raises(ValueError):
            run.check(bad)
