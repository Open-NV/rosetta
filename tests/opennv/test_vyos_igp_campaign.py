from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
FIXTURE = ROOT / "fixtures/captures/vyos/igp"
MULTICAST_FIXTURE = ROOT / "fixtures/captures/vyos/multicast"
FIXTURES = {
    "igp": FIXTURE,
    "multicast": MULTICAST_FIXTURE,
    "discovery": MULTICAST_FIXTURE.parent / "discovery",
    "wan": MULTICAST_FIXTURE.parent / "wan",
    "links": MULTICAST_FIXTURE.parent / "links",
}
COUNTS = {"igp": 21, "multicast": 21, "discovery": 11, "wan": 11, "links": 13}
SANITIZER = ROOT / "lab/vyos/sanitize-config-capture.py"
RUNNER = ROOT / "lab/vyos/run-vyos-config.exp"


def _candidate(phase: str = "igp") -> str:
    return (FIXTURES[phase] / "candidate.set").read_text(encoding="utf-8")


def _readback(
    lines: list[str], phase: str = "igp", *, version: str = "VyOS 2026.12.24-0014-rolling"
) -> str:
    tag = phase.upper()
    return "\n".join(
        [
            f"ROSETTA_{tag}_INITIAL_START",
            "show configuration commands",
            f"ROSETTA_{tag}_INITIAL_END",
            f"Version: {version}",
            f"ROSETTA_{tag}_READBACK_START",
            "show configuration commands",
            *lines,
            f"ROSETTA_{tag}_READBACK_END",
            "",
        ]
    )


def _sanitize(scratch: Path, capture: Path, phase: str = "igp") -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SANITIZER), str(scratch), str(capture), phase],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )


def test_igp_candidate_has_typed_roundtrip_and_pinned_paths():
    candidate = _candidate()
    case = json.loads((FIXTURE / "cases.json").read_text(encoding="utf-8"))[0]
    expected = json.loads((FIXTURE / "expected.json").read_text(encoding="utf-8"))
    assert set(case) == {"id", "feature", "source", "assumption", "native"}
    assert case["native"] + "\n" == candidate
    assert case["source"] == "https://docs.vyos.io/en/rolling/configuration/protocols/bfd.html"
    assert "passive level-2" in case["assumption"] and "BFD session state" in case["assumption"]
    assert len(require_valid(candidate).commands) == 21
    assert all(line.startswith("set ") and line.isprintable() for line in candidate.splitlines())
    assert not any(
        token in candidate.lower() for token in ("password", "secret", "key ", "delete ", "run ")
    )
    model = parse("vyos", candidate)
    assert model == expected
    assert parse("vyos", translate("vyos", model)) == model
    settings = model["opennv-rosetta:device"]["routing"]["bfd"]["setting"]
    peers = {row["peer"]: row for row in settings if row["kind"] == "peer-session"}
    assert set(peers) == {"192.0.2.2", "2001:db8:19::2"}
    assert peers["192.0.2.2"]["source-address"] == "192.0.2.1"
    assert peers["2001:db8:19::2"]["source-address"] == "2001:db8:19::1"
    assert peers["2001:db8:19::2"]["source-interface"] == "eth0"
    assert all(row["profile-name"] == "LAB-FAST" for row in peers.values())


def test_multicast_candidate_has_typed_roundtrip_and_pinned_paths():
    candidate = _candidate("multicast")
    assert len(require_valid(candidate).commands) == COUNTS["multicast"]
    assert all(line.startswith("set ") and line.isprintable() for line in candidate.splitlines())
    assert not any(
        token in candidate.lower() for token in ("password", "secret", "key ", "delete ", "run ")
    )
    model = parse("vyos", candidate)
    assert parse("vyos", translate("vyos", model)) == model


