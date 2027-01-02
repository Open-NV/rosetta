"""Keep CLI acceptance, repeated readback and offline checks separate."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.c8000v import replay_nat_subnets as lab

BASE = Path(__file__).parents[2]
LAB = lab.PLAN.parent


def test_network_plan_is_pinned_and_first_rule_matches_the_flow_example():
    assert lab.SHA256 in (LAB / "run-container.sh").read_text()
    assert (
        lab.plan()[0][3]
        == (BASE / "examples/ios-partner-subnet-nat.cfg").read_text().splitlines()[-1]
    )
    for path in (
        "run.sh",
        "run-container.sh",
        "run-c8000v.exp",
        "run-c8000v-routing.exp",
        "Dockerfile",
    ):
        assert "nat-subnets" in (LAB / path).read_text()


def test_c8000v_trial_keeps_failed_command_separate_from_three_stable_rules():
    trial = BASE / "fixtures/captures/iosxe/c8000v-nat-subnets/trial-1"
    data = (trial / "projection.psv").read_bytes()
    metadata = json.loads((trial / "provenance.json").read_bytes())
    assert hashlib.sha256(data).hexdigest() == metadata["projection_sha256"]
    assert metadata["source_sha256"]["lab/c8000v/nat-subnets.psv"] == lab.SHA256
    assert metadata["configured_resources"]["network"] == "none"
    assert not metadata["traffic_tested"] and not metadata["startup_persistence_tested"]
    assert metadata["missing_by_scan"] == [["compact"]] * 5
    assert lab.replay(data) == metadata["observations"] == lab.EXPECTED
    assert lab.EXPECTED["compact"] == "rejected"
    assert list(lab.EXPECTED.values()).count("input") == 3


def capture():
    return "".join(f"{key}|accepted|absent|input|input\n" for key, *_ in lab.plan()).encode("ascii")


def test_replay_distinguishes_rejection_missing_commands_and_an_unstable_read():
    data = (
        b"network|accepted|absent|input|input\n"
        b"compact|rejected|absent|absent|absent\n"
        b"extendable|accepted|absent|input|absent\n"
        b"stateless|accepted|absent|absent|absent\n"
    )
    assert lab.replay(data) == {
        "network": "input",
        "compact": "rejected",
        "extendable": "unstable",
        "stateless": "unobserved",
    }
    with pytest.raises(ValueError, match="Compact syntax"):
        lab.replay(capture())


@pytest.mark.parametrize(
    "corrupt",
    [
        capture()[:-1],
        capture().replace(b"absent", b"input"),
        capture().replace(b"network", b"compact"),
        capture().replace(b"input", b"injected"),
        capture() + b"unexpected\n",
    ],
)
def test_replay_rejects_incomplete_or_untrusted_capture(corrupt):
    with pytest.raises(ValueError):
        lab.replay(corrupt)
