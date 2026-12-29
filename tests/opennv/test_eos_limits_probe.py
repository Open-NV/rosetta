"""Offline checks for the isolated maximum-routes peer, without guest or host networking."""

import socket
from types import SimpleNamespace

import pytest

from lab.eos.limits import invoke as lab
from lab.eos.limits import worker
from lab.eos.peer import peer_worker as codec
from lab.eos.peer.invoke import CheckError

P = worker.PREFIXES
HEADER = "BGP routing table information for VRF default\n"
LOCAL = "* > 198.51.100.0/24 - - - - 0 ?\n"


def table(prefixes):
    return HEADER + LOCAL + "".join(f"* > {p} 192.0.2.102 0 - 100 0 64513 i\n" for p in prefixes)


@pytest.mark.parametrize("mode", lab.MODES)
def test_readback_and_mode_are_exact(mode):
    block = f"""router bgp 64512
   router-id 192.0.2.101
   neighbor 192.0.2.102 remote-as 64513
   {lab.limit_line(mode)}
   address-family ipv4
      neighbor 192.0.2.102 activate
      network 198.51.100.0/24
"""
    assert lab.scoped_bgp("! header\n" + block + "!\nend\n", mode) == block
    for bad in (
        block.replace("64513", "64514"),
        block.replace("ipv4", "ipv6"),
        block.replace("   address-family ipv4\n", ""),
        block.replace("   neighbor", "      neighbor", 1),
        block.replace("network ", "network vrf GREEN "),
        block.replace(lab.limit_line(mode), "  " + lab.limit_line(mode)),
        block.replace("maximum-routes", "maximum-prefix"),
        block + block,
        block + "router bgp 64514\n",
        block + "   neighbor 192.0.2.102 shutdown\n",
    ):
        with pytest.raises(CheckError):
            lab.scoped_bgp(bad, mode)


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "Invalid input\n" + table(P),
        LOCAL,
        HEADER,
        table(P) + LOCAL,
        table(P).replace("default", "default2"),
        table(P) + HEADER.replace("default", "BLUE"),
        table(P).replace("192.0.2.102", "192.0.2.101"),
        table(P).replace("64513 i", "64514 i"),
        table(P).replace("* > 203", " * 203"),
        table(P).replace("* > 203", "invalid *> 203"),
        table(P).replace("0/26", "0/25"),
        table((*P, P[1])),
        table(P) + "203.0.113.1\n",
    ],
)
def test_invalid_readbacks_are_not_withdrawals(bad):
    with pytest.raises(CheckError):
        lab.selected(bad)


@pytest.mark.parametrize(
    "mode,signal,size,matched",
    [
        ("limit-hard", "maximum_cease", 0, True),
        ("limit-hard", "generic_cease", 0, False),
        ("limit-count", "maximum_cease", 0, True),
        ("limit-percent", "maximum_cease", 0, True),
        ("limit-combined", "no_cease_in_window", 3, True),
        ("limit-combined", "no_cease_in_window", 4, False),
        ("limit-warning", "no_cease_in_window", 3, True),
        ("limit-warning", "no_cease_in_window", 4, False),
        ("limit-warning", "maximum_cease", 0, False),
        ("limit-unlimited", "no_cease_in_window", 4, True),
        ("limit-unlimited", "no_cease_in_window", 3, False),
    ],
)
def test_probe_requires_complete_sequence(monkeypatch, mode, signal, size, matched):
    monkeypatch.setattr(lab.time, "sleep", lambda _: None)
    states = [(), P[:1], P[:2], P[:3], P[:3], P[:size]]
    events = ["peer_listener_ready", "bgp_established", "control_prefix"]
    commands = [name for name, _ in worker.STEPS]
    events.extend([*commands, signal])
    if size:
        recovery = ["remove_one", "drain", "retry", "empty"]
        states.extend([(P[0], *P[2:size]), (), P[3:], ()])
        events.extend(recovery)
        commands.extend([*recovery, "finish"])
    events.append("completed")
    sent = []
    rows = [table(state) for state in states for _ in range(2)]
    reader = SimpleNamespace(line=lambda timeout: "EVENT " + events.pop(0))
    result = {}
    assert lab.observe(mode, lambda: rows.pop(0), reader, sent.append, result) is matched
    assert sent == commands and not events and not rows
    assert result["signal"] == signal
    assert result["selected"]["repeat"] == list(P[:3])
    assert result["selected"]["excess"] == list(P[:size])


def test_late_or_unexpected_events_do_not_count():
    with pytest.raises(CheckError):
        lab.observe("limit-hard", None, SimpleNamespace(line=lambda _: "EVENT excess"), None, {})


