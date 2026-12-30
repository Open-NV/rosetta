"""Deterministic offline tests for the EOS passive peer worker protocol."""

from __future__ import annotations

import io
import struct

import pytest

from lab.eos.isis.passive import worker


def eos_hello(state: int) -> bytes:
    fields = worker.tlv(1, b"\x03\x49\x00\x01")
    fields += worker.tlv(129, b"\xcc") + worker.tlv(132, worker.EOS_ADDRESS)
    fields += worker.tlv(240, struct.pack("!BI6sI", state, 102, worker.LOCAL, worker.CIRCUIT))
    while len(fields) < 1477:
        fields += worker.tlv(8, bytes(min(255, 1475 - len(fields))))
    pdu = worker.HEADER + struct.pack("!B6sHHB", 2, worker.EOS, worker.HOLD, 1497, 101) + fields
    return worker.ALL_IS + worker.LOCAL + struct.pack("!H", 1500) + worker.LLC + pdu


class FakeInput:
    def __init__(self, commands: list[str], sock: FakeSocket, *, down_after_arm: bool = False):
        self.commands = commands
        self.sock = sock
        self.down_after_arm = down_after_arm

    def readline(self) -> str:
        command = self.commands.pop(0)
        if command == "MEASURE":
            self.measure_start_sent = len(self.sock.sent)
        if command == "ARM" and self.down_after_arm:
            self.sock.rx.append(eos_hello(1))
        return command + "\n"


class FakeSocket:
    def __init__(self):
        self.rx: list[bytes] = [eos_hello(2), eos_hello(0)]
        self.sent: list[bytes] = []

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def bind(self, _address):
        return None

    def getsockname(self):
        return ("labdata0", 0, 0, 0, b"\x02\x00\x00\x00\x00\x01")

    def recv(self, _size):
        return self.rx.pop(0)

    def send(self, frame):
        self.sent.append(frame)
        return len(frame)


def install_fakes(
    monkeypatch,
    *,
    commands: list[str],
    down_after_arm: bool = False,
    early_reset: bool = False,
):
    sock = FakeSocket()
    stdin = FakeInput(commands.copy(), sock, down_after_arm=down_after_arm)
    stdin.measure_start_sent = None
    stdout = io.StringIO()
    clock = {"now": 0.0}
    monkeypatch.setattr(worker, "inspect_link", lambda: None)
    monkeypatch.setattr(worker.sys, "stdin", stdin)
    monkeypatch.setattr(worker.sys, "stdout", stdout)
    monkeypatch.setattr(worker.socket, "AF_PACKET", 17, raising=False)
    monkeypatch.setattr(worker.socket, "SOCK_RAW", 3, raising=False)
    monkeypatch.setattr(worker.socket, "socket", lambda *_args: sock)

    def monotonic():
        clock["now"] += 0.2
        return clock["now"]

    monkeypatch.setattr(worker.time, "monotonic", monotonic)
    monkeypatch.setattr(
        worker.time, "sleep", lambda seconds: clock.__setitem__("now", clock["now"] + seconds)
    )

    def select(readable, _writable, _exceptional, _timeout):
        # Exercise the same packet-before-command race that the worker sees after ARM.
        if sock.rx:
            return ([sock], [], [])
        if stdin.commands:
            command = stdin.commands[0]
            measured = len(sock.sent) - (stdin.measure_start_sent or len(sock.sent))
            if command == "RESET" and not early_reset and measured < 14:
                return ([], [], [])
            return ([stdin], [], [])
        return ([], [], [])

    monkeypatch.setattr(worker.select, "select", select)
    return sock, stdin, stdout


def test_arm_scopes_optional_final_down_then_measure_proves_silence(monkeypatch):
    sock, _stdin, stdout = install_fakes(
        monkeypatch,
        commands=["ARM", "MEASURE", "RESET", "EXIT"],
        down_after_arm=True,
    )

    worker.run()

    events = stdout.getvalue().splitlines()
    assert events == [
        "EVENT ready",
        "EVENT down",
        "EVENT up",
        "EVENT armed",
        "EVENT measuring",
        "EVENT suppressed",
        "EVENT stopped",
    ]
    assert len(sock.sent) >= 14


def test_eos_iih_during_measurement_fails_closed(monkeypatch):
    sock, _stdin, _stdout = install_fakes(
        monkeypatch,
        commands=["ARM", "MEASURE"],
    )
    original_readline = worker.sys.stdin.readline

    def readline():
        command = original_readline()
        if command.strip() == "MEASURE":
            sock.rx.append(eos_hello(0))
        return command

    monkeypatch.setattr(worker.sys.stdin, "readline", readline)
    with pytest.raises(ValueError, match="^unexpected-hello$"):
        worker.run()


def test_reset_before_fourteen_measured_hellos_is_rejected(monkeypatch):
    sock, _stdin, _stdout = install_fakes(
        monkeypatch,
        commands=["ARM", "MEASURE", "RESET"],
        early_reset=True,
    )

    with pytest.raises(ValueError, match="^sequence$"):
        worker.run()
    assert len(sock.sent) < 14


def test_arm_before_adjacency_is_rejected(monkeypatch):
    _sock, _stdin, _stdout = install_fakes(monkeypatch, commands=["ARM"])
    # No EOS IIHs are offered to the worker in this test.
    monkeypatch.setattr(worker.select, "select", lambda *_args: ([worker.sys.stdin], [], []))

    with pytest.raises(ValueError, match="^sequence$"):
        worker.run()


def test_worker_uses_only_fake_raw_socket(monkeypatch):
    sock, _stdin, _stdout = install_fakes(monkeypatch, commands=["ARM", "MEASURE", "RESET", "EXIT"])
    worker.run()
    assert sock.sent
