"""Replay synthetic WAN ACL readback and three-phase packet evidence."""

import hashlib

import pytest

from lab.c8000v import edge_peer as edge
from lab.c8000v import vrf_mixed_peer as peer
from lab.c8000v.replay import INPUT, OUTPUT
from lab.c8000v.replay_vrf_filter import SOURCE, verify
from opennv_rosetta import ConfigError

PORTS = [5062, 5063]
LINES = SOURCE.read_text().splitlines()
HEADER = "\n".join(
    [
        INPUT,
        "configure terminal",
        LINES[0],
        "no logging console",
        *("exit" if line == "!" else line.strip() for line in LINES[1:]),
        "end",
        "terminal length 0",
        OUTPUT,
        "",
    ]
)
BODY = "\n".join(line for line in LINES if line not in {"!", " no shutdown"}) + "\n"
CAPTURE = (HEADER + BODY).encode()


def report(capture=CAPTURE, ports=PORTS):
    return peer.expected_filter(list(ports), capture)


def encoded(capture=CAPTURE, ports=PORTS):
    return edge.encode(report(capture, ports))


def test_filtered_cli_and_three_phase_report_replay():
    assert verify(CAPTURE, encoded()) == BODY
    replayed = peer.replay_filter(encoded(), CAPTURE)
    assert [row["phase"] for row in replayed["phases"]] == ["before", "removed", "restored"]
    assert [row["outbound_acl"] for row in replayed["phases"]] == [True, False, True]


@pytest.mark.parametrize("change", ["wrong-acl", "wrong-binding", "duplicate-setting"])
def test_changed_cli_is_rejected_even_with_rebound_packet_report(change):
    changed = CAPTURE
    if change == "wrong-acl":
        changed = changed.replace(
            b"ip access-group WAN-EGRESS out", b"ip access-group OUTBOUND out", 1
        )
    elif change == "wrong-binding":
        changed = changed.replace(b"interface GigabitEthernet2", b"interface GigabitEthernet1", 1)
    else:
        changed += b"\nip access-group WAN-EGRESS out\n"
    with pytest.raises(ConfigError):
        verify(changed, encoded(changed))


@pytest.mark.parametrize(
    "fault",
    [
        "order",
        "missing",
        "wrong-port",
        "swapped-controls",
        "duplicate-marker",
        "cross-round-digest",
    ],
)
def test_inconsistent_phase_evidence_is_rejected(fault):
    data = report()
    if fault == "order":
        data["phases"][0], data["phases"][1] = data["phases"][1], data["phases"][0]
    elif fault == "missing":
        data["phases"].pop(1)
    elif fault == "wrong-port":
        data["phases"][0]["packets"]["ports"][0] += 1
    elif fault == "swapped-controls":
        data["phases"][0]["packets"]["controls"] = ["untranslated", "silent"]
    elif fault == "duplicate-marker":
        data["phases"][1]["packets"]["observed"].append(data["phases"][1]["packets"]["observed"][0])
    else:
        data["phases"][1]["packets"]["observed"][0] = data["phases"][2]["packets"]["observed"][0]
    with pytest.raises(ValueError):
        peer.replay_filter(edge.encode(data), CAPTURE)


def test_report_is_bound_to_capture_and_valid_port_pair():
    raw = encoded()
    changed = CAPTURE.replace(b"198.51.100.1", b"198.51.100.9", 1)
    with pytest.raises(ValueError):
        peer.replay_filter(raw, changed)
    with pytest.raises(ValueError):
        peer.expected_filter([5062, 5062], CAPTURE)
    assert (
        report()["phases"][0]["packets"]["readback_sha256"] == hashlib.sha256(CAPTURE).hexdigest()
    )


@pytest.mark.parametrize(
    "capture,raw", [(b"", b"{}"), (b"x" * 4097, b"{}"), (CAPTURE, b"x" * 16385)]
)
def test_replay_rejects_invalid_capture_lengths(capture, raw):
    with pytest.raises(ValueError):
        peer.replay_filter(raw, capture)


def test_filter_exercise_accepts_only_the_expected_console_handshake(monkeypatch):
    inputs = iter(["before 1", "removed 0", "restored 1"])
    monkeypatch.setattr("builtins.input", lambda: next(inputs))

    def fake_exercise(links, packets, *, phase):
        controls = ["silent", "silent"] if phase != "removed" else ["untranslated", "untranslated"]
        packets.update(peer.expected(PORTS, controls, CAPTURE, phase=phase))

    monkeypatch.setattr(peer, "exercise", fake_exercise)
    result = peer.filter_initial()
    peer.filter_exercise([], result, CAPTURE)
    assert peer.replay_filter(edge.encode(result), CAPTURE)["complete"]

    monkeypatch.setattr("builtins.input", lambda: "before 0")
    with pytest.raises(ValueError, match="Unexpected interface state"):
        peer.filter_exercise([], peer.filter_initial(), CAPTURE)
