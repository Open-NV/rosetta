"""Replay a fake serial console without invoking a VM or touching host interfaces."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from lab.vyos.macsec.report import FAILURES, decode_progress

ROOT = Path(__file__).parents[2]
RUNNER = ROOT / "lab/vyos/macsec/run.exp"
SHA = "1" * 64
START = f"start {SHA}\nlogin\nshell\nverified\nstarted\n"
SUCCESS = (
    "ROSETTA_MACSEC_PROBE status=PASS ping_tx=3 ping_rx=3 "
    "tx_encrypted_delta=4 rx_decrypted_delta=440 "
    "peer_tx_encrypted_delta=4 peer_rx_decrypted_delta=440"
)


def test_allowlisted_result_requires_every_counter():
    report = decode_progress(START + SUCCESS, SHA, 0)
    assert report["status"] == "pass"
    assert report["counters"]["ping_rx"] == 3
    for key, value in report["counters"].items():
        for invalid in ("0", "1", "2", "-1", "3.1", "not_a_counter", "99999999999"):
            with pytest.raises(ValueError):
                decode_progress(
                    START + SUCCESS.replace(f"{key}={value}", f"{key}={invalid}"), SHA, 0
                )


@pytest.mark.parametrize("reason", sorted(FAILURES))
def test_failure_is_never_a_pass(reason):
    message = START + "fail " + reason
    assert decode_progress(message, SHA, 1)["reason"] == reason
    with pytest.raises(ValueError):
        decode_progress(message, SHA, 0)


@pytest.mark.parametrize(
    "progress,rc",
    [
        ("", 1),
        ("start " + SHA, 0),
        (START + SUCCESS, 1),
        (START + "fail config details", 1),
        (START + "fail extra", 1),
        (START + SUCCESS.replace("ping_tx=3", "ping_tx=4"), 0),
        (START + SUCCESS + "\nother", 0),
        (START.replace("login", "other") + SUCCESS, 0),
        (START.replace(SHA, "0" * 64) + SUCCESS, 0),
    ],
)
def test_rejects_truncated_or_unexpected_markers(progress, rc):
    with pytest.raises(ValueError):
        decode_progress(progress, SHA, rc)


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Expect")
@pytest.mark.parametrize(
    "status,code,tail",
    [
        (SUCCESS, 0, SUCCESS),
        ("ROSETTA_MACSEC_PROBE status=FAIL reason=mka_timeout", 1, "fail mka_timeout"),
        ("ROSETTA_MACSEC_PROBE status=FAIL reason=unrecognized", 1, "started"),
        (SUCCESS + " forbidden", 1, "started"),
    ],
)
def test_exact_terminal_contract(tmp_path, status, code, tail):
    _fake_terminal(tmp_path, status, code, tail)


RECOVERY = "PASS 3 3 3 0 3 3 3 252 3 252 4 350 4 350"


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Expect")
@pytest.mark.parametrize(
    "status,code,tail",
    [
        ("ROSETTA_MACSEC_RECOVERY " + RECOVERY, 0, RECOVERY),
        ("ROSETTA_MACSEC_RECOVERY FAIL mka_timeout", 1, "fail mka_timeout"),
        ("ROSETTA_MACSEC_RECOVERY FAIL unrecognized", 1, "started"),
        ("ROSETTA_MACSEC_RECOVERY " + RECOVERY + " arbitrary", 1, "started"),
        ("ROSETTA_MACSEC_RECOVERY " + RECOVERY.replace("3 0", "3 1"), 1, "started"),
        (SUCCESS, 1, "started"),
    ],
)
def test_link_recovery_uses_an_independent_result_contract(tmp_path, status, code, tail):
    _fake_terminal(tmp_path, status, code, tail, "macsec-recovery")


@pytest.mark.parametrize("passed", [True, False])
def test_guest_selects_policy_markers_only(tmp_path, passed):
    lines = ["baseline", "commit initial"]
    if passed:
        lines.extend(["read initial 2:8,1:16,0:16,3:0,4:128", "complete"])
    else:
        lines.append("fail read")
    code = int(not passed)
    console = ["MAC_POLICY ignored PRIVATE-CANARY", *("MAC_POLICY " + value for value in lines)]
    console.append(f"ROSETTA_EXIT {code}")
    expected = "\n".join([*lines, f"exit {code}"])
    _fake_terminal(tmp_path, "\n".join(console), code, expected, "macsec-policy")


def test_vpn_policy_console_only_selects_known_outcomes(tmp_path):
    lines = [
        "baseline",
        "wg match 1:0,0:32",
        "open match 0:32,1:32",
        "role role-rejected",
        "complete",
    ]
    response = ["VPN_RESULT " + line for line in lines]
    response.insert(1, "VPN_RESULT peer PRIVATE-CANARY")
    _fake_terminal(
        tmp_path,
        "\n".join(response + ["ROSETTA_EXIT 0"]),
        0,
        "\n".join(lines + ["exit 0"]),
        "vpn-policy",
    )


def _fake_terminal(tmp_path, status, code, tail, *phases):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(
        f"#!{sys.executable}\n"
        + """
