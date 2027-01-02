"""Offline schema and ordering checks for edge NAT traffic evidence."""

from copy import deepcopy

import pytest

from lab.c8000v.edge_peer import expected_digests, verify

DIGEST = "d" * 64
STEPS = [
    "client-a",
    "client-b",
    "reply-b",
    "reply-a",
    "udp-in",
    "udp-out",
    "tcp-syn",
    "tcp-syn-ack",
    "tcp-ack",
    "tcp-data",
    "tcp-response",
    "tcp-final-ack",
    "udp-control",
    "udp-after-control",
]


def report():
    return {
        "schema": "opennv-c8000v-nat-v1",
        "readback_sha256": DIGEST,
        "ports": [45000, 1025],
        "steps": STEPS.copy(),
        "observed": expected_digests([45000, 1025]),
        "unexpected": 0,
    }


def test_complete_report_is_accepted_and_bound_to_readback():
    assert verify(report()) is None
    assert verify(report(), DIGEST) is None


@pytest.mark.parametrize(
    "mutate",
    [
        lambda r: r.update(steps=r["steps"][:-1]),
        lambda r: r.update(steps=r["steps"] + ["extra"]),
        lambda r: r["steps"].__setitem__(1, "client-a"),
        lambda r: r["steps"].__setitem__(2, "reply-a"),
        lambda r: r.update(ports=[45000, 45000]),
        lambda r: r.update(ports=[45000, 8443]),
        lambda r: r.update(ports=[0, 1025]),
        lambda r: r.update(ports=[65536, 1025]),
        lambda r: r.update(ports=[True, 1025]),
        lambda r: r.update(unexpected=1),
        lambda r: r.update(unexpected=False),
        lambda r: r.update(extra="not allowed"),
        lambda r: r.pop("schema"),
        lambda r: r.update(readback_sha256="A" * 64),
        lambda r: r.update(readback_sha256="a" * 63),
        lambda r: r["observed"].__setitem__(0, "0" * 64),
        lambda r: r.update(observed=r["observed"][:-1]),
        lambda r: r.update(observed=r["observed"] + ["0" * 64]),
        lambda r: r.update(observed=[*r["observed"][:4], "0" * 64, *r["observed"][5:]]),
    ],
)
def test_invalid_reports_are_rejected(mutate):
    candidate = report()
    mutate(candidate)
    with pytest.raises(ValueError):
        verify(candidate)


def test_expected_digest_rejects_report_from_another_readback():
    with pytest.raises(ValueError):
        verify(report(), "b" * 64)


def test_report_is_not_modified_by_verification():
    candidate = report()
    original = deepcopy(candidate)
    verify(candidate)
    assert candidate == original
