"""Scoped RIPv2 filters, timers, and guest evidence. Never boot a guest here."""

import hashlib
import io
import json
import os
import shlex
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from lab.vyos.rip import bundle, probe, report
from opennv_rosetta import check_device, parse, translate
from opennv_rosetta.model import ROOT, ConfigError

LAB = Path(__file__).resolve().parents[2] / "lab/vyos"
CANDIDATE = (LAB / "rip/candidate.set").read_text()
RUNNER = LAB / "macsec/run.exp"
SHA = "e" * 64
START = f"start {SHA}\nlogin\nshell\nverified\nstarted\n"
MASKS = ",".join(["0"] * 25)


def test_candidate_is_a_complete_typed_partner_profile():
    assert CANDIDATE == probe.CANDIDATE
    model = parse("vyos", CANDIDATE)
    assert model == parse("vyos", translate("vyos", model))
    process = model[ROOT]["rip"]["rip-process"][0]
    assert (
        process["update"] == 10
        and process["timeout"] == 180
        and process["garbage-collection"] == 120
    )
    (link,) = process["rip-interface"]
    assert (link["name"], link["distribute-list-in"], link["distribute-list-out"]) == (
        "eth0",
        "PARTNER-IN",
        "PARTNER-OUT",
    )
    assert check_device("vyos", CANDIDATE).candidate.passed
    assert len(probe.EXPECTED) == 25
    assert report.decode_readback(probe.encode_readback(CANDIDATE, [])) == CANDIDATE


@pytest.mark.parametrize("direction", ["in", "out"])
@pytest.mark.parametrize("scope", ["", "interface eth0 "])
def test_missing_filters_and_wrong_address_family_are_unresolved(direction, scope):
    line = f"set protocols rip distribute-list {scope}prefix-list {direction} 'PARTNER-IN'\n"
    data = parse("vyos", line)
    assert data == parse("vyos", translate("vyos", data))
    assert "rip-prefix-list" in {r.code for r in check_device("vyos", line).candidate.unresolved}
    assert parse("vyos", line + line) == data
    with pytest.raises(ConfigError):
        parse("vyos", line + line.replace("PARTNER-IN", "OTHER"))
    with pytest.raises(ConfigError):
        parse("vyos", line.replace("rip ", "ripng "))
    with pytest.raises(ConfigError):
        translate("ios", data)


@pytest.mark.parametrize("timer", ["update", "timeout", "garbage-collection"])
@pytest.mark.parametrize("value", [5, 2147483647])
def test_rip_seconds_boundaries(timer, value):
    source = f"set protocols rip timers {timer} '{value}'\n"
    assert translate("vyos", parse("vyos", source)) == source


@pytest.mark.parametrize(
    "tail",
    [
        "timers update 0",
        "timers timeout 4",
        "timers garbage-collection 2147483648",
        "timers update -1",
        "timers update 30 after",
        "distribute-list prefix-list in INVALID!",
        "distribute-list interface eth0 prefix-list in BAD/NAME",
        "distribute-list interface eth0 prefix-list both LAB",
        "distribute-list prefix-list out",
        "distribute-list interface eth0 prefix-list out",
        "passive-interface eth0 extra",
    ],
)
def test_unsupported_native_shapes(tail):
    with pytest.raises(ConfigError):
        parse("vyos", "set protocols rip " + tail + "\n")


@pytest.mark.parametrize("mutation", ["extra", "missing", "repeated", "changed", "default-drift"])
def test_reject_unexpected_config_before_export(mutation):
    baseline = ["set system host-name 'private'"]
    source = baseline + CANDIDATE.splitlines()
    if mutation == "extra":
        source.append("set system login user private")
    if mutation == "missing":
        source.pop()
    if mutation == "repeated":
        source.append(source[1])
    if mutation == "changed":
        source[-1] = source[-1].replace("120", "125")
    if mutation == "default-drift":
        source.pop(0)
    with pytest.raises(probe.Failed):
        probe.encode_readback("\n".join(source), [tuple(shlex.split(line)) for line in baseline])