@pytest.mark.parametrize("phase", list(FIXTURES))
def test_sanitizer_accepts_complete_scoped_readback(tmp_path, phase):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    candidate = _candidate(phase)
    (scratch / f"{phase}.set").write_text(candidate, encoding="utf-8")
    (scratch / f"{phase}.raw.txt").write_text(
        _readback(candidate.splitlines(), phase), encoding="utf-8"
    )

    result = _sanitize(scratch, capture, phase)
    assert result.returncode == 0, result.stderr
    assert not (scratch / f"{phase}.raw.txt").exists()
    assert (capture / "running-readback.set").read_text(encoding="utf-8") == candidate
    provenance = json.loads((capture / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["phase"] == phase
    assert provenance["readback_statement_count"] == COUNTS[phase]
    if phase == "igp":
        assert provenance["bfd_session_state_asserted"] is False
        assert provenance["isis_adjacency_state_asserted"] is False
    elif phase == "links":
        assert not provenance["ldp_adjacency_asserted"]
        assert not provenance["label_forwarding_asserted"]
        assert not provenance["source_validation_enforcement_asserted"]
        assert not provenance["physical_link_detection_asserted"]
    elif phase == "wan":
        assert not provenance["route_exchange_asserted"]
        assert not provenance["tag_forwarding_asserted"]
    elif phase == "discovery":
        assert not provenance["cdp_exchange_asserted"]
        assert not provenance["pvlan_isolation_asserted"]
        assert not provenance["pim_adjacency_asserted"]
    else:
        assert provenance["multicast_forwarding_asserted"] is False
        assert provenance["rip_adjacency_asserted"] is False


@pytest.mark.parametrize(
    "mutation",
    [
        "missing",
        "duplicate",
        "unexpected-protocol",
        "unexpected-interface",
        "wrong-version",
        "bad-marker",
    ],
)
@pytest.mark.parametrize("phase", list(FIXTURES))
def test_sanitizer_fails_closed(tmp_path, mutation, phase):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    candidate = _candidate(phase)
    expected = candidate.splitlines()
    source = _readback(expected, phase)
    if mutation == "missing":
        source = _readback(expected[:-1], phase)
    elif mutation == "duplicate":
        source = _readback(expected + [expected[-1]], phase)
    elif mutation == "unexpected-protocol":
        source = _readback(expected + ["set protocols isis log-adjacency-changes"], phase)
    elif mutation == "unexpected-interface":
        source = _readback(expected + ["set interfaces ethernet eth0 mtu 1400"], phase)
    elif mutation == "wrong-version":
        source = _readback(expected, phase, version="VyOS 2026.12.23-0014-rolling")
    else:
        source = source.replace(f"ROSETTA_{phase.upper()}_READBACK_END", "BAD_END")
    (scratch / f"{phase}.set").write_text(candidate, encoding="utf-8")
    raw = scratch / f"{phase}.raw.txt"
    raw.write_text(source, encoding="utf-8")

    result = _sanitize(scratch, capture, phase)
    assert result.returncode != 0
    assert not capture.exists()
    assert raw.exists()


FAKE_CONSOLE = r"""#!/usr/bin/env python3
import os
import sys

def prompt(label):
    print(label, end="", flush=True)
    return input()

case = os.environ["VYOS_CAMPAIGN_CASE"]
phase = os.environ["VYOS_CAMPAIGN_PHASE"]
assert prompt("VYOS login: ") == "vyos"
assert prompt("Password: ") == "DO_NOT_EXPORT"
op, cfg = "vyos@unit:~$ ", "vyos@unit# "
assert prompt(op) == "set terminal length 0"
assert prompt(op) == "show configuration commands"
print("set interfaces ethernet eth0 hw-id '02:00:00:00:00:42'")
assert prompt(op) == "configure"
candidate = [line for line in open(os.environ["VYOS_CANDIDATE"], encoding="utf-8").read().splitlines() if line]
for line in candidate:
    assert prompt(cfg) == line
    reject_prefix = {"igp":"set protocols bfd profile","multicast":"set protocols pim ","discovery":"set protocols pim6 ","wan":"set protocols ripng ","links":"set protocols mpls "}[phase]
    if case == "reject-command" and line.startswith(reject_prefix):
        print("Invalid command")
        raise SystemExit(8)
assert prompt(cfg) == "commit"
if case == "reject-commit":
    print("Commit failed")
    raise SystemExit(8)
assert prompt(cfg) == "run show version"
print("Version: VyOS 2026.12.24-0014-rolling")
assert prompt(cfg) == "exit"
assert prompt(op) == "show configuration commands"
lines = candidate[:-1] if case == "missing" else list(candidate)
if case == "duplicate":
    lines.append(lines[-1])
if case == "unexpected":
    lines.append("set protocols isis log-adjacency-changes")
print("set interfaces ethernet eth0 hw-id '02:00:00:00:00:42'")
for line in lines:
    print(line)
assert prompt(op) == "sudo poweroff"
"""


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
@pytest.mark.parametrize("phase", list(FIXTURES))
@pytest.mark.parametrize(
    "case", ["success", "reject-command", "reject-commit", "missing", "duplicate", "unexpected"]
)
def test_expect_runner_and_sanitizer(tmp_path, case, phase):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(FAKE_CONSOLE, encoding="utf-8")
    fake.chmod(0o700)
    (tmp_path / "vyos-password").write_text("DO_NOT_EXPORT", encoding="utf-8")
    shutil.copyfile(FIXTURES[phase] / "candidate.set", tmp_path / f"{phase}.set")
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "unused.iso", str(tmp_path), phase],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "VYOS_CANDIDATE": str(FIXTURES[phase] / "candidate.set"),
            "VYOS_CAMPAIGN_CASE": case,
            "VYOS_CAMPAIGN_PHASE": phase,
        },
        capture_output=True,
        text=True,
        timeout=8,
    )
    assert "DO_NOT_EXPORT" not in result.stdout + result.stderr
    assert result.returncode == int(case in {"reject-command", "reject-commit"})
    capture = tmp_path / "capture"
    sanitized = _sanitize(tmp_path, capture, phase)
    passed = case == "success"
    assert sanitized.returncode == int(not passed)
    assert (tmp_path / f"{phase}.raw.txt").exists() != passed
    if passed:
        assert (capture / "running-readback.set").read_text(encoding="utf-8") == _candidate(phase)
        provenance = json.loads((capture / "provenance.json").read_text(encoding="utf-8"))
        assert provenance["phase"] == phase
        assert provenance["readback_statement_count"] == COUNTS[phase]
    else:
        assert not capture.exists()


