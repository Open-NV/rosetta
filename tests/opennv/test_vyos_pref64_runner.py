"""Offline checks for the fixed VyOS PREF64 guest probe."""

from __future__ import annotations

import importlib
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PREF64 = ROOT / "lab/vyos/pref64"
PROBE_PATH = PREF64 / "probe.py"
SPEC = importlib.util.spec_from_file_location("vyos_pref64_probe_test", PROBE_PATH)
assert SPEC and SPEC.loader
PROBE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PROBE)
REPORT = importlib.import_module("lab.vyos.pref64.report")


def test_candidate_is_exact_and_covers_all_native_prefix_lengths():
    assert (PREF64 / "candidate.set").read_text(encoding="ascii") == PROBE.CANDIDATE
    prefixes = [row[row.index("nat64prefix") + 1] for row in PROBE.EXPECTED if "nat64prefix" in row]
    assert [prefix.rsplit("/", 1)[1] for prefix in prefixes] == ["32", "40", "48", "56", "64", "96"]
    assert sum("valid-lifetime" in row for row in PROBE.EXPECTED) == 3
    assert PROBE.EXPECTED[0][:5] == ("set", "interfaces", "ethernet", "eth0", "address")
    assert all(
        row[0:5] == ("set", "service", "router-advert", "interface", "eth0")
        for row in PROBE.EXPECTED[1:]
    )
    source = PROBE_PATH.read_text(encoding="utf-8")
    assert 'print("\\nROSETTA_STARTED", flush=True)' in source
    assert 'script = Path("/run/rosetta.py")' in source
    assert 'Path(__file__).resolve() != (script / "fixed.py" if paired else script)' in source
    assert '"52:54:00:12:34:56"' in source


