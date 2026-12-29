from __future__ import annotations

import hashlib
import importlib
import ipaddress
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

probe = importlib.import_module("lab.vyos.relayguard.probe")
bundle = importlib.import_module("lab.vyos.relayguard.bundle")
report = importlib.import_module("lab.vyos.relayguard.report")
LAB = Path(__file__).resolve().parents[2] / "lab/vyos/relayguard"
BASE = LAB.parent / "relayprobe"


def at_server(raw: bytes) -> bytes:
    result = bytearray(raw)
    result[3] = 2  # One relay hop increments the incoming hop count.
    return bytes(result)


@pytest.mark.parametrize("phase", probe.PHASES)
@pytest.mark.parametrize("index", range(5))
def test_request_round_trip_accepts_controls_and_tagged_requests(phase, index):
    request = probe.request(phase, index)
    options = probe.base.parse_options(request)
    if index in (1, 2, 3):
        assert options[82] == probe.RAI
    else:
        assert 82 not in options
    assert probe.check_request(at_server(request), ("192.0.2.50", 67), phase) == index


@pytest.mark.parametrize(
    "mutation",
    [
        "hop",
        "giaddr",
        "option82",
        "missing_option82",
        "phase",
        "port",
        "xid",
        "chaddr",
    ],
)
def test_check_request_rejects_wrong_server_observation(mutation):
    raw = bytearray(probe.request("forward", 2))
    peer = ("192.0.2.50", 67)
    phase = "forward"
    if mutation == "giaddr":
        raw[24:28] = ipaddress.IPv4Address("192.0.2.99").packed
    elif mutation == "option82":
        raw[raw.index(probe.RAI)] = 0x42
    elif mutation == "missing_option82":
        raw = bytearray(probe.request("forward", 0))
        raw[4:8] = probe.request("forward", 2)[4:8]
    elif mutation == "phase":
        phase = "discard"
    elif mutation == "port":
        peer = ("192.0.2.50", 68)
    elif mutation == "xid":
        raw[4:8] = (probe.transaction("forward", 5)).to_bytes(4, "big")
    elif mutation == "chaddr":
        raw[28:34] = b"\x02\0\0\0\0\xff"

    observed = bytearray(at_server(bytes(raw)))
    if mutation == "hop":
        observed[3] = 1
    with pytest.raises(probe.GuardError, match="observation"):
        probe.check_request(bytes(observed), peer, phase)


def test_guest_bundle_is_reproducible_and_contains_exact_source_files():
    archive = bundle.guest_source()
    assert archive == bundle.guest_source()
    with zipfile.ZipFile(__import__("io").BytesIO(archive)) as zipped:
        assert zipped.namelist() == ["__main__.py", "base_probe.py"]
        assert zipped.getinfo("__main__.py").compress_type == zipfile.ZIP_STORED
        assert zipped.getinfo("base_probe.py").compress_type == zipfile.ZIP_STORED
        assert zipped.read("__main__.py") == (LAB / "probe.py").read_bytes()
        assert zipped.read("base_probe.py") == (BASE / "probe.py").read_bytes()


def test_candidate_contents_are_pinned_and_differ_only_in_policy():
    forward = report.candidate_bytes("forward")
    discard = report.candidate_bytes("discard")
    assert hashlib.sha256(forward).hexdigest() == report.CANDIDATE_SHA256["forward"]
    assert hashlib.sha256(discard).hexdigest() == report.CANDIDATE_SHA256["discard"]
    forward_lines, discard_lines = forward.splitlines(), discard.splitlines()
    assert len(forward_lines) == len(discard_lines) == 6
    assert forward_lines[:5] == discard_lines[:5]
    assert forward_lines[-1] == b"set service dhcp-relay relay-options relay-agents-packets forward"
    assert discard_lines[-1] == b"set service dhcp-relay relay-options relay-agents-packets discard"


def test_isolated_off_guest_zip_fails_at_preflight_without_progressing(tmp_path):
    archive = tmp_path / "relayguard.zip"
    archive.write_bytes(bundle.guest_source())
    result = subprocess.run(
        [sys.executable, "-I", str(archive)],
        capture_output=True,
        timeout=5,
        check=False,
    )
    assert result.returncode != 0
    assert not result.stderr
    lines = result.stdout.decode("ascii").splitlines()
    assert "ROSETTA_STARTED" in lines
    assert "ROSETTA_GUARD fail preflight" in lines
    assert not any(
        line.startswith(("ROSETTA_GUARD readback", "ROSETTA_GUARD observed"))
        or line.endswith("cleanup")
        for line in lines
    )
