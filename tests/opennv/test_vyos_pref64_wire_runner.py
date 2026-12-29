"""Offline runner and serial protocol checks for the VyOS PREF64 wire probe."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RUN_EXP = ROOT / "lab/vyos/macsec/run.exp"
MASKS = "1,0,1,0,1,0,1,0"
LIFETIMES = "1800,1800,1800,1800,1800,1800"
PASS_STAGES = (
    f"ROSETTA_PREF64_WIRE_READBACK {MASKS}\n"
    f"ROSETTA_PREF64_WIRE_LIFETIMES {LIFETIMES}\n"
    "ROSETTA_PREF64_WIRE status=PASS"
)


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Expect")
@pytest.mark.parametrize(
    ("stages", "exit_marker", "expected", "return_code"),
    [
        (
            PASS_STAGES,
            "ROSETTA_EXIT 0",
            [f"readback {MASKS}", f"lifetimes {LIFETIMES}", "pass", "exit 0"],
            0,
        ),
        (
            "ROSETTA_PREF64_WIRE status=FAIL reason=baseline",
            "ROSETTA_EXIT 1",
            ["fail baseline"],
            1,
        ),
        (
            "ROSETTA_PREF64_WIRE status=FAIL reason=missing",
            "ROSETTA_EXIT 1",
            ["fail missing"],
            1,
        ),
        (
            "ROSETTA_PREF64_WIRE status=FAIL reason=unexpected",
            "ROSETTA_EXIT 1",
            ["fail unexpected"],
            1,
        ),
        (
            f"ROSETTA_PREF64_WIRE_READBACK {MASKS}\nROSETTA_PREF64_WIRE status=FAIL reason=readback",
            "ROSETTA_EXIT 1",
            [f"readback {MASKS}", "fail readback"],
            1,
        ),
        (
            f"ROSETTA_PREF64_WIRE_LIFETIMES {LIFETIMES}",
            "ROSETTA_EXIT 0",
            ["fail internal"],
            1,
        ),
        (
            f"ROSETTA_PREF64_WIRE_READBACK {MASKS}\nROSETTA_PREF64_WIRE_READBACK {MASKS}",
            "ROSETTA_EXIT 0",
            [f"readback {MASKS}", "fail internal"],
            1,
        ),
        (
            f"ROSETTA_PREF64_WIRE_READBACK {MASKS}\nROSETTA_PREF64_WIRE_LIFETIMES 1,2,3,4,5,65536",
            "ROSETTA_EXIT 0",
            [f"readback {MASKS}", "fail internal"],
            1,
        ),
        (
            f"ROSETTA_PREF64_WIRE_READBACK {MASKS}\nROSETTA_PREF64_WIRE_LIFETIMES 1,2,3,4,5,6\nROSETTA_PREF64_WIRE status=PASS\nROSETTA_PREF64_WIRE status=PASS",
            "ROSETTA_EXIT 0",
            [f"readback {MASKS}", "lifetimes 1,2,3,4,5,6", "fail internal"],
            1,
        ),
        (
            f"ROSETTA_PREF64_WIRE_READBACK {MASKS}\nROSETTA_PREF64_WIRE_LIFETIMES 1,2,3,4,5,6\nROSETTA_PREF64_WIRE status=PASS",
            "ROSETTA_EXIT 1",
            [f"readback {MASKS}", "lifetimes 1,2,3,4,5,6", "fail internal"],
            1,
        ),
    ],
)
def test_pref64_wire_protocol_filters_and_requires_order(
    tmp_path: Path, stages: str, exit_marker: str, expected: list[str], return_code: int
) -> None:
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(
        f"#!{sys.executable}\n"
        + r"""
import os
args = __import__("sys").argv[1:]
nics = [arg for arg in args if arg.startswith("virtio-net-pci,")]
assert len(nics) == 2
assert args.count("-netdev") == 2
assert [arg for arg in args if arg.startswith("hubport,")] == [
    "hubport,id=net0,hubid=0", "hubport,id=net1,hubid=0"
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
print(os.environ["STAGES"])
print(os.environ["EXIT_MARKER"])
print("vyos@vyos:~$ ")
"""
    )
    fake.chmod(0o700)
    (tmp_path / "vyos-password").write_text("PRIVATE\n", encoding="ascii")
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
            "pref64-wire",
        ],
        capture_output=True,
        timeout=10,
        check=False,
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "STAGES": stages,
            "EXIT_MARKER": exit_marker,
        },
    )
    assert result.returncode == return_code
    assert not result.stdout and not result.stderr
    assert (tmp_path / "progress").read_text(encoding="ascii").splitlines() == [
        f"start {sha}",
        "login",
        "shell",
        "verified",
        "started",
        *expected,
    ]


def test_pref64_wire_registered_with_two_ports_and_scoped_validation() -> None:
    wrapper = (ROOT / "lab/vyos/run-container.sh").read_text(encoding="utf-8")
    launcher = (ROOT / "lab/vyos/run-container.py").read_text(encoding="utf-8")
    run = (ROOT / "lab/vyos/run.sh").read_text(encoding="utf-8")
    expect = RUN_EXP.read_text(encoding="utf-8")
    assert "|pref64-wire|dhcp-lease|pref64)" in wrapper
    assert 'guest_probe = "pref64_wire"' in launcher
    assert '"pref64_wire"' in launcher and '"pref64/validate.py"' in launcher
    assert '"$rosetta_root/.lab-cache/vyos-pref64-wire/' in run
    assert "pref64-wire" in expect
    assert "{dhcp-lease dns-probe pref64} ? 1 : 2" in expect
