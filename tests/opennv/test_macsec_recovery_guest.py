from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from lab.vyos.macsec import probe as base
from lab.vyos.macsec_recovery import probe as recovery


def test_guest_entry_is_exact_and_base_member_is_sibling(monkeypatch):
    monkeypatch.setattr(base, "__file__", str(recovery.BASE_PATH))
    with pytest.raises(recovery.RecoveryFailure, match="preflight"):
        recovery._verify_entry(recovery.ENTRY_PATH)
    monkeypatch.setattr(recovery, "__loader__", SimpleNamespace(archive=str(recovery.ENTRY_PATH)))
    recovery._verify_entry(recovery.ENTRY_PATH)
    with pytest.raises(recovery.RecoveryFailure, match="preflight"):
        recovery._verify_entry("/tmp/rosetta.py")
    monkeypatch.setattr(base, "__file__", "/run/rosetta.py/other.py")
    with pytest.raises(recovery.RecoveryFailure, match="preflight"):
        recovery._verify_entry(recovery.ENTRY_PATH)


def test_original_preflight_is_called_without_changing_its_other_checks(monkeypatch):
    original_path = str(recovery.BASE_PATH)
    monkeypatch.setattr(base, "__file__", original_path)
    monkeypatch.setattr(recovery, "_verify_entry", lambda: None)
    observed = []

    def original(runtime):
        observed.append(base.__file__)

    monkeypatch.setattr(base, "_verify_preflight", original)
    recovery._verify_preflight(object())
    assert observed == [str(recovery.ENTRY_PATH)]
    assert base.__file__ == original_path


@pytest.mark.parametrize(
    ("status", "output", "expected", "failure"),
    [
        (0, b"3 packets transmitted, 3 received, 0% packet loss", (3, 3), None),
        (1, b"3 packets transmitted, 0 received, 100% packet loss", (3, 0), None),
        (1, b"3 packets transmitted, 1 received, 67% packet loss", (3, 0), "down_ping"),
        (0, b"3 packets transmitted, 0 received, 100% packet loss", (3, 0), "down_ping"),
        (1, b"bad summary", (3, 0), "down_ping"),
    ],
)
def test_ping_contract_requires_exact_counts_and_exit_status(status, output, expected, failure):
    runtime = SimpleNamespace(
        run=lambda argv, timeout: SimpleNamespace(returncode=status, stdout=output)
    )
    if failure:
        with pytest.raises(recovery.RecoveryFailure, match=failure):
            recovery._ping(runtime, expected, failure)
    else:
        assert recovery._ping(runtime, expected, "baseline_ping") == expected


def test_parent_state_is_verified_only_inside_peer_namespace():
    commands = []
    state = {"up": True}

    def run(argv, **kwargs):
        commands.append(argv)
        if argv[:4] == ["ip", "-n", base.PEER_NS, "link"] and argv[4] == "set":
            state["up"] = argv[-1] == "up"
            return SimpleNamespace(returncode=0, stdout=b"")
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps(
                [{"ifname": "eth1", "flags": ["UP"] if state["up"] else ["BROADCAST"]}]
            ).encode(),
        )

    runtime = SimpleNamespace(run=run)
    recovery._set_parent(runtime, "down", "peer_down")
    assert not recovery._parent_is_up(runtime)
    recovery._set_parent(runtime, "up", "peer_restore")
    assert recovery._parent_is_up(runtime)
    assert all("-n" in command and base.PEER_NS in command for command in commands)
    assert all(base.PEER_UNDERLAY in command for command in commands)
    assert [command[-1] for command in commands if "set" in command] == ["down", "up"]


def test_counter_deltas_reject_nonpositive_and_small_receive_values():
    assert recovery._valid_deltas((3, 252, 3, 252))
    assert not recovery._valid_deltas((3, 251, 3, 252))
    assert not recovery._valid_deltas((2, 252, 3, 252))
    assert not recovery._valid_deltas((3, 252, 3, 252, 1))
    assert not recovery._valid_deltas((True, 252, 3, 252))


def test_exited_peer_restarts_with_existing_private_config_and_owned_link():
    old_process = SimpleNamespace(poll=lambda: 0)
    new_process = SimpleNamespace(poll=lambda: None)
    commands = []
    outputs = iter(
        [
            json.dumps([{"ifname": "macsec7", "linkinfo": {"info_kind": "macsec"}}]).encode(),
            b"",
            json.dumps([{"ifname": "macsec8", "linkinfo": {"info_kind": "macsec"}}]).encode(),
            json.dumps([{"ifname": "macsec8", "addr_info": [{"local": "192.0.2.2"}]}]).encode(),
            b"",
        ]
    )

    def run(argv, **kwargs):
        commands.append(argv)
        return SimpleNamespace(returncode=0, stdout=next(outputs))

    runtime = SimpleNamespace(run=run, start=lambda argv: (commands.append(argv), new_process)[1])
    processes = [old_process]
    assert recovery._restart_peer_if_exited(runtime, processes, "macsec7") == "macsec8"
    assert processes == [old_process, new_process]
    assert any(command[-3:] == ["del", "dev", "macsec7"] for command in commands)
    assert any("wpa_supplicant" in command for command in commands)
    assert all("-n" not in command or base.PEER_NS in command for command in commands)