@pytest.mark.parametrize(
    "prefix,rows,reason",
    [
        (probe.DENY, [{}], "denied_route"),
        (probe.ACCEPT, [{"gateway": "192.0.2.2", "dev": "eth3"}], "wrong_next_hop"),
        (probe.ACCEPT, [{"gateway": "192.0.2.1", "dev": "eth0"}], "wrong_next_hop"),
        (probe.ACCEPT, [{}, {}], "wrong_next_hop"),
    ],
)
def test_wrong_or_denied_route_cannot_pass(monkeypatch, prefix, rows, reason):
    monkeypatch.setattr(probe, "routes", lambda p: rows if p == prefix else [])
    with pytest.raises(probe.Failed) as exc:
        probe.learned()
    assert exc.value.reason == reason


def test_parent_observes_import_and_withdrawal_before_exit(monkeypatch):
    child = SimpleNamespace(stdin=io.BytesIO(), stdout=io.BytesIO(), wait=lambda timeout: 0)
    events = iter([b"STARTED", b"EXPORT_VERIFIED", None, None, b"WITHDRAWN", b"DONE"])
    states = iter([True, True, True, True, False, False, False, False])
    monkeypatch.setattr(probe, "child_event", lambda *args: next(events))
    monkeypatch.setattr(probe, "learned", lambda: next(states))
    monkeypatch.setattr(probe.time, "sleep", lambda s: None)
    probe.exchange(child)
    assert child.stdin.getvalue() == b"WITHDRAW\nEXIT\n"
    assert list(states) == list(events) == []


def test_staged_archive_owned_and_report_binds_digest(tmp_path):
    markers = START + "readback " + MASKS + "\n"
    packed = bundle.archive()
    assert packed == bundle.archive()
    with zipfile.ZipFile(io.BytesIO(packed)) as z:
        assert z.namelist() == ["__main__.py", "rip_peer.py"]
        assert z.read("__main__.py") == (LAB / "rip/probe.py").read_bytes()
    digest = hashlib.sha256(packed).hexdigest()
    (tmp_path / "probe.py").write_bytes(packed)
    (tmp_path / "progress").write_text((markers + "pass\n").replace(SHA, digest))
    outcome, native = report.evidence(tmp_path, 0)
    assert outcome["status"] == "pass"
    assert all(outcome["observations"].values())
    assert [tuple(shlex.split(line)) for line in native.splitlines()] == probe.EXPECTED
    assert not outcome["packet_forwarding_tested"]
    (tmp_path / "progress").write_text((markers + "fail denied_route\n").replace(SHA, digest))
    failure, observed = report.evidence(tmp_path, 1)
    assert failure["observations"] == {} and native == observed and failure["status"] == "fail"
    (tmp_path / "probe.py").write_bytes(packed + b"change")
    with pytest.raises(ValueError):
        report.evidence(tmp_path, 1)


@pytest.mark.parametrize(
    "tail,rc",
    [
        ("pass", 0),
        ("readback " + MASKS, 0),
        ("readback " + MASKS + "\npass", 1),
        ("fail unrecognized", 1),
        ("readback " + MASKS + ",0\npass", 0),
        ("readback 999," + MASKS[2:] + "\npass", 0),
        ("readback " + MASKS + "\npass\npass", 0),
        ("readback " + MASKS + "\nfail denied_route", 0),
    ],
)
def test_unknown_truncated_or_conflicting_markers_rejected(tail, rc):
    with pytest.raises(ValueError):
        report.decode_progress(START + tail, SHA, rc)