def test_candidate_validation_rejects_any_drift(tmp_path):
    candidate = tmp_path / "candidate.set"
    candidate.write_text(PROBE.CANDIDATE.replace("/32", "/31", 1), encoding="ascii")
    result = subprocess.run(
        [sys.executable, str(PREF64 / "validate.py"), str(candidate)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "differs from the fixed guest probe" in result.stderr


def test_readback_requires_exact_candidate_and_preserves_quote_masks():
    initial = [("set", "system", "host-name", "vyos")]
    lines = ["set system host-name 'vyos'"]
    for index, row in enumerate(PROBE.EXPECTED):
        tokens = list(row)
        if index % 2:
            tokens[-1] = "'" + tokens[-1] + "'"
        lines.append(" ".join(tokens))
    masks = PROBE.encode_readback("\n".join(lines), initial)
    values = [int(value) for value in masks.split(",")]
    assert len(values) == len(PROBE.EXPECTED)
    assert values[0] == 0 and values[1] == 1 << (len(PROBE.EXPECTED[1]) - 1)
    with pytest.raises(PROBE.Failed):
        PROBE.encode_readback("\n".join(lines[:-1]), initial)
    with pytest.raises(PROBE.Failed):
        PROBE.encode_readback("\n".join(lines + ["set system name-server 192.0.2.53"]), initial)


def test_report_success_requires_identity_readback_and_clean_probe_exit(tmp_path):
    sha = "b" * 64
    masks = ",".join("0" for _ in PROBE.EXPECTED)
    success = (
        f"start {sha}\nlogin\nshell\nverified\nstarted\nreadback {masks}\n{REPORT.PASS}\nexit 0\n"
    )
    decoded = REPORT.decode_progress(success, sha, 0)
    assert decoded["status"] == "pass"
    assert decoded["last_step"] == "complete"
    for invalid, code in (
        (success.replace("exit 0", "exit 1"), 0),
        (success.replace("\nexit 0\n", "\n"), 0),
        (success.replace("started\n", "started\nfail fake\n"), 1),
        (success.replace(masks, masks.rsplit(",", 1)[0]), 0),
        (success, 1),
        (success.replace(sha, "c" * 64), 0),
    ):
        with pytest.raises(ValueError):
            REPORT.decode_progress(invalid, sha, code)


def test_report_never_promotes_failed_guest_or_failed_readback_to_success():
    sha = "e" * 64
    masks = ",".join("0" for _ in PROBE.EXPECTED)
    progress = f"start {sha}\nlogin\nshell\nverified\nstarted\nreadback {masks}\nfail commit\n"
    decoded = REPORT.decode_progress(progress, sha, 1)
    assert decoded["status"] == "fail"
    assert decoded["reason"] == "commit"
    with pytest.raises(ValueError):
        REPORT.decode_progress(progress.replace("fail commit", REPORT.PASS + "\nexit 0"), sha, 1)


def test_report_writer_requires_staged_probe_identity_and_uses_exclusive_outputs(tmp_path):
    staged = tmp_path / "scratch"
    output = tmp_path / "capture"
    staged.mkdir()
    (staged / "probe.py").write_bytes(PROBE_PATH.read_bytes())
    sha = __import__("hashlib").sha256(PROBE_PATH.read_bytes()).hexdigest()
    masks = ",".join("0" for _ in PROBE.EXPECTED)
    (staged / "progress").write_text(
        f"start {sha}\nlogin\nshell\nverified\nstarted\nreadback {masks}\n{REPORT.PASS}\nexit 0\n",
        encoding="ascii",
    )
    result = REPORT.build_report(staged, 0)
    assert result["status"] == "pass"
    assert result["pref64_commands_committed_and_read_back"] is True
    assert result["ra_packet_observed"] is False
    wrong = tmp_path / "bad-scratch"
    wrong.mkdir()
    (wrong / "probe.py").write_text("print('different')\n", encoding="ascii")
    (wrong / "progress").write_text(
        (staged / "progress").read_text(encoding="ascii"), encoding="ascii"
    )
    with pytest.raises(ValueError, match="probe identity changed"):
        REPORT.build_report(wrong, 0)
    assert not output.exists()


def test_report_cli_writes_allowlisted_readback_and_refuses_overwrite(tmp_path):
    scratch = tmp_path / "scratch"
    output = tmp_path / "capture"
    scratch.mkdir()
    (scratch / "probe.py").write_bytes(PROBE_PATH.read_bytes())
    sha = __import__("hashlib").sha256(PROBE_PATH.read_bytes()).hexdigest()
    masks = ",".join("0" for _ in PROBE.EXPECTED)
    (scratch / "progress").write_text(
        f"start {sha}\nlogin\nshell\nverified\nstarted\nreadback {masks}\n{REPORT.PASS}\nexit 0\n",
        encoding="ascii",
    )
    result = subprocess.run(
        [sys.executable, str(PREF64 / "report.py"), str(scratch), str(output), "0"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert not result.stderr
    assert (output / "running-readback.set").read_text(encoding="ascii") == PROBE.CANDIDATE
    assert (output / "candidate.set").read_text(encoding="ascii") == PROBE.CANDIDATE
    trial = __import__("json").loads((output / "trial.json").read_text(encoding="utf-8"))
    assert trial["status"] == "pass"
    assert trial["ra_packet_observed"] is False
    second = subprocess.run(
        [sys.executable, str(PREF64 / "report.py"), str(scratch), str(output), "0"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert second.returncode == 2


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Expect")
def test_fixed_expect_runner_uses_single_isolated_nic_and_filters_output(tmp_path):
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
print("ROSETTA_ROOT")
assert "/dev/vda" in input("# ")
print("ROSETTA_DISK")
assert "sha256sum" in input("# ")
print("ROSETTA_READY")
assert "timeout 320 python3" in input("# ")
print("unrelated guest text")
print("ROSETTA_STARTED")
print(os.environ["FAKE_RESPONSE"])
print("ROSETTA_EXIT 0")
print("vyos@vyos:~$ ")
"""
    )
    fake.chmod(0o700)
    (tmp_path / "vyos-password").write_text("console-placeholder\n")
    sha = "a" * 64
    readback = ",".join(str(0 if index % 2 == 0 else 1) for index in range(8))
    response = (
        f"ROSETTA_PREF64_READBACK {readback}\n"
        "ROSETTA_PREF64 status=PASS prefixes=6 lengths=32,40,48,56,64,96 explicit_lifetimes=3"
    )
    env = dict(
        os.environ, PATH=str(tmp_path) + os.pathsep + os.environ["PATH"], FAKE_RESPONSE=response
    )
    result = subprocess.run(
        [
            "expect",
            "-f",
            str(ROOT / "lab/vyos/macsec/run.exp"),
            "test.iso",
            str(tmp_path),
            "disk",
            "1000",
            sha,
            "pref64",
        ],
        env=env,
        capture_output=True,
        timeout=6,
        check=False,
    )
    assert result.returncode == 0
    assert not result.stdout and not result.stderr
    assert (tmp_path / "progress").read_text().splitlines() == [
        f"start {sha}",
        "login",
        "shell",
        "verified",
        "started",
        f"readback {readback}",
        "ROSETTA_PREF64 status=PASS prefixes=6 lengths=32,40,48,56,64,96 explicit_lifetimes=3",
        "exit 0",
    ]


def test_runner_registers_pref64_without_network_attachment():
    wrapper = (ROOT / "lab/vyos/run-container.sh").read_text(encoding="utf-8")
    launcher = (ROOT / "lab/vyos/run-container.py").read_text(encoding="utf-8")
    run = (ROOT / "lab/vyos/run.sh").read_text(encoding="utf-8")
    expect = (ROOT / "lab/vyos/macsec/run.exp").read_text(encoding="utf-8")
    assert "pref64)" in run
    assert "|pref64)" in wrapper
    assert '"pref64"' in launcher
    assert 'guest_probe / "report.py"' in launcher
    assert 'Path(__file__).parent / "pref64/validate.py"' in launcher
    assert '"--network",\n            "none"' in launcher
    assert '"--cpus",\n            "1"' in launcher
    assert "pref64} ? 1" in expect
    assert "ROSETTA_PREF64 status=PASS" in expect
    assert "ROSETTA_EXIT %s" in expect
    assert "ROSETTA_EXIT 0" in expect
    assert "{1,59}" in expect
    assert "-netdev user" not in expect and "hostfwd" not in expect


def test_only_the_empty_eth0_parent_may_disappear_when_its_address_is_added():
    empty = ("set", "interfaces", "ethernet", "eth0")
    text = PROBE.CANDIDATE
    assert PROBE.encode_readback(text, [empty]) == PROBE.encode_readback(text, [])
    assert PROBE.encode_readback(" ".join(empty) + "\n" + text, [empty]) == PROBE.encode_readback(
        text, []
    )
    for initial in ([empty[:-1] + ("eth1",)], [empty + ("description", "example")], [empty, empty]):
        with pytest.raises(PROBE.Failed):
            PROBE.encode_readback(text, initial)
    with pytest.raises(PROBE.Failed):
        PROBE.encode_readback("\n".join(text.splitlines()[1:]), [empty])