def test_recovery_marker_is_fixed_and_contains_only_bounded_numbers():
    values = (3, 252, 4, 300, 3, 252, 4, 300)
    assert recovery.marker("PASS", values) == (
        "ROSETTA_MACSEC_RECOVERY PASS 3 3 3 0 3 3 3 252 4 300 3 252 4 300"
    )
    assert recovery.marker("FAIL", "down_ping") == "ROSETTA_MACSEC_RECOVERY FAIL down_ping"
    assert recovery.marker("FAIL", "raw-key-value") == "ROSETTA_MACSEC_RECOVERY FAIL internal"
    assert recovery.marker("PASS", (0,) * 8) == "ROSETTA_MACSEC_RECOVERY FAIL internal"
    assert recovery.marker("PASS", (1, 251, 3, 252, 3, 252, 4, 300)) == (
        "ROSETTA_MACSEC_RECOVERY FAIL internal"
    )


def _stat(tx: int, rx: int) -> base.Counters:
    return base.Counters(tx_encrypted=tx, rx_decrypted=rx)


def _mock_lifecycle(monkeypatch, *, down_failure: bool = False):
    events = []
    parent = {"up": True}
    monkeypatch.setattr(recovery, "_verify_preflight", lambda runtime: events.append("preflight"))
    monkeypatch.setattr(base, "_setup_peer", lambda *args: "macsec1")
    monkeypatch.setattr(base, "_config_vyos", lambda *args: None)
    monkeypatch.setattr(base, "_wait_for_mka", lambda *args: None)
    monkeypatch.setattr(base, "_warm_path", lambda *args: None)
    counts = iter(
        [
            _stat(0, 0),
            _stat(0, 0),
            _stat(4, 300),
            _stat(4, 300),
            _stat(4, 300),
            _stat(4, 300),
            _stat(8, 600),
            _stat(8, 600),
        ]
    )
    monkeypatch.setattr(base, "_macsec_stats", lambda *args: ("", next(counts)))

    def set_parent(runtime, state, reason):
        events.append(state)
        parent["up"] = state == "up"

    monkeypatch.setattr(recovery, "_set_parent", set_parent)
    monkeypatch.setattr(recovery, "_parent_is_up", lambda runtime: parent["up"])
    monkeypatch.setattr(recovery, "_restart_peer_if_exited", lambda *args: "macsec1")
    monkeypatch.setattr(base, "_cleanup", lambda *args: events.append("cleanup") or True)

    ping_round = iter(["baseline_ping", "down_ping", "restore_ping"])

    def ping(runtime, expected, reason):
        observed = next(ping_round)
        assert observed == reason
        events.append((reason, expected))
        if down_failure and reason == "down_ping":
            raise recovery.RecoveryFailure(reason)
        return expected

    monkeypatch.setattr(recovery, "_ping", ping)
    runtime = SimpleNamespace(run=lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout=b""))
    monkeypatch.setattr(base.secrets, "token_bytes", lambda size: b"x" * size)
    return runtime, events


def test_probe_runs_baseline_outage_and_recovery_in_order(monkeypatch):
    runtime, events = _mock_lifecycle(monkeypatch)
    status, details = recovery.probe(runtime)
    assert status == "PASS"
    assert details == (4, 300, 4, 300, 4, 300, 4, 300)
    assert events == [
        "preflight",
        ("baseline_ping", (3, 3)),
        "down",
        ("down_ping", (3, 0)),
        "up",
        ("restore_ping", (3, 3)),
        "cleanup",
    ]


def test_probe_attempts_restore_and_cleanup_after_outage_check_failure(monkeypatch):
    runtime, events = _mock_lifecycle(monkeypatch, down_failure=True)
    status, reason = recovery.probe(runtime)
    assert (status, reason) == ("FAIL", "down_ping")
    assert events == [
        "preflight",
        ("baseline_ping", (3, 3)),
        "down",
        ("down_ping", (3, 0)),
        "up",
        "cleanup",
    ]


def test_wrong_interface_never_counts_as_down():
    runtime = SimpleNamespace(
        run=lambda *_args, **_kwargs: SimpleNamespace(
            returncode=0, stdout=b'[{"ifname":"eth0","flags":[]}]'
        )
    )
    with pytest.raises(recovery.RecoveryFailure, match="down_state"):
        recovery._parent_is_up(runtime)


def test_down_link_bounds_transmissions_independently_of_missing_responses():
    def run(argv, timeout):
        assert "-w" not in argv
        assert argv[argv.index("-c") + 1] == "3"
        assert argv[argv.index("-W") + 1] == "1"
        assert timeout == recovery.PING_TIMEOUT_SECONDS == 8
        return SimpleNamespace(
            returncode=1, stdout=b"3 packets transmitted, 0 received, 100% packet loss"
        )

    assert recovery._ping(SimpleNamespace(run=run), (3, 0), "down_ping") == (3, 0)
