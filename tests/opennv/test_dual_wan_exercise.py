"""Deterministic simulated Ethernet coverage for dual WAN failover."""

import pytest

from lab.c8000v import dual_wan_peer as peer


def _exercise(monkeypatch):
    capture = b"simulated dual-WAN readback"
    report = peer.initial(capture)
    calls = []
    carriers = []
    answers = iter(
        (
            "before up 198.51.100.10 1",
            "failed down 203.0.113.10 200",
            "restored up 198.51.100.10 1",
        )
    )

    def receive(_links, _seconds, confirmed=None):
        if confirmed is not None:
            confirmed.update(peer.stage(len(report["phases"]))["neighbors"])
        return None

    def probe(_links, number, session, kind):
        calls.append((number, session, kind))
        if number == 0:
            side, address, port, reply = peer.PRIMARY, peer.ROUTER[peer.PRIMARY], 41000, True
        elif number == 1 and kind == "new":
            side, address, port, reply = peer.BACKUP, peer.ROUTER[peer.BACKUP], 41001, True
        elif number == 1 and kind == "existing":
            side, address, port, reply = None, None, None, False
        elif number == 1:
            side, address, port, reply = peer.BACKUP, peer.ROUTER[peer.BACKUP], 41001, True
        elif kind == "existing" and session == 1:
            side, address, port, reply = peer.BACKUP, peer.ROUTER[peer.BACKUP], 41001, True
        elif kind == "existing":
            side, address, port, reply = peer.PRIMARY, peer.ROUTER[peer.PRIMARY], 41000, True
        else:
            side, address, port, reply = peer.PRIMARY, peer.ROUTER[peer.PRIMARY], 41002, True
        return peer.outcome(number, session, kind, side, address, port, reply)

    monkeypatch.setattr(peer, "receive", receive)
    monkeypatch.setattr(peer, "probe", probe)
    monkeypatch.setattr(peer, "send", lambda *_: None)
    monkeypatch.setattr(peer, "carrier", carriers.append)
    monkeypatch.setattr("builtins.input", lambda: next(answers))
    peer.exercise([object(), object(), object()], report)
    assert next(answers, None) is None
    assert carriers == ["down", "up"]
    assert calls == [
        (0, 0, "new"),
        (0, 0, "control"),
        (1, 1, "new"),
        (1, 0, "existing"),
        (1, 1, "control"),
        (2, 2, "new"),
        (2, 1, "existing"),
        (2, 0, "existing"),
        (2, 2, "control"),
    ]
    assert report["complete"]
    return report, capture


def test_exercise_and_replay_cover_failover_restore_and_backup_owned_session(monkeypatch):
    report, capture = _exercise(monkeypatch)
    restored_existing_backup = report["phases"][2]["exchanges"][1]
    assert restored_existing_backup["session"] == 1
    assert restored_existing_backup["address"] == peer.ROUTER[peer.BACKUP]
    assert restored_existing_backup["result"] == "returned"
    assert peer.replay(peer.edge.encode(report), capture)["complete"]


def test_replay_rejects_control_mapping_change_and_bad_phase_controls(monkeypatch):
    report, capture = _exercise(monkeypatch)
    changed = {
        **report,
        "phases": [
            dict(stage, exchanges=[dict(row) for row in stage["exchanges"]])
            for stage in report["phases"]
        ],
    }
    changed["phases"][2]["exchanges"][-1]["port"] += 1
    with pytest.raises(ValueError, match="new translation changed during control"):
        peer.replay(peer.edge.encode(changed), capture)

    for confirmation in ("before down 198.51.100.10 1", "before up 203.0.113.10 1"):
        monkeypatch.setattr("builtins.input", lambda value=confirmation: value)
        with pytest.raises(ValueError, match="unconfirmed carrier or route"):
            peer.exercise([object(), object(), object()], peer.initial(capture))


@pytest.mark.parametrize("fault", ["stale", "mac", "tag", "port", "failed-link"])
def test_probe_rejects_misdirected_or_failed_wan_delivery(monkeypatch, fault):
    links = [object(), object(), object()]
    sends = []
    public_port = 42001
    side = peer.PRIMARY if fault == "failed-link" else peer.BACKUP
    name = "failed-new"
    response = peer.frame(
        side,
        1,
        "before-new" if fault == "stale" else name,
        False,
        public_port,
        routed=True,
    )
    if fault == "mac":
        response = bytes([response[0] ^ 1]) + response[1:]
    elif fault == "tag":
        response = response[:12] + b"\x81\x00" + response[14:]
    elif fault == "port":
        response = response[:34] + (public_port + 1).to_bytes(2, "big") + response[36:]
    received = iter(((side, response),))

    def fake_receive(_links, _seconds):
        return next(received, None)

    def fake_send(link, data):
        sends.append((links.index(link), data))

    monkeypatch.setattr(peer, "receive", fake_receive)
    monkeypatch.setattr(peer, "send", fake_send)
    if fault == "failed-link":
        response = peer.frame(peer.PRIMARY, 1, name, False, public_port, routed=True)
        received = iter(((peer.PRIMARY, response),))
        with pytest.raises(ValueError, match="invalid port or forwarding over failed link"):
            peer.probe(links, 1, 1, "new")
    else:
        message = "invalid routed datagram" if fault in ("tag", "port") else "wrong forward packet"
        with pytest.raises(ValueError, match=message):
            peer.probe(links, 1, 1, "new")
    assert sends[0][0] == peer.LAN


def test_probe_rejects_wrong_return_link(monkeypatch):
    links = [object(), object(), object()]
    port = 42002
    request = peer.frame(peer.BACKUP, 1, "failed-new", False, port, routed=True)
    wrong_return = peer.frame(peer.BACKUP, 1, "failed-new", True, port, routed=True)
    returned = iter(((peer.BACKUP, request), (peer.BACKUP, wrong_return)))
    monkeypatch.setattr(peer, "receive", lambda *_: next(returned, None))
    monkeypatch.setattr(peer, "send", lambda *_: None)
    with pytest.raises(ValueError, match="wrong reply link"):
        peer.probe(links, 1, 1, "new")
