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
for stage in ("loss0", "restored0", "loss1", "restored1"):
    OK.insert(OK.index(stage + " 3 3"), "carrier " + stage)
for stage in ("loss0", "loss1"):
    OK[OK.index(stage + " 3 3")] += " 15 15 15 15"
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
        ("bad_local_ack", "fail carrier"),
        ("bad_peer_ack", "fail carrier"),
        ("bad_order", "fail carrier"),
    ],
)
def test_lacp_topology_and_safe_progress(tmp_path, terminal, expected):
    binary = tmp_path / "qemu-system-x86_64"
    binary.write_text(
        f"#!{sys.executable}\n"
        + r"""
import json,os,sys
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
pipe = args[args.index("-qmp")+1]
assert pipe.startswith("pipe:/tmp/rosetta-qmp.")
assert all(",id=wire%d," % i in arg for i, arg in enumerate(nics))
with open(pipe[5:]+".in") as requests, open(pipe[5:]+".out", "w", buffering=1) as replies:
    print('{"QMP":{"version":{}}}',file=replies)
    for marker in os.environ["STAGES"].splitlines():
        print(marker,flush=True)
        if not marker.startswith("ROSETTA_LACP carrier "):
            continue
        cmd = marker.split()[-1]
        if cmd == "loss0":
            assert json.loads(requests.readline()) == {"execute":"qmp_capabilities"}
            print('{"return": {}}',file=replies)
        index = int(cmd[-1])
        for number in (index,index+2):
            req = json.loads(requests.readline())
            assert req == {"execute":"set_link",
                           "arguments":{"name":f"wire{number}","up":cmd.startswith("restored")}}
            if (os.environ["FINAL"], number) in (("bad_local_ack", 0), ("bad_peer_ack", 2)):
                print('{"error":{"desc":"PRIVATE"}}',file=replies)
                sys.exit(0)
            print('{"event":"LINK"}', file=replies)
            print('{"return": {}}',file=replies)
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
            "STAGES": STEPS.replace("carrier loss0", "carrier loss1", 1)
            if terminal == "bad_order"
            else STEPS,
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
        *(OK[:2] if expected == "fail carrier" else OK),
        expected,
    ]


@pytest.mark.parametrize("phase", ["basic", "failover", "lacp"])
def test_build_is_scoped_to_the_requested_trial(tmp_path, phase):
    root = tmp_path / "source with spaces"
    lab = root / "lab/vyos"
    lab.mkdir(parents=True)
    script = lab / "run.sh"
    script.write_bytes((ROOT / "run.sh").read_bytes())
    cache = tmp_path / "Library/Caches/opennv-rosetta"
    cache.mkdir(parents=True)
    for suffix in ("", ".minisig"):
        (cache / ("vyos-2026.12.24-0014-rolling-generic-amd64.iso" + suffix)).write_text("stub")
    bindir = root / ".venv/bin"
    bindir.mkdir(parents=True)
    for name, program in {
        "docker": 'case "$1" in ps) exit 0 ;; build) printf "%s\\n" "$@" > "$HOME/args" ;; *) exit 1 ;; esac',
        "python": "exit 0",
        "python3": "exit 0",
        "curl": "exit 1",
    }.items():
        command = bindir / name
        command.write_text("#!/bin/sh\n" + program + "\n")
        command.chmod(0o700)
    subprocess.run(
        ["/bin/sh", str(script), phase],
        env={"HOME": str(tmp_path), "PATH": str(bindir) + os.pathsep + os.defpath},
        check=True,
        timeout=5,
    )
    args = ["build", "--tag", "opennv-rosetta-vyos-lab:local"]
    if phase == "lacp":
        args += ["--file", str(lab / "lacp/Dockerfile")]
    assert (tmp_path / "args").read_text().splitlines() == [*args, str(lab)]
