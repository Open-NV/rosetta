"""Fake serial replay for the isolated VyOS DHCP lease phase; no guest runs."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from importlib import import_module
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "lab/vyos/macsec/run.exp"
SHA = "d" * 64
START = f"start {SHA}\nlogin\nshell\nverified\nstarted\n"
READBACK = "ROSETTA_DHCP_READBACK " + ",".join(["0"] * 15)
SUCCESS = (
    "ROSETTA_DHCP status=PASS offer=1 ack=1 address_in_pool=1 subnet_mask=1 "
    "router_option=1 dns_option=1 lease_option=3600 client_address=1 "
    "client_default_route=1 cleanup=1"
)


def test_report_progress_contract_requires_fresh_readback_and_dora_result():
    decode_progress = import_module("lab.vyos.dhcp-lease.report").decode_progress

    line = START + "readback " + ",".join(["0"] * 15) + "\n" + SUCCESS
    report = decode_progress(line, SHA, 0)
    assert report["status"] == "pass"
    assert report["metrics"]["lease_option"] == 3600
    for invalid in (
        line.replace("dns_option=1", "dns_option=0"),
        line.replace("client_default_route=1", "client_default_route=0"),
        line.replace("lease_option=3600", "lease_option=3601"),
        line + "\nextra",
        START + SUCCESS,
    ):
        with pytest.raises(ValueError):
            decode_progress(invalid, SHA, 0)


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Expect")
@pytest.mark.parametrize(
    "status,code,tail",
    [
        (READBACK + "\n" + SUCCESS, 0, "readback " + ",".join(["0"] * 15) + "\n" + SUCCESS),
        (
            READBACK + "\nROSETTA_DHCP status=FAIL reason=discover_timeout",
            1,
            "readback " + ",".join(["0"] * 15) + "\nfail discover_timeout",
        ),
        (
            READBACK + "\nROSETTA_DHCP status=FAIL reason=unrecognized",
            1,
            "readback " + ",".join(["0"] * 15) + "\nfail internal",
        ),
    ],
)
def test_exact_terminal_contract_is_filtered_and_one_port_only(tmp_path, status, code, tail):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(
        f"#!{sys.executable}\n"
        + """
import os, sys
args = sys.argv[1:]
assert sum(arg.startswith("hubport,") for arg in args) == 1
assert args.count("-netdev") == 1
assert "-smp" in args and args[args.index("-smp") + 1] == "1"
assert all("tap," not in arg and "user," not in arg for arg in args)
input("login: ")
input("Password: ")
root = input("vyos@vyos:~$ ")
assert "sudo -n" in root
assert r"\\nROSETTA_ROOT\\n" in root
print("ROSETTA_ROOT")
assert "/dev/vda" in input("# ")
print("ROSETTA_DISK")
assert "sha256sum" in input("# ")
print("ROSETTA_READY")
assert "timeout 320 python3" in input("# ")
print("unrelated terminal text")
print("ROSETTA_STARTED")
print(os.environ["FAKE_RESPONSE"])
print("ROSETTA_EXIT")
print("vyos@vyos:~$ ")
"""
    )
    fake.chmod(0o700)
    (tmp_path / "vyos-password").write_text("console-placeholder\n")
    env = dict(
        os.environ, PATH=str(tmp_path) + os.pathsep + os.environ["PATH"], FAKE_RESPONSE=status
    )
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "test.iso", str(tmp_path), "disk", "1000", SHA, "dhcp-lease"],
        env=env,
        capture_output=True,
        timeout=6,
        check=False,
    )
    assert result.returncode == code
    assert not result.stdout and not result.stderr
    assert (tmp_path / "progress").read_text().splitlines() == [
        *START.splitlines(),
        *tail.splitlines(),
    ]


def test_runner_wires_only_isolated_one_cpu_dhcp_lease_phase():
    wrapper = (ROOT / "lab/vyos/run-container.sh").read_text(encoding="utf-8")
    launcher = (ROOT / "lab/vyos/run-container.py").read_text(encoding="utf-8")
    run = (ROOT / "lab/vyos/run.sh").read_text(encoding="utf-8")
    expect = RUNNER.read_text(encoding="utf-8")
    assert "|dhcp-lease|pref64)" in wrapper
    assert '"dhcp-lease"' in launcher
    assert "dhcp-lease)" in run
    assert '"--network",\n            "none"' in launcher
    assert '"--cpus",\n            "1"' in launcher
    assert '"--memory-swap",\n            "3g"' in launcher
    assert "phase in {dhcp-lease dns-probe pref64} ? 1 : 2" in expect
    assert "ROSETTA_DHCP status=PASS" in expect
    assert "-netdev user" not in expect and "hostfwd" not in expect
