"""Offline checks for the fixed VyOS BGP prefix-limit peer."""

import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))

from lab.eos.ipv6 import peer_worker as v6  # noqa: E402
from lab.eos.peer import peer_worker as v4  # noqa: E402
from lab.vyos.bgp_limits import peer  # noqa: E402
from lab.vyos.bgp_transit import peer as transit  # noqa: E402


def test_at_limit_and_repeat_send_only_first_route_per_family():
    ipv4, ipv6 = Mock(), Mock()
    sessions = {4: ipv4, 6: ipv6}

    peer._send_first_pair(sessions)
    peer._send_first_pair(sessions)

    assert [call.args[0] for call in ipv4.sendall.call_args_list] == [
        v4.make_update(transit.INBOUND[4][0]),
        v4.make_update(transit.INBOUND[4][0]),
    ]
    assert [call.args[0] for call in ipv6.sendall.call_args_list] == [
        v6.ipv6_update((transit.INBOUND[6][0],)),
        v6.ipv6_update((transit.INBOUND[6][0],)),
    ]


@pytest.mark.parametrize("version", [4, 6])
def test_over_sends_only_second_prefix_for_selected_family(version):
    ipv4, ipv6 = Mock(), Mock()
    peer._send_over({4: ipv4, 6: ipv6}, version)

    if version == 4:
        ipv4.sendall.assert_called_once_with(v4.make_update(transit.INBOUND[4][1]))
        ipv6.sendall.assert_not_called()
    else:
        ipv6.sendall.assert_called_once_with(v6.ipv6_update((transit.INBOUND[6][1],)))
        ipv4.sendall.assert_not_called()


def test_wait_notification_reports_actual_code_and_subcode_and_keeps_sibling_alive(monkeypatch):
    ipv4, ipv6 = Mock(), Mock()
    notification = (3, bytes((6, 1)))
    messages = {ipv4: notification}
    monkeypatch.setattr(peer.select, "select", lambda readers, _w, _x, _t: ([ipv4], [], []))
    monkeypatch.setattr(v4, "recv_message", lambda sock: messages[sock])

    assert peer.wait_notification({4: ipv4, 6: ipv6}, 4, timeout=1) == (6, 1)
    ipv6.sendall.assert_not_called()


def test_wait_notification_rejects_notification_on_sibling(monkeypatch):
    ipv4, ipv6 = Mock(), Mock()
    monkeypatch.setattr(peer.select, "select", lambda readers, _w, _x, _t: ([ipv6], [], []))
    monkeypatch.setattr(v4, "recv_message", lambda _sock: (3, b"\x06\x01"))

    with pytest.raises(peer.Failure, match="sibling-notification"):
        peer.wait_notification({4: ipv4, 6: ipv6}, 4, timeout=1)


def test_over_command_prints_command_and_actual_notification_code_subcode(monkeypatch, capsys):
    ipv4, ipv6 = Mock(), Mock()
    commands = iter(("at-limit\n", "over4\n", "finish\n"))
    stdin = Mock()
    stdin.readline.side_effect = lambda: next(commands)
    monkeypatch.setattr(peer.sys, "stdin", stdin)
    monkeypatch.setattr(peer.select, "select", lambda readers, _w, _x, _t: ([stdin], [], []))
    monkeypatch.setattr(peer, "wait_notification", lambda _sessions, _version: (9, 7))

    peer.serve({4: ipv4, 6: ipv6})

    assert capsys.readouterr().out.splitlines() == ["at-limit", "over4-9-7", "finish"]


def test_empty_eor_and_keepalive_are_accepted_but_routes_are_rejected(monkeypatch):
    sock = Mock()
    messages = iter(
        ((4, b""), (2, b"\x00\x00\x00\x00"), (2, v4.make_update(transit.INBOUND[4][0])[19:]))
    )
    monkeypatch.setattr(v4, "recv_message", lambda _sock: next(messages))

    peer._receive_active(4, sock)
    peer._receive_active(4, sock)
    with pytest.raises(peer.Failure, match="session-message"):
        peer._receive_active(4, sock)
