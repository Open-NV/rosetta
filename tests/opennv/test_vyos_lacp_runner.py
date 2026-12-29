"""Verify guest topology and strict filtering without starting a guest."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2] / "lab/vyos"
OK = [
    "readback 1,1,1,1,1,1,1,1",
    "both 3 3",
    "loss0 3 3",
    "restored0 3 3",
    "loss1 3 3",
    "restored1 3 3",
]
STEPS = "\n".join("ROSETTA_LACP " + x for x in OK)


@pytest.mark.parametrize(
    "terminal,expected",
    [
        ("ROSETTA_LACP pass\nROSETTA_EXIT 0", "pass"),
        ("ROSETTA_LACP pass\nROSETTA_EXIT 1", "fail internal"),
        ("ROSETTA_LACP pass\nROSETTA_LACP pass\nROSETTA_EXIT 0", "fail internal"),
        ("ROSETTA_LACP loss1 3 2\nROSETTA_EXIT 0", "fail internal"),
        ("ROSETTA_LACP both 3 3 PRIVATE\nROSETTA_EXIT 0", "fail internal"),
        ("ROSETTA_LACP fail PRIVATE\nROSETTA_EXIT 1", "fail internal"),
        ("ROSETTA_LACP fail peer_cleanup\nROSETTA_EXIT 1", "fail peer_cleanup"),
        ("ROSETTA_EXIT 0", "fail internal"),
    ],
)
def test_lacp_topology_and_safe_progress(tmp_path, terminal, expected):
    binary = tmp_path / "qemu-system-x86_64"
    binary.write_text(
        f"#!{sys.executable}\n"
        + r"""
import os,sys
args = sys.argv[1:]
nics=[arg for arg in args if arg.startswith("virtio-net-pci,")]
assert len(nics)==4 and all(arg.endswith(",speed=1000,duplex=full") for arg in nics)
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
print("PRIVATE ROSETTA_LACP both 3 3")
print(os.environ["STAGES"])
print(os.environ["FINAL"])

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
            "lacp",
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
