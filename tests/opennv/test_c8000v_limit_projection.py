"""Exact spelling reconstruction for paired maximum-prefix controls."""

from itertools import product
from pathlib import Path

import pytest

from lab.c8000v import replay_tuning as replay
from lab.c8000v.limit_projection import OPTIONS, project
from opennv_rosetta import ROOT, ConfigError, parse, translate


def report(spellings):
    labels = dict(zip([4, 6, 8, 12], spellings, strict=True))
    labels[10] = "alternate-threshold"
    lines = [
        replay.LIMITDEFAULTS_HEADER,
        *replay.LIMITDEFAULTS_EXPECTED,
        replay.COMMAND_RESULTS,
        *(f"command {i} accepted" for i in range(1, 13)),
        replay.READBACK_RESULTS,
        *(f"readback {i} {labels.get(i, 'matched')}" for i in range(1, 13)),
    ]
    return ("\n".join(lines) + "\n").encode("ascii")


def test_every_candidate_spelling_is_identified_by_exact_runner_text():
    runner = (Path(__file__).parents[2] / "lab/c8000v/run-c8000v-tuning.exp").read_text()
    for addr, variants in OPTIONS.items():
        for state, value in variants.items():
            line = f' " neighbor {addr} maximum-prefix {value}" {state}'
            assert runner.count(line) == 1


@pytest.mark.parametrize(
    "spellings", list(product(("implicit-default", "explicit-default"), repeat=4))
)
def test_spelling_of_one_neighbor_cannot_change_the_others(spellings):
    config = project(report(spellings))
    assert len(config.splitlines()) == 12
    model = parse("iosxe", config)
    assert parse("iosxe", translate("iosxe", model)) == model
    peers = {
        peer["address"]: peer["config"]["peer-controls"]
        for peer in model[ROOT]["routing"]["bgp"]["neighbor"]
    }
    assert peers["192.0.2.22"] == {
        "profile": "iosxe",
        "maximum-prefix": 200,
        "threshold-percent": 85,
        "restart-minutes": 7,
    }
    for i, state in zip((19, 20, 21, 23), spellings, strict=True):
        expected = {"profile": "iosxe", "maximum-prefix": {19: 180, 20: 180, 21: 190, 23: 210}[i]}
        if state == "explicit-default":
            expected["threshold-percent"] = 75
        if i == 21:
            expected["warning-only"] = True
        if i == 23:
            expected["discard-excess"] = True
        assert peers[f"192.0.2.{i}"] == expected


@pytest.mark.parametrize("index", range(1, 13))
@pytest.mark.parametrize(
    "state", ["not-present", "duplicate", "unavailable", "rejected-invalid-input"]
)
def test_unavailable_or_ambiguous_evidence_cannot_create_a_projection(index, state):
    raw = report(["explicit-default"] * 4)
    side = "command" if state.startswith("rejected") else "readback"
    old = next(line for line in raw.splitlines() if line.startswith(f"{side} {index} ".encode()))
    with pytest.raises(ConfigError):
        project(raw.replace(old, f"{side} {index} {state}".encode()))
