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


def test_delayed_neighbor_lines_can_fill_gaps_in_a_framed_scan():
    final = report(["implicit-default"] * 4)
    early = final.splitlines()
    for i in range(3, 13):
        early[-13 + i] = f"readback {i} not-present".encode()
    initial = b"\n".join(early) + b"\n"
    assert project(final, initial=initial) == project(final, initial=final) == project(final)
    with pytest.raises(ConfigError):
        project(initial, initial=final)


@pytest.mark.parametrize("index", [4, 6, 8, 12])
@pytest.mark.parametrize("spelling", ["implicit-default", "explicit-default"])
def test_a_threshold_must_keep_its_first_positive_spelling(index, spelling):
    final = report([spelling] * 4)
    other = "explicit-default" if spelling == "implicit-default" else "implicit-default"
    initial = final.replace(
        f"readback {index} {spelling}".encode(), f"readback {index} {other}".encode()
    )
    assert project(initial) != project(final)
    with pytest.raises(ConfigError, match="conflicts"):
        project(final, initial=initial)


@pytest.mark.parametrize("index", range(1, 13))
@pytest.mark.parametrize("state", ["duplicate", "unavailable"])
def test_a_later_scan_cannot_repair_an_ambiguous_first_observation(index, state):
    final = report(["explicit-default"] * 4)
    initial = final.splitlines()
    initial[-13 + index] = f"readback {index} {state}".encode()
    with pytest.raises(ConfigError, match="conflicts"):
        project(final, initial=b"\n".join(initial) + b"\n")


def test_scans_must_have_the_same_accepted_commands():
    final = report(["explicit-default"] * 4)
    changed = final.replace(b"command 4 accepted", b"command 4 rejected-invalid-input")
    with pytest.raises(ConfigError, match="command outcomes"):
        project(final, initial=changed)
    with pytest.raises(ConfigError):
        project(changed, initial=changed)
    with pytest.raises(ConfigError):
        project(final, initial=b"")
