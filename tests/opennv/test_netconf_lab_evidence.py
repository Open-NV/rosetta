"""Check the lab transport diagnostics without starting cEOS or using credentials."""

import json
import os
import time
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest

from lab.eos.netconf_read import probe

SAVED = Path(__file__).parents[2] / "fixtures/captures/eos/netconf-read"


@contextmanager
def channel(data):
    rfd, wfd = os.pipe()
    with os.fdopen(rfd, "rb") as reader:
        with os.fdopen(wfd, "wb") as writer:
            writer.write(data)
        yield reader


def frame(body, signals=b""):
    report = {"hello": {"received": False}}
    with channel(body) as stream, channel(signals) as stderr:
        process = SimpleNamespace(stderr=stderr, poll=lambda: None)
        data = probe.read_frame(stream, process, time.monotonic() + 1, report)
    return data, report


def test_two_ssh_observations_do_not_establish_a_netconf_reply():
    for trial, timeout in [(1, 25), (2, 95)]:
        facts = json.loads((SAVED / f"ssh-trial-{trial}.json").read_bytes())
        assert facts["endpoint"] == "guest-loopback"
        assert facts["ssh_authenticated"] is facts["subsystem_accepted"] is True
        assert facts["hello"] == {"capabilities": [], "received": False}
        assert facts["get_config"]["sent"] is facts["get_config"]["matched"] is False
        assert facts["get_config"]["description"] is None
        assert facts["failure_stage"] == "netconf-hello"
        assert facts["failure"] == "TimeoutError" and facts["timeout_seconds"] == timeout


def test_coalesced_keyscan_and_ssh_events_stay_on_their_own_stage():
    signals = b"KEYSCAN_READY\nSSH_AUTHENTICATED\nSUBSYSTEM_ACCEPTED\n"
    with channel(b"<hello/>" + probe.DELIM) as stream, channel(signals) as stderr:
        process = SimpleNamespace(stderr=stderr, poll=lambda: None)
        assert probe.read_marker(stderr, process, time.monotonic() + 1) == "KEYSCAN_READY"
        report = {"hello": {"received": False}}
        probe.read_frame(stream, process, time.monotonic() + 1, report)
        assert report["ssh_authenticated"] is report["subsystem_accepted"] is True


def test_read_one_frame_and_retain_only_bounded_control_flags():
    data, report = frame(
        b"<hello/>" + probe.DELIM + b"\n", b"SSH_AUTHENTICATED\nSUBSYSTEM_ACCEPTED\n"
    )
    assert data == b"<hello/>"
    assert report["ssh_authenticated"] is report["subsystem_accepted"] is True
    assert not report["hello"]["received"]


@pytest.mark.parametrize(
    "body,signals",
    [
        (b"<hello/>", b""),
        (b"<hello/>" + probe.DELIM + b"other", b""),
        (b"<hello/>" + probe.DELIM, b"SSH_SUBSYSTEM_FAILED\n"),
        (b"<hello/>" + probe.DELIM, b"unexpected-sensitive-value\n"),
    ],
)
def test_incomplete_or_unexpected_bytes_never_escape(body, signals):
    with pytest.raises(RuntimeError) as err:
        frame(body, signals)
    assert "unexpected-sensitive-value" not in str(err.value)