import os, sys
args = sys.argv[1:]
assert sum(arg.startswith("hubport,") for arg in args) == 2
assert args.count("-netdev") == 2
assert all("tap," not in arg and "user," not in arg for arg in args)
input("login: ")
input("Password: ")
root = input("vyos@vyos:~$ ")
assert "sudo -n" in root
assert r"\\nROSETTA_ROOT\\n" in root
print("\\x1b[?2004l\\r")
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
        ["expect", "-f", str(RUNNER), "test.iso", str(tmp_path), "disk", "1000", SHA, *phases],
        env=env,
        capture_output=True,
        timeout=6,
        check=False,
    )
    assert result.returncode == code
    assert not result.stdout and not result.stderr
    assert (tmp_path / "progress").read_text().splitlines() == [
        *START.splitlines(),
        *([] if tail == "started" else tail.splitlines()),
    ]


def test_guest_checksum_command_preserves_the_required_separator(tmp_path):
    """The shell collapses unquoted spaces and would reject a correct probe."""
    import hashlib
    import shlex

    line = next(line for line in RUNNER.read_text().splitlines() if "sha256sum -c -" in line)
    producer = line.split('issue "echo ', 1)[1].split(" | sha256sum -c -", 1)[0]
    digest = hashlib.sha256(b"probe").hexdigest()
    args = shlex.split(producer.replace(r"\"", '"').replace("$sha", digest))
    assert " ".join(args) == digest + "  /run/rosetta.py"
    if shutil.which("sha256sum"):
        (tmp_path / "probe.py").write_bytes(b"probe")
        subprocess.run(
            ["sha256sum", "-c", "-"],
            cwd=tmp_path,
            input=(" ".join(args).replace("/run/rosetta.py", "probe.py") + "\n").encode(),
            check=True,
            capture_output=True,
            timeout=3,
        )


@pytest.mark.parametrize(
    "reason", ["sudo", "copy", "digest", "sudo_timeout", "copy_timeout", "digest_timeout"]
)
def test_boot_failure_cannot_be_reported_as_success(reason):
    lines = START.replace("verified\nstarted", "fail " + reason)
    report = decode_progress(lines, SHA, 1)
    assert report["reason"] == reason and report["last_step"] == "shell"
    with pytest.raises(ValueError):
        decode_progress(lines, SHA, 0)


@pytest.mark.parametrize("attempt", [1, 2])
def test_incomplete_attempt_has_no_counter_claim(attempt):
    import json

    first = json.loads((ROOT / f"fixtures/captures/vyos/macsec/trial-{attempt}.json").read_text())
    assert first["last_step"] == "shell" and first["reason"] == "incomplete"
    assert first["status"] == "fail" and "counters" not in first


