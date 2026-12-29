"""Offline Expect and serial protocol checks for the VyOS source-validation probe."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RUN_EXP = ROOT / "lab/vyos/macsec/run.exp"
MASK = "0,0,0,0,0,0,0,0"
RESULTS = {"strict": "3003", "loose": "3303", "disable": "3333"}
MODES = ("strict", "loose", "disable", "strict")
GOOD_EVENTS = [
    event
    for index, mode in enumerate(MODES)
    for event in (
        f"readback {index} {MASK}",
        f"udp {index} 4 {RESULTS[mode]}",
        f"udp {index} 6 {RESULTS[mode]}",
    )
] + ["complete"]


def run_fake_console(tmp_path: Path, events: list[str], exit_marker: str, phase="urpf"):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(
        f"#!{sys.executable}\n"
        + r"""
import os
import sys

args = sys.argv[1:]
nics = [arg for arg in args if arg.startswith("virtio-net-pci,")]
assert len(nics) == 4
assert args.count("-netdev") == 4
assert [arg for arg in args if arg.startswith("hubport,")] == [
    "hubport,id=net0,hubid=0",
    "hubport,id=net1,hubid=1",
    "hubport,id=net2,hubid=0",
    "hubport,id=net3,hubid=1",
]
assert all("tap," not in arg and "user," not in arg and "bridge," not in arg for arg in args)

input("login: ")
input("Password: ")
assert "sudo -n" in input("vyos@vyos:~$ ")
print("ROSETTA_ROOT")
assert "/dev/vda" in input("# ")
print("ROSETTA_DISK")
assert "sha256sum" in input("# ")
print("ROSETTA_READY")
assert "timeout 320 python3" in input("# ")
print("ROSETTA_STARTED")
for event in os.environ["EVENTS"].split("\n"):
    if event:
        print(("ROSETTA_RPF " if os.environ["PHASE"]=="urpf" else "ROSETTA_") + event)