@pytest.mark.skipif(not shutil.which("expect"), reason="Expect unavailable")
@pytest.mark.parametrize(
    "status,code,tail",
    [
        ("ROSETTA_RIP_READBACK " + MASKS + "\nROSETTA_RIP PASS", 0, "readback " + MASKS + "\npass"),
        ("ROSETTA_RIP FAIL denied_route", 1, "fail denied_route"),
        ("ROSETTA_RIP FAIL invalid", 1, "fail internal"),
    ],
)
def test_closed_serial_protocol_and_guest_only_hubs(tmp_path, status, code, tail):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(
        f"#!{sys.executable}\n"
        + """
import os, sys
args = sys.argv[1:]
assert [arg for arg in args if arg.startswith("hubport,")] == [f"hubport,id=net{i},hubid={hub}" for i,hub in enumerate([0,0,2,3])]
assert args.count("-netdev") == 4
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
        ["expect", "-f", str(RUNNER), "test.iso", str(tmp_path), "disk", "1000", SHA, "rip"],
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


@pytest.mark.parametrize(
    "reason", sorted(probe.PEER_FAILURES) + ["untrusted response", "ip_inspection_failed extra"]
)
def test_peer_diagnostics_are_bounded_even_for_bad_worker_output(monkeypatch, reason):
    child = SimpleNamespace(stdout=io.BytesIO(f"FAIL {reason}\n".encode("ascii")))
    monkeypatch.setattr(probe.select, "select", lambda *args: ([child.stdout], [], []))
    with pytest.raises(probe.Failed) as failure:
        probe.child_event(child, 1)
    expected = reason if reason in probe.PEER_FAILURES else "peer_failed"
    assert failure.value.reason == expected
    assert expected in RUNNER.read_text().split("ROSETTA_RIP FAIL (", 1)[1].split(")", 1)[0].split(
        "|"
    )


def test_isolated_archive_prints_a_fresh_serial_line_before_startup(tmp_path):
    archive = tmp_path / "probe.py"
    archive.write_bytes(bundle.archive())
    # A path outside /run always fails before any guest command or configuration.
    result = subprocess.run([sys.executable, "-I", str(archive)], capture_output=True, timeout=10)
    assert result.returncode == 1
    assert result.stdout == b"\nROSETTA_STARTED\nROSETTA_RIP FAIL preflight\n"
    assert not result.stderr


def test_first_iso_trial_did_not_confirm_a_guest_probe_or_config():
    trial = LAB.parents[1] / "fixtures/captures/vyos/rip/trial-1"
    result = json.loads((trial / "trial.json").read_text())
    assert result["status"] == "fail" and result["reason"] == "incomplete"
    assert result["last_step"] == "verified"
    assert (
        result["archive_sha256"]
        == "e175c9ce79d8af918dce1d704dd34104b003aad9280a059ed486838bb11804cd"
    )
    assert (
        result["candidate_sha256"]
        == hashlib.sha256((trial / "candidate.set").read_bytes()).hexdigest()
    )
    assert result["readback_statements"] == 0
    assert result["observations"] == {}
    assert not (trial / "running-readback.set").exists()


def test_second_iso_trial_matches_archive_and_ethernet_policy():
    trial = LAB.parents[1] / "fixtures/captures/vyos/rip/trial-2"
    result = json.loads((trial / "trial.json").read_text())
    assert result["archive_sha256"] == hashlib.sha256(bundle.archive()).hexdigest()
    assert result["iso"] == {
        "name": report.ISO,
        "sha256": report.ISO_SHA,
        "signature_verified": True,
    }
    assert result["status"] == "pass" and result["last_step"] == "complete"
    assert result["observations"] == dict.fromkeys(report.CLAIMS, True)
    assert result["readback_statements"] == 25
    for attr in ("authentication", "packet_forwarding", "independent_router_interoperability"):
        assert result[attr + "_tested"] is False
    assert (trial / "candidate.set").read_text() == CANDIDATE
    assert result["candidate_sha256"] == hashlib.sha256(CANDIDATE.encode()).hexdigest()
    running = (trial / "running-readback.set").read_text()
    assert len(running.splitlines()) == 25
    assert parse("vyos", CANDIDATE) == parse("vyos", running)
    assert check_device("vyos", CANDIDATE, readback=running).passed_offline_checks