@pytest.mark.parametrize(
    "notification,signal",
    [
        (b"\x06\x01", "maximum_cease"),
        (b"\x06\x00", "generic_cease"),
        (b"\x06", None),
        (b"\x06\x03", None),
        (b"\x03\x01", None),
    ],
)
def test_observe_actual_bgp_message_framing(notification, signal):
    source, destination = socket.socketpair()
    with source, destination:
        source.sendall(codec.encode_message(4) + codec.encode_message(3, notification))
        if signal:
            assert worker.overflow(codec, destination, {}) == signal
        else:
            with pytest.raises(codec.BgpError):
                worker.overflow(codec, destination, {})


def test_guest_uses_one_session_and_a_duplicate_update(monkeypatch):
    source, destination = socket.socketpair()
    with source, destination:
        source.settimeout(2)
        destination.settimeout(2)
        events = []
        commands = []
        monkeypatch.setattr(codec, "connect_peer", lambda: destination)
        monkeypatch.setattr(codec, "event", events.append)
        monkeypatch.setattr(codec, "wait_control", lambda conn, label, *_: commands.append(label))
        source.sendall(
            codec.make_open(64512, "192.0.2.101")
            + codec.encode_message(4)
            + codec.make_update(codec.EOS_PREFIX, 64512, "192.0.2.101")
            + codec.encode_message(3, b"\x06\x01")
        )
        worker.exercise(codec)
        assert codec.recv_message(source)[0] == 1
        assert codec.recv_message(source) == (4, b"")
        assert commands == ["one", "two", "three", "repeat", "excess"]
        assert events == [
            "bgp_established",
            "control_prefix",
            *commands,
            "maximum_cease",
            "completed",
        ]
        for index in (0, 1, 2, 2, 3):
            kind, payload = codec.recv_message(source)
            assert kind == 2 and codec.parse_update(payload) == ([], [P[index]])
        assert source.recv(1) == b""
    compile(lab.worker_source(), "<isolated peer>", "exec")


def test_check_namespace_before_configuring(monkeypatch, tmp_path):
    order = []
    monkeypatch.setattr(lab, "prepare", lambda cid: order.append("create"))
    monkeypatch.setattr(lab.peer, "verify_container", lambda cid: order.append("inspect"))

    def abort(cid, root, mode):
        order.append("configure")
        raise CheckError("stop before starting peer")

    monkeypatch.setattr(lab, "configure", abort)
    with pytest.raises(CheckError, match="stop before starting peer"):
        lab.run("id", tmp_path, "limit-hard")
    assert order == ["create", "inspect", "configure"]
    with pytest.raises(CheckError, match="new limits capture"):
        lab.run("id", tmp_path, "limit-hard")
    assert order == ["create", "inspect", "configure"]


def test_reject_failed_namespace_before_configuring(monkeypatch, tmp_path):
    def fail(cid):
        raise CheckError("unverified guest")

    monkeypatch.setattr(lab, "prepare", lambda cid: None)
    monkeypatch.setattr(lab.peer, "verify_container", fail)
    monkeypatch.setattr(lab, "configure", lambda *_: pytest.fail("must not issue configuration"))
    with pytest.raises(CheckError, match="unverified guest"):
        lab.run("id", tmp_path, "limit-count")


def test_log_samples_keep_only_pinned_peer_limit_codes():
    message = "%BGP-4-MAXROUTESLIMIT: Peer 192.0.2.102 exceeded configured route count\n"
    output = (
        message * 2
        + message.replace(".102", ".1021")
        + message.replace(".102", ".103")
        + message.replace("%BGP", "%OTHER")
        + "%BGP-4-ADJCHANGE: peer 192.0.2.102 up\n"
        + "%BGP-4-RECEIVED: neighbor 192.0.2.102 exceeds threshold\n"
        + "unrelated private output\n"
    )
    assert lab.peer_log_counts(output) == {"BGP-4-MAXROUTESLIMIT": 2, "BGP-4-RECEIVED": 1}


def test_isolated_cli_campaign_uses_unique_peer_scopes_and_units():
    from lab.eos.campaign.run import filter_readback, get_case_set, initial_config_conflict

    _, cases, markers = get_case_set("eos-prefix-limits-v1")
    assert len(cases) == 12
    assert initial_config_conflict("router bgp 64511\n", markers)
    seen = set()
    config = "router bgp 64512\n"
    for case in cases:
        commands = [s["command"] for s in case["steps"]]
        assert commands[:2] == ["configure", "router bgp 64512"]
        peer = commands[2].split()[1]
        assert peer not in seen
        seen.add(peer)
        assert commands[3].startswith("neighbor " + peer + " maximum-routes ")
        assert case["expected"] == [commands[1], "   " + commands[2], "   " + commands[3]]
        config += "\n".join(case["expected"][1:]) + "\n"
    for case in cases:
        expected = case["expected"]
        match, missing = filter_readback(config, expected)
        assert not missing and match == expected
        changed = config.replace(expected[-1] + "\n", "")
        assert filter_readback(changed, expected)[1] == [expected[-1]]