@pytest.mark.parametrize("phase", list(FIXTURES))
@pytest.mark.parametrize(
    "condition", ["boot-conflict", "identity-change", "malformed-initial", "nested-whitespace"]
)
def test_initial_and_final_scope(tmp_path, condition, phase):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    candidate = _candidate(phase)
    lines = candidate.splitlines()
    initial = ""
    if condition == "boot-conflict":
        initial = lines[0]
    if condition == "identity-change":
        initial = "set interfaces ethernet eth0 hw-id 02:00:00:00:00:42"
        lines.append("set interfaces ethernet eth0 hw-id 02:00:00:00:00:43")
    if condition == "nested-whitespace":
        lines.append("set   protocols   isis log-adjacency-changes")
    source = _readback(lines, phase).replace(
        f"ROSETTA_{phase.upper()}_INITIAL_END", initial + f"\nROSETTA_{phase.upper()}_INITIAL_END"
    )
    if condition == "malformed-initial":
        source = source.replace(f"ROSETTA_{phase.upper()}_INITIAL_START", "")
    (scratch / f"{phase}.set").write_text(candidate)
    (scratch / f"{phase}.raw.txt").write_text(source)
    assert _sanitize(scratch, capture, phase).returncode != 0
    assert not capture.exists()


def test_shell_forwards_igp_to_the_configuration_runner():
    shell = (ROOT / "lab/vyos/run-container.sh").read_text()
    lines = shell.splitlines()
    assert any(
        "igp" in label.strip().removesuffix(")").split("|")
        and 'run-vyos-config.exp "$iso" /scratch "$1"' in command
        for label, command in zip(lines, lines[1:])
    )
    assert 'run-vyos-config.exp "$iso" /scratch "$1"' in shell


def test_igp_first_trial_is_path_valid_but_fails_ipv6_bfd_validation():
    rejected = (FIXTURE / "rejected-interface-only.set").read_text()
    assert len(require_valid(rejected).commands) == 20
    assert rejected == _candidate().replace(
        "set protocols bfd peer 2001:db8:19::2 source address 2001:db8:19::1\n", ""
    )
    with pytest.raises(ConfigError, match="source address"):
        parse("vyos", rejected)


