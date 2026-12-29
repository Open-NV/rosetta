"""Replay bounded full-duplex MACsec observations for existing must-secure fixtures.

No device access. Each sample covers one quiet Ethernet link and a fixed burst
of marked user frames. No configuration, capture text or keys in the input.
Run as python -m tools.macsec_traffic from the repository root.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from opennv_rosetta import macsec_pair
from tools.macsec_matrix import compare, endpoints

MAX_BYTES = 16384
PHASES = ("secured", "unsecured", "restored")
DIRECTIONS = ("left_to_right", "right_to_left")


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _unique(items):
    obj = dict(items)
    _require(len(obj) == len(items), "duplicate JSON field")
    return obj


def _keys(obj, *fields):
    _require(isinstance(obj, dict) and obj.keys() == set(fields), "unexpected report fields")


def _counter(value):
    _require(type(value) is int and 0 <= value < 2**64, "invalid frame count")
    return value


def _delta(values):
    _require(isinstance(values, list) and len(values) == 2, "expected two counter samples")
    before, after = map(_counter, values)
    _require(after >= before, "counter reset or wrap within the measurement")
    return after - before


def _pair(obj):
    available = {endpoint.case: endpoint for endpoint in endpoints()}
    selected = []
    suites = []
    for side in ("left", "right"):
        ref = obj[side]
        _keys(ref, "case", "sha256")
        _require(isinstance(ref["case"], str) and ref["case"] in available, "unknown fixture")
        endpoint = available[ref["case"]]
        _require(ref["sha256"] == endpoint.fields(side)[side + "_sha256"], "fixture changed")
        selected.append(endpoint)
    _require(selected[0] != selected[1], "two distinct endpoints required")
    comparison = compare(*selected)
    _require(comparison["offline_result"] == "metadata-aligned", "pair requires investigation")
    for endpoint in selected:
        parsed = macsec_pair._endpoint(endpoint.profile, endpoint.native)
        policy = macsec_pair._policy_for(parsed, parsed.bindings[0])
        _require(
            policy and macsec_pair._failure_policy(parsed, policy) == "must-secure",
            "explicit must-secure required on each endpoint",
        )
        suites.append(policy.get("cipher-suite"))
    _require(suites[0] and suites[0] == suites[1], "one explicit common cipher required")
    return suites[0], comparison["reviews"].split()


def _burst(sample, secured):
    _keys(
        sample,
        "offered",
        "delivered",
        "clear_seen",
        "encrypted_tx",
        "validated_rx",
        "reference_before",
        "reference_after",
        "encrypted_seen",
    )
    for key in ("reference_before", "reference_after"):
        control = sample[key]
        _require(isinstance(control, list) and len(control) == 2, "missing monitor control")
        offered, observed = map(_counter, control)
        _require(
            offered > 0 and observed == offered, "monitor reference burst missing or incomplete"
        )
    sent = _counter(sample["offered"])
    _require(sent > 0, "empty test burst")
    expected = sent if secured else 0
    _require(_counter(sample["clear_seen"]) == 0, "clear user frame observed")
    _require(_counter(sample["encrypted_seen"]) == expected, "unexpected encrypted frames on link")
    _require(_counter(sample["delivered"]) == expected, "unexpected delivered count")
    _require(_delta(sample["encrypted_tx"]) == expected, "unexpected encrypted TX count")
    _require(_delta(sample["validated_rx"]) == expected, "unexpected peer validated RX count")


def replay(raw: bytes) -> dict:
    """Return only fixed report labels and review codes, never user-supplied values."""
    _require(0 < len(raw) <= MAX_BYTES and raw.isascii(), "invalid report size or encoding")
    try:
        obj = json.loads(raw.decode("ascii"), object_pairs_hook=_unique)
    except (ValueError, RecursionError) as error:
        raise ValueError("invalid report JSON") from error
    _keys(obj, "schema", "source", "left", "right", "windows")
    _require(obj["schema"] == "macsec-traffic-v1", "unexpected schema")
    _require(obj["source"] in ("synthetic", "lab-summary"), "unknown summary origin")
    suite, reviews = _pair(obj)
    windows = obj["windows"]
    _require(isinstance(windows, list) and len(windows) == len(PHASES), "expected three windows")
    for phase, window in zip(PHASES, windows, strict=True):
        _keys(window, "phase", "left", "right", "monitor_drops", *DIRECTIONS)
        _require(window["phase"] == phase, "unexpected window order")
        secured = phase != "unsecured"
        _require(_counter(window["monitor_drops"]) == 0, "incomplete link observation")
        for side in ("left", "right"):
            state = window[side]
            _keys(
                state,
                "carrier",
                "secured",
                "cipher",
                "counter_resets",
                "counter_wraps",
                "association_changes",
            )
            for key in ("counter_resets", "counter_wraps", "association_changes"):
                _require(_counter(state[key]) == 0, f"{phase} {side} discontinuity reported")
            _require(state["carrier"] is True, f"{phase} {side} carrier missing")
            _require(state["secured"] is secured, f"{phase} {side} secured state differs")
            _require(
                state["cipher"] == (suite if secured else None), f"{phase} {side} cipher differs"
            )
        for direction in DIRECTIONS:
            try:
                _burst(window[direction], secured)
            except ValueError as error:
                raise ValueError(f"{phase} {direction} {error}") from error
    return {
        "source": obj["source"],
        "windows_consistent": True,
        "pair_reviews": reviews,
        "hardware_qualified": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    try:
        with args.report.open("rb") as stream:
            result = replay(stream.read(MAX_BYTES + 1))
    except OSError:
        parser.exit(2, "Could not read report.\n")
    except ValueError as error:
        parser.exit(1, f"MACsec report rejected ({error}).\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
