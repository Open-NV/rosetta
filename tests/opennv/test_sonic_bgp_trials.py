"""Offline acceptance tests for archived SONiC split BGP trial reports."""

import copy
import hashlib
import json
import struct
from pathlib import Path

import pytest

from lab.sonic.split.bgp.peer import topology
from lab.sonic.split.bgp.report import check, check_readback

CAPTURES = Path(__file__).resolve().parents[2] / "fixtures/captures/sonic/split/bgp"


def load_trial(number):
    folder = CAPTURES / f"trial-{number}"
    raw = (folder / "trial.json").read_bytes()
    provenance = json.loads((folder / "provenance.json").read_text())
    assert hashlib.sha256(raw).hexdigest() == provenance["artifacts"]["trial.json"]
    return json.loads(raw)


def test_latest_archived_trial_passes_offline_check():
    assert check(load_trial(3)) is None


@pytest.mark.parametrize("number", [1, 2])
def test_earlier_trials_are_rejected(number):
    with pytest.raises(ValueError):
        check(load_trial(number))


@pytest.mark.parametrize(
    "mutate",
    [
        lambda report: report.update(build="different-build"),
        lambda report: report["inputs"].update(flowspec="0" * 64),
        lambda report: report["result"]["syntax"]["rpki"].update(unknown=False),
        lambda report: report["result"]["peer"].update(negotiated=[4]),
        lambda report: report["result"]["states"]["withdraw-4"]["6"].update(destination=False),
        lambda report: report["result"]["active"].pop(),
        lambda report: report["result"]["active"].__setitem__(11, "  local-install Ethernet4"),
        lambda report: report["result"].update(disable_rpki_build_flag=False),
        lambda report: report["result"].update(rpki_module_present=True),
        lambda report: report["result"]["topology"]["remove"]["apply"].update(exit=1),
        lambda report: report["result"]["topology"]["export"]["received"]["events"][0].__setitem__(
            3, 101
        ),
        lambda report: report["result"]["topology"]["export"]["received"].update(active=3),
        lambda report: report["result"]["topology"]["remove"]["received"]["events"].pop(),
    ],
)
def test_mutated_trial_evidence_is_rejected(mutate):
    report = copy.deepcopy(load_trial(3))
    mutate(report)

    with pytest.raises(ValueError):
        check(report)


def test_preserve_startup_failure_and_intermediate_success():
    first = load_trial(1)["result"]
    assert first["phase"] == "peer"
    assert first["peer"] == {"error": "BgpError", "negotiated": []}
    assert first["states"] == {}
    check_readback(first["active"], link_state=False)

    second = load_trial(2)["result"]
    latest = load_trial(3)["result"]
    check_readback(second["active"])
    assert second["phase"] == "complete" and "topology" not in second
    for field in ("states", "ls_established", "peer"):
        assert second[field] == latest[field]
    assert all(not stage["local_types"] for stage in latest["topology"].values())


def _update(code, data):
    attr = struct.pack("!BBH", 0x90, code, len(data)) + data
    return struct.pack("!HH", 0, len(attr)) + attr


def test_peer_compares_full_topology_keys_even_when_summary_fields_match():
    family = struct.pack("!HB", 16388, 71)
    first, second = (struct.pack("!HHBQB", 2, 10, 7, 100, extra) for extra in (1, 2))
    added = _update(14, family + bytes.fromhex("04 c0 00 02 69 00") + first + second)
    removed = _update(15, family + second + first)
    assert list(topology(added)) == [(True, 2, 7, 100, entry) for entry in (first, second)]
    assert list(topology(removed)) == [(False, 2, 7, 100, entry) for entry in (second, first)]


@pytest.mark.parametrize(
    "code,data",
    [
        (14, "4004 47"),
        (14, "4004 47 04 00"),
        (15, "4004 47 00"),
        (15, "4004 47 0002 0009 07 00000000"),
        (15, "0001 85 00"),
    ],
)
def test_peer_rejects_truncated_or_unexpected_topology(code, data):
    with pytest.raises(ValueError):
        list(topology(_update(code, bytes.fromhex(data))))
