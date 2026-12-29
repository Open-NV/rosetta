"""Isolated DHCP relay serial protocol and guest reporting contract."""

from __future__ import annotations

import hashlib
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from lab.vyos.relayprobe import probe, report

LAB = Path(__file__).resolve().parents[2] / "lab/vyos"
SOURCE = LAB / "relayprobe"
SHA = "b" * 64
PREAMBLE = f"start {SHA}\nlogin\nshell\nverified\nstarted\n"
MASK = "32,32,16,16,16,32"
READBACK = "ROSETTA_RELAYPROBE_READBACK " + MASK
SUCCESS = report.PASS


def test_candidate_and_probe_are_the_same_as_the_fixed_relay_trial():
    candidate = (LAB / "relayedge/candidate.set").read_bytes()
    assert candidate == (SOURCE / "candidate.set").read_bytes() == probe.CANDIDATE.encode("ascii")
    assert hashlib.sha256(candidate).hexdigest() == report.CANDIDATE_SHA256
    assert probe.FAILURES == report.FAILURES
    assert set(tuple(shlex.split(s)) for s in report.decode_readback(MASK).splitlines()) == set(
        probe.EXPECTED
    )


def test_closed_config_readback_and_worker_results_are_both_required(tmp_path):
    sha = report.digest(SOURCE / "probe.py")
    valid = PREAMBLE.replace(SHA, sha) + "readback " + MASK + "\n" + SUCCESS + "\nexit 0\n"
    shutil.copyfile(SOURCE / "probe.py", tmp_path / "probe.py")
    progress = tmp_path / "progress"
    progress.write_text(valid)
    result = report.build_report(tmp_path, 0)
    assert result["status"] == "pass"
    assert result["metrics"] == {v: 1 for v in report.CHECKS}
    assert not result["option_82_discard_tested"] and not result["physical_forwarding_asserted"]
    for value in [
        valid.replace("giaddr=1", "giaddr=0"),
        valid.replace("cleanup=1", "cleanup=0"),
        valid.replace("exit 0", "exit 1"),
        valid.replace("started\n", ""),
        valid.replace("verified\n", "verified\nverified\n"),
        valid.replace(MASK, "0"),
        valid.replace(MASK, MASK + ",0"),
        valid.replace(MASK, "64,32,16,16,16,32"),
        valid.replace(MASK, "32,32,16,16,16,00"),
        valid.replace("exit 0", ""),
        valid.replace(sha, "c" * 64),
        valid + "guest material\n",
    ]:
        progress.write_text(value)
        with pytest.raises(ValueError):
            report.build_report(tmp_path, 0)
    progress.write_text(valid)
    with pytest.raises(ValueError):
        report.build_report(tmp_path, 1)
    (tmp_path / "probe.py").write_text("changed")
    with pytest.raises(ValueError):
        report.build_report(tmp_path, 0)


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
@pytest.mark.parametrize(
    "output, code, reason",
    [
        (READBACK + "\n" + SUCCESS + "\nROSETTA_EXIT 0", 0, None),
        (READBACK + "\n" + SUCCESS + "\nROSETTA_EXIT 1", 1, "internal"),
        (READBACK + "\n" + SUCCESS + "\n" + SUCCESS + "\nROSETTA_EXIT 0", 1, "internal"),
        (SUCCESS + "\nROSETTA_EXIT 0", 1, "internal"),
        ("ROSETTA_RELAYPROBE status=FAIL reason=commit", 1, "commit"),
        (READBACK + "\nROSETTA_RELAYPROBE status=FAIL reason=giaddr_invalid", 1, "giaddr_invalid"),
        (READBACK + "\nROSETTA_RELAYPROBE status=FAIL reason=DO_NOT_EXPORT", 1, "internal"),
    ],
)
def test_relay_two_hub_serial_contract(tmp_path, output, code, reason):
    text = serial_run(tmp_path, "relayprobe", output, code)
    decoded = report.decode_progress(text, SHA, code)
    assert decoded["reason"] == reason
    assert (decoded["status"] == "pass") == (code == 0)
    assert bool(decoded["readback"]) == output.startswith(READBACK)


def serial_run(tmp_path, phase, output, code):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(f"#!{sys.executable}\n" + FAKE)
    fake.chmod(0o700)
    (tmp_path / "vyos-password").write_text("DO_NOT_EXPORT\n")
    result = subprocess.run(
        [
            "expect",
            "-f",
            str(LAB / "macsec/run.exp"),
            "test.iso",
            str(tmp_path),
            "disk",
            "500",
            SHA,
            phase,
        ],
        env=dict(
            os.environ, PATH=str(tmp_path) + os.pathsep + os.environ["PATH"], FAKE_RESPONSE=output
        ),
        capture_output=True,
        timeout=9,
        check=False,
    )
    assert result.returncode == code
    assert not result.stdout + result.stderr
    text = (tmp_path / "progress").read_text()
    assert "DO_NOT_EXPORT" not in text
    assert text.startswith(PREAMBLE)
    return text


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
@pytest.mark.parametrize("outcome", ["complete", "incorrect", "foreign"])
def test_guard_serial_transcript_and_export(tmp_path, outcome):
    from lab.vyos.relayguard import report as guard

    packets = []
    for phase, count in [("forward", 3), ("discard", 0), ("restore", 3)]:
        packets.append(f"ROSETTA_GUARD readback {phase} {MASK}")
        if outcome == "foreign" and phase == "discard":
            packets.append("ROSETTA_GUARD fail DO_NOT_EXPORT")
            break
        if outcome == "incorrect" and phase == "discard":
            packets.extend(["ROSETTA_GUARD observed discard 2 1", "ROSETTA_GUARD fail observation"])
            break
        packets.append(f"ROSETTA_GUARD observed {phase} 2 {count}")
    else:
        packets.extend(["ROSETTA_GUARD cleanup", "ROSETTA_EXIT 0"])
    code = int(outcome != "complete")
    text = serial_run(tmp_path, "relayguard", "\n".join(packets), code)
    decoded = guard.decode_progress(text, SHA, code)
    assert (decoded["status"] == "pass") == (outcome == "complete")
    assert (
        decoded["reason"]
        == {"complete": None, "incorrect": "observation", "foreign": "internal"}[outcome]
    )


FAKE = r"""import os, sys
args=sys.argv[1:]
assert args.count("-netdev")==4
assert [v for v in args if v.startswith("hubport,")]==[f"hubport,id=net{i},hubid={i%2}" for i in range(4)]
assert all("tap," not in v and "user," not in v for v in args)
assert args[args.index("-smp")+1]=="1" and args[args.index("-m")+1]=="2048"
input("login: ")
assert input("Password: ")=="DO_NOT_EXPORT"
assert "sudo -n" in input("vyos@vyos:~$ ")
print("ROSETTA_ROOT")
assert "/dev/vda" in input("# ")
print("ROSETTA_DISK")
assert "sha256sum" in input("# ")
print("ROSETTA_READY")
assert "ROSETTA_EXIT %s" in input("# ")
print("DO_NOT_EXPORT")
print("ROSETTA_STARTED")
print(os.environ["FAKE_RESPONSE"])
"""