def test_vyos_bfd_link_local_requires_source_address_and_interface():
    base = "set protocols bfd peer fe80::2 source "
    address = base + "address fe80::1\n"
    with pytest.raises(ConfigError, match="source interface"):
        parse("vyos", address)
    model = parse("vyos", address + base + "interface eth0\n")
    assert parse("vyos", translate("vyos", model)) == model


def test_verified_igp_capture_replays_and_rejects_semantic_drift():
    import shlex

    from opennv_rosetta import check_device

    readback = (FIXTURE / "running-readback.set").read_text()
    info = json.loads((FIXTURE / "provenance.json").read_text())
    assert info["guest_version"] == "VyOS 2026.12.24-0014-rolling"
    assert info["phase"] == "igp"
    assert info["minisign_verified"] and info["commit_readback_confirmed"]
    assert info["iso_sha256"] == (FIXTURE / "vyos-iso.sha256").read_text().split()[0]
    assert info["readback_statement_count"] == len(require_valid(readback).commands) == 21
    assert not info["bfd_session_state_asserted"] and not info["isis_adjacency_state_asserted"]
    assert [shlex.split(x) for x in readback.splitlines()] == [
        shlex.split(x) for x in _candidate().splitlines()
    ]
    assert parse("vyos", readback) == json.loads((FIXTURE / "expected.json").read_text())
    result = check_device("vyos", _candidate(), readback=readback)
    assert result.passed_offline_checks and result.comparison == "equivalent-model"
    for current, altered in [("receive '300'", "receive '500'"), ("metric '100'", "metric '101'")]:
        drift = check_device("vyos", _candidate(), readback=readback.replace(current, altered))
        assert not drift.passed_offline_checks and drift.comparison == "different"


@pytest.mark.parametrize("initial_count,final_count", [(1, 1), (0, 1), (1, 0), (1, 2), (2, 1)])
def test_bare_loopback_must_be_unchanged_before_exclusion(tmp_path, initial_count, final_count):
    phase = "multicast"
    capture = tmp_path / "sanitized"
    candidate = _candidate(phase)
    bare = "set interfaces loopback lo"
    lines = candidate.splitlines() + [bare] * final_count
    marker = "ROSETTA_MULTICAST_INITIAL_END"
    source = _readback(lines, phase).replace(marker, (bare + "\n") * initial_count + marker)
    (tmp_path / "multicast.set").write_text(candidate)
    (tmp_path / "multicast.raw.txt").write_text(source)
    result = _sanitize(tmp_path, capture, phase)
    if initial_count == final_count == 1:
        assert result.returncode == 0
        assert (capture / "running-readback.set").read_text() == candidate
    else:
        assert result.returncode != 0
        assert not capture.exists()


def test_links_real_capture_matches_scoped_intent_and_has_no_packet_claims():
    phase = "links"
    path = FIXTURES[phase]
    candidate = _candidate(phase)
    actual = (path / "running-readback.set").read_text()
    assert len(require_valid(actual).commands) == len(require_valid(candidate).commands) == 13
    model = parse("vyos", candidate)
    assert model == parse("vyos", actual) == parse("vyos", translate("vyos", model))
    device = model["opennv-rosetta:device"]
    eth0 = next(row["config"] for row in device["interfaces"]["interface"] if row["name"] == "eth0")
    assert eth0["urpf"]["ipv4"]["mode"] == "strict"
    assert eth0["urpf"]["ipv6"]["mode"] == "loose"
    assert eth0["ethernet"]["disable-link-detect"] is True
    assert device["mpls"]["maximum-ttl"] == 32
    assert device["mpls"]["router-id"] == device["mpls"]["transport-address"] == "192.0.2.60"
    assert {i["name"] for i in device["mpls"]["interface"] if i["ldp-enabled"]} == {"eth0", "lo"}
    info = json.loads((path / "provenance.json").read_text())
    assert info["commit_readback_confirmed"] and info["minisign_verified"]
    assert info["phase"] == phase and info["readback_statement_count"] == 13
    assert info["container_limits"]["network"] == "none" and info["guest_resources"]["vcpus"] == 1
    assert not info["ldp_adjacency_asserted"] and not info["label_forwarding_asserted"]
    assert not info["source_validation_enforcement_asserted"]