def test_third_attempt_did_not_qualify_traffic():
    import json

    record = json.loads((ROOT / "fixtures/captures/vyos/macsec/trial-3.json").read_text())
    assert record["last_step"] == "shell" and record["reason"] == "timeout"
    assert record["status"] == "fail" and "counters" not in record


def test_verified_disk_is_not_a_started_probe():
    import json

    fourth = json.loads((ROOT / "fixtures/captures/vyos/macsec/trial-4.json").read_text())
    assert fourth["last_step"] == "verified" and fourth["reason"] == "incomplete"
    assert "counters" not in fourth
    before_launch = START.removesuffix("started\n")
    assert decode_progress(before_launch, SHA, 1)["last_step"] == "verified"
    with pytest.raises(ValueError):
        decode_progress(before_launch + SUCCESS, SHA, 0)


def test_fifth_trial_failed_before_any_config_or_key_material():
    import json

    record = json.loads((ROOT / "fixtures/captures/vyos/macsec/trial-5.json").read_text())
    assert record["last_step"] == "started" and record["reason"] == "preflight"
    assert record["status"] == "fail" and "counters" not in record


def test_seventh_trial_did_not_establish_encrypted_traffic():
    import json

    record = json.loads((ROOT / "fixtures/captures/vyos/macsec/trial-7.json").read_text())
    assert record["reason"] == "ping"
    assert record["last_step"] == "started" and record["status"] == "fail"
    assert "counters" not in record


def test_eighth_trial_has_no_verified_counter_sample():
    import json

    record = json.loads((ROOT / "fixtures/captures/vyos/macsec/trial-8.json").read_text())
    assert record["reason"] == "ping"
    assert record["last_step"] == "started" and record["status"] == "fail"
    assert "counters" not in record


def test_trial_nine_has_bidirectional_software_counter_evidence():
    import json

    from lab.vyos.macsec.report import COLUMNS, ISO, ISO_SHA

    record = json.loads((ROOT / "fixtures/captures/vyos/macsec/trial-9.json").read_text())
    assert record["status"] == "pass" and record["last_step"] == "started"
    assert record["iso"] == ISO and record["iso_sha256"] == ISO_SHA
    assert record["minisign_verified"] is True
    assert (
        record["probe_sha256"] == "4331134695f566cd6f271407a34c41d6bf5483290ea9186b5338663befe328b7"
    )
    assert record["counters"] == dict(zip(COLUMNS, (3, 3, 4, 316, 4, 258), strict=True))
    line = "ROSETTA_MACSEC_PROBE status=PASS " + " ".join(
        f"{key}={record['counters'][key]}" for key in COLUMNS
    )
    decoded = decode_progress(
        START.replace(SHA, record["probe_sha256"]) + line, record["probe_sha256"], 0
    )
    assert decoded == {k: v for k, v in record.items() if k != "capture_time_utc"}


def test_role_probe_filters_the_private_console(tmp_path):
    lines = [
        "baseline",
        "open match 1:0",
        "role unchanged 1:0",
        "withauth match 1:0",
        "restored match 1:0",
        "complete",
    ]
    response = ["VPN_RESULT " + line for line in lines]
    response.insert(1, "VPN_RESULT withauth PRIVATE-CANARY")
    _fake_terminal(
        tmp_path,
        "\n".join(response + ["ROSETTA_EXIT 0"]),
        0,
        "\n".join(lines + ["exit 0"]),
        "vpn-role",
    )


def test_packet_monitor_console_discards_unrelated_output(tmp_path):
    lines = [
        "ready",
        "live-a counts 3 2 6 0",
        "live-b counts 3 2 4 0",
        "file-a counts 3 2 6 0",
        "file-b counts 3 2 4 0",
        "cleaned",
    ]
    markers = ["MONITOR " + line for line in lines]
    markers.insert(1, "MONITOR live-a PRIVATE-CANARY")
    _fake_terminal(
        tmp_path,
        "\n".join(markers + ["ROSETTA_EXIT 0"]),
        0,
        "\n".join(lines + ["exit 0"]),
        "packet-monitor",
    )