print(os.environ["EXIT_MARKER"])
print("vyos@vyos:~$ ")
"""
    )
    fake.chmod(0o700)
    secret = "private-console-secret-should-never-appear"
    (tmp_path / "vyos-password").write_text(secret + "\n", encoding="ascii")
    sha = "a" * 64
    result = subprocess.run(
        [
            "expect",
            "-f",
            str(RUN_EXP),
            "image.iso",
            str(tmp_path),
            "disk",
            "12000",
            sha,
            phase,
        ],
        capture_output=True,
        timeout=10,
        check=False,
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "EVENTS": "\n".join(events),
            "PHASE": phase,
            "EXIT_MARKER": exit_marker,
        },
    )
    progress = (tmp_path / "progress").read_text(encoding="ascii").splitlines()
    assert secret not in result.stdout.decode("utf-8", errors="replace")
    assert secret not in result.stderr.decode("utf-8", errors="replace")
    assert secret not in "\n".join(progress)
    return result, progress, sha


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Expect")
def test_urpf_console_accepts_full_readback_and_udp_protocol(tmp_path: Path):
    result, progress, sha = run_fake_console(tmp_path, GOOD_EVENTS, "ROSETTA_EXIT 0")
    assert result.returncode == 0
    assert not result.stdout and not result.stderr
    assert progress == [
        f"start {sha}",
        "login",
        "shell",
        "verified",
        "started",
        *GOOD_EVENTS[:-1],
        "complete",
        "exit 0",
    ]


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Expect")
@pytest.mark.parametrize(
    ("events", "exit_marker", "expected"),
    [
        (["fail preflight"], "ROSETTA_EXIT 1", ["fail preflight"]),
        (["fail isolation"], "ROSETTA_EXIT 1", ["fail isolation"]),
        (["fail configure"], "ROSETTA_EXIT 1", ["fail configure"]),
        (["fail commit"], "ROSETTA_EXIT 1", ["fail commit"]),
        (["fail show"], "ROSETTA_EXIT 1", ["fail show"]),
        (["fail readback"], "ROSETTA_EXIT 1", ["fail readback"]),
        (["fail topology"], "ROSETTA_EXIT 1", ["fail topology"]),
        (["fail routes"], "ROSETTA_EXIT 1", ["fail routes"]),
        (["fail listen"], "ROSETTA_EXIT 1", ["fail listen"]),
        (["fail sender"], "ROSETTA_EXIT 1", ["fail sender"]),
        (["fail receiver"], "ROSETTA_EXIT 1", ["fail receiver"]),
        (["fail cleanup"], "ROSETTA_EXIT 1", ["fail cleanup"]),
        (["fail internal"], "ROSETTA_EXIT 1", ["fail internal"]),
        (["fail made-up"], "ROSETTA_EXIT 1", ["fail internal"]),
        (["udp 0 4 3003 extra"], "ROSETTA_EXIT 0", ["fail internal"]),
        (["readback 0 0,0,0,0,0,0,0,0,0,0 extra"], "ROSETTA_EXIT 0", ["fail internal"]),
        (["complete", "complete"], "ROSETTA_EXIT 0", ["fail internal"]),
        (["complete"], "ROSETTA_EXIT 1", ["fail internal"]),
        (["complete"], "ROSETTA_EXIT 256", ["fail internal"]),
    ],
)
def test_urpf_console_rejects_invalid_failure_markers_exits_and_extra_tokens(
    tmp_path: Path, events: list[str], exit_marker: str, expected: list[str]
):
    result, progress, sha = run_fake_console(tmp_path, events, exit_marker)
    assert result.returncode == 1
    assert not result.stdout and not result.stderr
    assert progress == [
        f"start {sha}",
        "login",
        "shell",
        "verified",
        "started",
        *expected,
    ]


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Expect")
@pytest.mark.parametrize(
    ("events", "expected"),
    [
        ([], ["fail internal"]),
        (["readback 0 " + MASK], ["readback 0 " + MASK, "fail internal"]),
        (
            ["udp 0 4 3003", "readback 0 " + MASK],
            ["udp 0 4 3003", "readback 0 " + MASK, "fail internal"],
        ),
        (["readback 4 " + MASK], ["fail internal"]),
        (["udp 4 6 3003"], ["fail internal"]),
        (["udp 0 5 3003"], ["fail internal"]),
        (["udp 0 4 4444"], ["fail internal"]),
        (["unknown-marker value"], ["fail internal"]),
        (["x" * 100], ["fail internal"]),
    ],
)
def test_urpf_console_requires_protocol_markers_with_bounded_shape(
    tmp_path: Path, events: list[str], expected: list[str]
):
    result, progress, sha = run_fake_console(tmp_path, events, "ROSETTA_EXIT 0")
    assert result.returncode == 1
    assert not result.stdout and not result.stderr
    assert progress == [
        f"start {sha}",
        "login",
        "shell",
        "verified",
        "started",
        *expected,
    ]


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Expect")
@pytest.mark.parametrize("observed", ["present", "absent", "failure"])
def test_bridge_console_two_isolated_links(tmp_path, observed):
    from hashlib import sha256

    from lab.vyos.bridgeaging import bundle, report

    events = [
        "PREFLIGHT",
        "SET_OK",
        "COMMITTED",
        "READBACK 32,32,0,32,32,32,0",
        "TOPOLOGY",
        "CLOCK 100",
        "SYSFS 50 10 1000 100",
        "SYSFS 51 300 30000 100",
        "SYSFS 52 0 0 100",
        "PING 50 1",
        "FDB 50 present",
    ]
    if observed == "failure":
        events.append("FAIL timing")
    else:
        events.extend(
            ["AGED 50 absent 10000", "PING 52 1", "FDB 52 " + observed, "CLEANUP", "COMPLETE"]
        )
    code = int(observed != "absent")
    result, progress, sha = run_fake_console(
        tmp_path, events, f"ROSETTA_EXIT {code}", "bridgeaging"
    )
    assert result.returncode == code
    assert progress[0] == f"start {sha}"
    progress[0] = "start " + sha256(bundle.archive()).hexdigest()
    data, files = report.decode("\n".join(progress), code)
    assert files["running-readback.set"]
    assert (
        data["status"]
        == {"present": "mismatch", "absent": "matched", "failure": "incomplete"}[observed]
    )
