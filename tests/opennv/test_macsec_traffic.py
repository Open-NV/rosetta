"""The MACsec trace is synthetic and cannot promote hardware qualification."""

import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

from tools.macsec_traffic import DIRECTIONS, MAX_BYTES, replay

BASE = Path(__file__).parents[2]
EXAMPLE = BASE / "fixtures/macsec-variants/must-secure-traffic.json"


def load():
    return json.loads(EXAMPLE.read_bytes())


def check(data):
    return replay(json.dumps(data).encode("ascii"))


def test_only_summary_consistency_is_reported():
    for source in ("synthetic", "lab-summary"):
        data = load()
        data["source"] = source
        report = check(data)
        assert report["source"] == source
        assert report["windows_consistent"] is True
        assert report["hardware_qualified"] is False
        assert "cross-platform-interoperability-review-required" in report["pair_reviews"]
        assert "fallback-key-coverage-asymmetric" in report["pair_reviews"]
        assert "key-material-and-keychain-provisioning-review-required" in report["pair_reviews"]
        assert not any(side["case"] in str(report) for side in (data["left"], data["right"]))


def test_every_pair_uses_its_own_cipher_and_requires_two_explicit_strict_policies():
    strict = {
        family + "-" + variant
        for family in (
            "iosxe-macsec-fallback",
            "iosxe-sdwan-macsec-link",
            "nxos-macsec-link",
            "iosxr-macsec-link",
        )
        for variant in ("a", "b")
    }
    accepted = 0
    with (BASE / "inventory/macsec-pairs.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 153
    for row in rows:
        data = load()
        for side in ("left", "right"):
            data[side] = {"case": row[side + "_id"], "sha256": row[side + "_sha256"]}
        if (
            row["offline_result"] != "metadata-aligned"
            or not {row["left_id"], row["right_id"]} <= strict
        ):
            with pytest.raises(ValueError):
                check(data)
            continue
        if row["left_profile"] == "iosxe_sdwan":
            with pytest.raises(ValueError, match="cipher"):
                check(data)
            for i in (0, 2):
                for side in ("left", "right"):
                    data["windows"][i][side]["cipher"] = "GCM-AES-128"
        assert check(data)["windows_consistent"]
        accepted += 1
        data["left"], data["right"] = data["right"], data["left"]
        assert check(data)["windows_consistent"]
    assert accepted == 14


@pytest.mark.parametrize("index", range(3))
@pytest.mark.parametrize("direction", DIRECTIONS)
@pytest.mark.parametrize(
    "field",
    [
        "offered",
        "delivered",
        "clear_seen",
        "encrypted_tx",
        "validated_rx",
        "reference_before",
        "reference_after",
        "encrypted_seen",
    ],
)
def test_each_burst_and_direction_is_checked_independently(index, direction, field):
    data = load()
    burst = data["windows"][index][direction]
    if field == "offered":
        burst[field] = 0
    elif isinstance(burst[field], list):
        burst[field][1] += 1
    else:
        burst[field] += 1
    with pytest.raises(ValueError, match=direction):
        check(data)


@pytest.mark.parametrize("index", range(3))
@pytest.mark.parametrize("side", ["left", "right"])
@pytest.mark.parametrize("field", ["carrier", "secured", "cipher"])
def test_both_ends_must_have_carrier_and_match_the_expected_phase(index, side, field):
    data = load()
    state = data["windows"][index][side]
    state[field] = "unconfirmed" if field == "cipher" else not state[field]
    with pytest.raises(ValueError, match=side):
        check(data)


@pytest.mark.parametrize("value", [True, -1, 1.0, "1", None, 2**64, [4, 1], [0, True], [0, 0, 0]])
def test_corrupt_counter_samples_are_inconclusive(value):
    data = load()
    data["windows"][1]["left_to_right"]["encrypted_tx"] = value
    with pytest.raises(ValueError):
        check(data)


@pytest.mark.parametrize(
    "fault",
    [
        "monitor",
        "reset",
        "same",
        "source",
        "digest",
        "reversed",
        "missing",
        "extra",
        "unrecognized",
        "empty-burst",
        "boolean",
        "unknown-case",
        "float",
    ],
)
def test_incomplete_report_cannot_pass(fault):
    data = load()
    first = data["windows"][0]
    if fault == "monitor":
        first["monitor_drops"] = 1
    elif fault == "reset":
        first["right_to_left"]["validated_rx"] = [200, 0]
    elif fault == "same":
        data["left"] = data["right"]
    elif fault == "source":
        data["source"] = "verified"
    elif fault == "digest":
        data["left"]["sha256"] = "0" * 64
    elif fault == "reversed":
        data["windows"].reverse()
    elif fault == "missing":
        data["windows"].pop(1)
    elif fault == "extra":
        data["windows"].append(first)
    elif fault == "unrecognized":
        first["left"]["key"] = "private-marker"
    elif fault == "empty-burst":
        first["right_to_left"].update(
            offered=0,
            delivered=0,
            clear_seen=0,
            encrypted_tx=[0, 0],
            validated_rx=[0, 0],
            encrypted_seen=0,
        )
    elif fault == "boolean":
        first["left"]["secured"] = 1
    elif fault == "unknown-case":
        data["left"]["case"] = ["unknown"]
    elif fault == "float":
        first["left_to_right"]["delivered"] = 32.0
    with pytest.raises(ValueError):
        check(data)


def test_rejects_duplicate_json_fields_large_inputs_invalid_encodings_and_deep_nesting():
    raw = EXAMPLE.read_bytes()
    for bad in (
        raw.replace(b'"carrier": true', b'"carrier": false, "carrier": true', 1),
        raw + b" " * MAX_BYTES,
        b"\xff",
        b"[" * 2000 + b"]" * 2000,
    ):
        with pytest.raises(ValueError):
            replay(bad)


def test_cli_never_prints_unknown_input_fields_or_values(tmp_path):
    private = tmp_path / "report.json"
    sample = load()
    sample["windows"][0]["left"]["private-field"] = "private-value"
    private.write_text(json.dumps(sample))
    result = subprocess.run(
        [sys.executable, "-m", "tools.macsec_traffic", str(private)],
        cwd=BASE,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert not result.stdout
    assert result.stderr == "MACsec report rejected (unexpected report fields).\n"


@pytest.mark.parametrize("field", ["counter_resets", "counter_wraps", "association_changes"])
@pytest.mark.parametrize("index", range(3))
@pytest.mark.parametrize("side", ["left", "right"])
def test_event_history_invalidates_even_a_plausible_positive_delta(index, side, field):
    data = load()
    data["windows"][index][side][field] = 1
    with pytest.raises(ValueError, match="discontinuity"):
        check(data)


@pytest.mark.parametrize("direction", DIRECTIONS)
@pytest.mark.parametrize("field", ["reference_before", "reference_after"])
@pytest.mark.parametrize("control", [[0, 0], [1, 0], [True, True], [0], None])
def test_no_observation_of_clear_traffic_requires_a_working_monitor(direction, field, control):
    data = load()
    data["windows"][1][direction][field] = control
    with pytest.raises(ValueError, match=direction):
        check(data)
