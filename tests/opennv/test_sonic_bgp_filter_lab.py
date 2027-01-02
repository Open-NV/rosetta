"""Replay stored evidence without starting a network OS."""

import hashlib
import json

import pytest

from lab.sonic.bgp_filters import guest, report, run
from lab.vyos.bgp_transit import peer


@pytest.fixture(scope="module")
def inputs():
    return report.archived_inputs()


def archived(number):
    path = report.ARCHIVE / f"trial-{number}"
    raw = (path / "trial.json").read_bytes()
    manifest = json.loads((path / "provenance.json").read_bytes())
    assert hashlib.sha256(raw).hexdigest() == manifest["artifacts"]["trial.json"]
    data = json.loads(raw)
    assert data["guest_sha256"] == manifest["runner_sha256"]["lab/sonic/bgp_filters/guest.py"]
    assert data["input_sha256"] == manifest["conversion_sha256"]["examples/sonic-bgp-filters.json"]
    return data


def test_setup_failures_are_not_device_observations(inputs):
    for i, (phase, error) in enumerate(
        [("isolation", "ValueError"), ("baseline", "RuntimeError"), ("baseline", "TypeError")], 1
    ):
        data = archived(i)
        result = data["result"]
        assert result["phase"] == phase and result["error"] == error and result["dispatch"] == []
        assert not {"database", "active", "peer_events", "routes"}.intersection(result)
        with pytest.raises(ValueError):
            report.verify(data, inputs)


def test_dual_stack_controls_confirm_permitted_and_rejected_routes(inputs):
    assert peer.INBOUND == guest.REMOTE and peer.OUTBOUND == guest.LOCAL
    report.verify(archived(4), inputs)


@pytest.mark.parametrize(
    ("section", "modify"),
    [
        ("image", lambda trial: trial.update(build="other")),
        ("peer", lambda trial: trial.update(peer_sha256="0" * 64)),
        ("completion", lambda trial: trial["result"].update(peer_error="unexpected-export")),
        ("CONFIG_DB", lambda trial: trial["result"]["database"].pop("PREFIX")),
        ("handler status", lambda trial: trial["result"]["dispatch"][9].__setitem__(2, False)),
        ("handler commands", lambda trial: trial["result"]["dispatch"][9][1].pop()),
        (
            "running configuration",
            lambda trial: trial["result"]["active"].remove("match ip address prefix-list BLOCKED"),
        ),
        (
            "running configuration",
            lambda trial: trial["result"]["active"].remove(
                "neighbor 2001:db8:1::2 route-map TO-PARTNER-V6 out"
            ),
        ),
        ("route-map notes", lambda trial: trial["result"]["notes"].pop()),
        ("peer exchange", lambda trial: trial["result"]["peer_events"].remove("removed")),
        ("BGP routes", lambda trial: trial["result"]["routes"]["advertised"].update({"6": "1111"})),
        ("BGP routes", lambda trial: trial["result"]["routes"]["withdrawn"].update({"4": "1011"})),
        ("BGP routes", lambda trial: trial["result"]["routes"]["removed"].update({"6": "1011"})),
    ],
)
def test_missing_proof_or_route_leak_fails_replay(inputs, section, modify):
    trial = archived(4)
    modify(trial)
    with pytest.raises(ValueError, match=section):
        report.verify(trial, inputs)


def test_original_peer_is_bound_to_the_recorded_source_versions():
    manifest = json.loads((report.ARCHIVE / "trial-4/provenance.json").read_bytes())
    assert run.digest(report.archived_peer(manifest)) == archived(4)["peer_sha256"]
    manifest["runner_sha256"][run.FILES[0]] = "0" * 64
    with pytest.raises(ValueError, match="source differs"):
        report.archived_peer(manifest)
