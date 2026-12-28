"""Verify guest topology and strict filtering without starting a guest."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2] / "lab/vyos"
PASS = "ROSETTA_FAILOVER status=PASS base_tx=3 base_rx=3 down_tx=3 down_rx=3 restore_tx=3 restore_rx=3 switched=1 restored=1"
STEPS = """ROSETTA_FAILOVER_READBACK 1,1,1,1,1,1,1
ROSETTA_FAILOVER_STAGE base 3 3
ROSETTA_FAILOVER_STAGE down 3 3
ROSETTA_FAILOVER_SWITCHED
ROSETTA_FAILOVER_STAGE restore 3 3"""
OK = ["readback 1,1,1,1,1,1,1", "base 3 3", "down 3 3", "switched", "restore 3 3"]


@pytest.mark.parametrize(
    "terminal,expected",
    [
        (PASS, "pass"),
        ("ROSETTA_FAILOVER_READBACK 1,1,1,1,1,1,0\n" + PASS, "fail internal"),
        ("ROSETTA_FAILOVER_STAGE base 3 3 PRIVATE\n" + PASS, "fail internal"),
        (PASS.replace("restored=1", "restored=0"), "fail internal"),
        ("ROSETTA_FAILOVER status=FAIL reason=cleanup", "fail cleanup"),
        ("ROSETTA_FAILOVER status=FAIL reason=PRIVATE", "fail internal"),
    ],
)
def test_failover_topology_and_only_allowed_counters(tmp_path, terminal, expected):
    binary = tmp_path / "qemu-system-x86_64"
    binary.write_text(
        f"#!{sys.executable}\n"
        + r"""
import os,sys
args = sys.argv[1:]
assert args.count("-netdev") == 4 and args[args.index("-smp")+1]=="1"
assert [a for a in args if a.startswith("hubport,")] == [f"hubport,id=net{j},hubid={j%2}" for j in range(4)]
assert all("tap," not in a and "user," not in a and "bridge," not in a for a in args)
assert all("readonly=on" in args[i+1] for i,a in enumerate(args) if a=="-drive")
assert input("login: ")=="vyos"
assert input("Password: ")=="PRIVATE"
assert "sudo -n" in input("vyos@vyos:~$ ")
print("ROSETTA_ROOT")
assert "/dev/vda" in input("# ")
print("ROSETTA_DISK")
assert "sha256sum" in input("# ")
print("ROSETTA_READY")
assert "timeout 320 python3" in input("# ")
print("ROSETTA_STARTED")
print("PRIVATE")
print("PRIVATE ROSETTA_FAILOVER_STAGE base 3 3")
print(os.environ["STAGES"])
print(os.environ["FINAL"])
print("ROSETTA_EXIT")
"""
    )
    binary.chmod(0o700)
    (tmp_path / "vyos-password").write_text("PRIVATE\n")
    sha = "a" * 64
    result = subprocess.run(
        [
            "expect",
            "-f",
            str(ROOT / "macsec/run.exp"),
            "image.iso",
            str(tmp_path),
            "disk",
            "12000",
            sha,
            "failover",
        ],
        capture_output=True,
        timeout=10,
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "STAGES": STEPS,
            "FINAL": terminal,
        },
    )
    assert result.returncode == int(expected != "pass")
    assert not result.stdout and not result.stderr
    assert (tmp_path / "progress").read_text().splitlines() == [
        "start " + sha,
        "login",
        "shell",
        "verified",
        "started",
        *OK,
        expected,
    ]
