"""Simulate two commits and prove prompt/echo boundaries without a lab."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, inspect, parse, translate
from opennv_rosetta.vyos_paths import require_valid, validate

BASE = Path(__file__).parents[2]
RUNNER = BASE / "lab/vyos"
FIXTURES = BASE / "fixtures/captures/vyos"
PHASES = ("routing", "services")
POLICY = FIXTURES / "policy"
CONSOLE = r"""#!/usr/bin/env python3
import os
import sys

def prompt(label):
    print(label, end="", flush=True)
    return input()

assert prompt("VYOS login: ") == "vyos"
assert prompt("Password: ") == "DO_NOT_EXPORT"
op, cfg = "vyos@unit:~$ ", "vyos@unit# "
assert prompt(op) == "set terminal length 0"
case = os.environ["VYOS_CASE"]
lines = []
for phase in range(2):
    assert prompt(op) == "configure"
    while True:
        line = prompt(cfg)
        if line == "commit":
            break
        assert line.startswith("set ")
        if phase == 1 and case=="invalid-value" and "icmpv6 type-name" in line:
            print("Invalid value\nValue validation failed\nSet failed")
            prompt(cfg)
            sys.exit(8)
        lines.append(line)
    if phase == 1 and case=="reject":
        print("Commit failed")
        prompt(cfg)
        sys.exit(8)
    assert prompt(cfg) == "run show version"
    print("Version: VyOS 2026.12.24-0014-rolling")
    assert prompt(cfg) == "exit"
    assert prompt(op) == "show configuration commands"
    print("set system login user test full-name DO_NOT_EXPORT")
    for line in (lines[:-1] if phase==1 and case=="missing" else lines):
        print(line)
    if phase==1 and case=="duplicate":
        print(lines[-1])
assert prompt(op) == "sudo poweroff"
"""


def test_combined_vyos_candidate():
    source = "".join((FIXTURES / phase / "candidate.set").read_text() for phase in PHASES)
    assert len(require_valid(source).commands) == 68
    expected = parse("vyos", source)
    output = translate("vyos", expected)
    assert parse("vyos", output) == expected
    assert len(require_valid(output).commands) == 68


def test_policy_candidate_preflight_and_expected_model():
    source = (POLICY / "candidate.set").read_text()
    cases = json.loads((POLICY / "cases.json").read_text())
    expected = json.loads((POLICY / "expected.json").read_text())
    assert len(require_valid(source).commands) == 34
    assert all(line.startswith("set policy ") for line in source.splitlines())
    assert "set protocols bgp neighbor" not in source
    assert all(case["source"].startswith("https://docs.vyos.io/") for case in cases)
    assert "\n".join(case["native"] for case in cases) + "\n" == source
    model = parse("vyos", source)
    assert model == expected
    assert parse("vyos", translate("vyos", model)) == expected
    assert len(require_valid(translate("vyos", model)).commands) == 34


def test_policy_live_capture_readback_and_typed_roundtrip():
    candidate = (POLICY / "candidate.set").read_text()
    readback = (POLICY / "running-readback.set").read_text()
    cases = json.loads((POLICY / "cases.json").read_text())
    provenance = json.loads((POLICY / "provenance.json").read_text())
    digest = (POLICY / "vyos-iso.sha256").read_text().split()[0]

    assert "\n".join(case["native"] for case in cases) + "\n" == candidate
    assert provenance["phase"] == "policy"
    assert provenance["minisign_verified"] is True
    assert provenance["commit_readback_confirmed"] is True
    assert provenance["readback_statement_count"] == 34
    assert provenance["iso_sha256"] == digest
    assert len(require_valid(candidate).commands) == 34
    assert len(require_valid(readback).commands) == 34

    expected = parse("vyos", candidate)
    observed = parse("vyos", readback)
    assert observed == expected
    assert parse("vyos", translate("vyos", observed)) == observed


POLICY_CONSOLE = r"""#!/usr/bin/env python3
import os
import sys

def prompt(label):
    print(label, end="", flush=True)
    return input()

assert prompt("VYOS login: ") == "vyos"
assert prompt("Password: ") == "DO_NOT_EXPORT"
op, cfg = "vyos@unit:~$ ", "vyos@unit# "
assert prompt(op) == "set terminal length 0"
case = os.environ["VYOS_POLICY_CASE"]
assert prompt(op) == "configure"
lines = []
while True:
    line = prompt(cfg)
    if line == "commit":
        break
    assert line.startswith("set policy ")
    if case == "invalid-value" and "LAB-V6-OUT" in line and "ge 56" in line:
        print("Invalid value\nValue validation failed\nSet failed")
        print(cfg, end="", flush=True)
        sys.exit(8)
    lines.append(line)
if case == "reject":
    print("Commit failed")
    print(cfg, end="", flush=True)
    sys.exit(8)
print(cfg, end="", flush=True)
assert prompt(cfg) == "run show version"
print("Version: VyOS 2026.12.24-0014-rolling")
assert prompt(cfg) == "exit"
assert prompt(op) == "show configuration commands"
print("set system login user synthetic full-name DO_NOT_EXPORT")
for line in (lines[:-1] if case == "missing" else lines):
    print(line)
if case == "duplicate":
    print(lines[-1])
assert prompt(op) == "sudo poweroff"
"""


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
@pytest.mark.parametrize("case", ["success", "reject", "invalid-value", "missing", "duplicate"])
def test_policy_campaign_with_synthetic_console(tmp_path, case):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(POLICY_CONSOLE)
    fake.chmod(0o700)
    (tmp_path / "vyos-password").write_text("DO_NOT_EXPORT")
    shutil.copyfile(POLICY / "candidate.set", tmp_path / "policy.set")
    result = subprocess.run(
        ["expect", "-f", str(RUNNER / "run-vyos-policy.exp"), "unused.iso", str(tmp_path)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "VYOS_POLICY_CASE": case,
        },
        capture_output=True,
        text=True,
        timeout=8,
    )
    assert "DO_NOT_EXPORT" not in result.stdout + result.stderr
    assert result.returncode == int(case in {"reject", "invalid-value"}), result.stderr
    capture = tmp_path / "capture"
    sanitized = subprocess.run(
        [
            sys.executable,
            str(RUNNER / "sanitize-policy-capture.py"),
            str(tmp_path),
            str(capture),
        ],
        capture_output=True,
        text=True,
        timeout=5,
    )
    success = case == "success"
    assert sanitized.returncode == int(not success), sanitized.stderr
    assert "DO_NOT_EXPORT" not in sanitized.stdout + sanitized.stderr
    assert (tmp_path / "policy.raw.txt").exists() != success
    if success:
        assert (capture / "running-readback.set").read_text() == (
            POLICY / "candidate.set"
        ).read_text()
        evidence = json.loads((capture / "provenance.json").read_text())
        assert evidence["phase"] == "policy"
        assert evidence["readback_statement_count"] == 34
        assert all("DO_NOT_EXPORT" not in path.read_text() for path in capture.iterdir())
    else:
        assert not capture.exists()


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
@pytest.mark.parametrize("case", ["success", "reject", "invalid-value", "missing", "duplicate"])
def test_two_stage_vyos(tmp_path, case):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(CONSOLE)
    fake.chmod(0o700)
    (tmp_path / "vyos-password").write_text("DO_NOT_EXPORT")
    for phase in PHASES:
        shutil.copyfile(FIXTURES / phase / "candidate.set", tmp_path / f"{phase}.set")
    result = subprocess.run(
        ["expect", "-f", str(RUNNER / "run-vyos-extra.exp"), "unused.iso", str(tmp_path)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "VYOS_CASE": case,
        },
        capture_output=True,
        text=True,
        timeout=8,
    )
    assert "DO_NOT_EXPORT" not in result.stdout + result.stderr
    assert result.returncode == int(case in {"reject", "invalid-value"}), result.stderr
    for phase in PHASES:
        folder = tmp_path / phase
        result = subprocess.run(
            [
                sys.executable,
                str(RUNNER / "sanitize-extra-capture.py"),
                str(tmp_path),
                str(folder),
                phase,
            ],
            capture_output=True,
            text=True,
            timeout=5,
        )
        success = phase == "routing" or case == "success"
        assert result.returncode == int(not success), result.stderr
        assert "DO_NOT_EXPORT" not in result.stdout + result.stderr
        assert (tmp_path / f"{phase}.raw.txt").exists() != success
        if success:
            assert (folder / "running-readback.set").read_text() == (
                FIXTURES / phase / "candidate.set"
            ).read_text()
            assert all("DO_NOT_EXPORT" not in file.read_text() for file in folder.iterdir())
        else:
            assert not folder.exists()


def test_real_router_solicitation_rejection_and_widened_match():
    group = FIXTURES / "services-rejected"
    original = (group / "candidate.set").read_text()
    committed = (group / "running-readback.set").read_text()
    evidence = json.loads((group / "provenance.json").read_text())
    assert evidence["failed_statement"] == 35
    assert not evidence["commit_readback_confirmed"]
    assert evidence["readback_statement_count"] == len(committed.splitlines()) == 35
    assert inspect("vyos", original).native() == original
    errors = validate(original).errors
    assert len(errors) == 1 and errors[0].code == "invalid_value"
    assert validate(original).commands[34] == errors[0]
    with pytest.raises(ConfigError):
        parse("vyos", original)
    with pytest.raises(ConfigError):
        require_valid(original)
    expected = (FIXTURES / "services/candidate.set").read_text()
    assert original.replace("router-solicitation", "nd-router-solicit") == expected

    def selectors(source):
        device = parse("vyos", source)["opennv-rosetta:device"]
        acl = next(x for x in device["packet-filters"]["access-list"] if x["name"] == "LAB-V6-ND")
        assert acl["rule"][0]["action"] == "accept"
        return {item["kind"]: item["value"] for item in acl["rule"][0]["match"]}

    assert selectors(committed) == {"protocol": "icmpv6"}
    assert selectors(expected) == {"protocol": "icmpv6", "icmpv6-type": "nd-router-solicit"}


def test_routing_capture():
    folder = FIXTURES / "routing"
    evidence = json.loads((folder / "provenance.json").read_text())
    assert evidence["minisign_verified"] and evidence["commit_readback_confirmed"]
    assert evidence["readback_statement_count"] == 32
    assert evidence["iso_sha256"] == (FIXTURES / "vyos-iso.sha256").read_text().split()[0]
    readback = (folder / "running-readback.set").read_text()
    model = parse("vyos", readback)
    assert parse("vyos", (folder / "candidate.set").read_text()) == model
    assert parse("vyos", translate("vyos", model)) == model
    device = model["opennv-rosetta:device"]
    assert device["system"]["config"]["ssh-port"] == 2222
    bgp = device["routing"]["bgp"]
    assert bgp["config"] == {"local-as": 64512, "router-id": "192.0.2.10"}
    assert {row["address"]: row["config"]["remote-as"] for row in bgp["neighbor"]} == {
        "192.0.2.1": 64513,
        "2001:db8:2::1": 64514,
    }
    assert device["routing"]["ospfv2-process"][0]["network-match"] == [
        {"prefix": "192.0.2.0/30", "area": 0}
    ]
    assert {r["prefix"]: r["next-hop"] for r in device["routing"]["static-route"]} == {
        "198.51.100.0/24": "blackhole",
        "198.51.100.128/25": "reject",
        "2001:db8:200::/48": "blackhole",
        "2001:db8:201::/48": "reject",
    }
    for family in (4, 6):
        rule = next(
            row
            for row in device["routing-policy"]["route-map"]
            if row["name"] == f"LAB-V{family}-IN"
        )
        assert rule["statement"][0][f"match-ipv{family}-prefix-list"] == f"LAB-V{family}"
        assert rule["statement"][0]["local-preference"] == 150


@pytest.mark.parametrize(
    "bad", ["router-solicitation", "neighbor-advertisement", "133", "ND-ROUTER-SOLICIT"]
)
def test_wrong_type_name_cannot_silently_become_an_unrestricted_rule(bad):
    source = (FIXTURES / "services/candidate.set").read_text().replace("nd-router-solicit", bad)
    with pytest.raises(ConfigError):
        parse("vyos", source)
    assert validate(source).errors[0].code == "invalid_value"


def test_corrected_services_on_a_fresh_boot():
    folder = FIXTURES / "services"
    evidence = json.loads((folder / "provenance.json").read_text())
    assert evidence["prerequisites"] == ["routing"]
    assert evidence["commit_readback_confirmed"] is True
    assert evidence["minisign_verified"] is True
    assert evidence["iso_sha256"] == (FIXTURES / "vyos-iso.sha256").read_text().split()[0]
    readback = (folder / "running-readback.set").read_text()
    assert evidence["readback_statement_count"] == len(require_valid(readback).commands) == 36
    candidate = (folder / "candidate.set").read_text()
    assert "icmpv6 type-name 'nd-router-solicit'" in readback
    model = parse("vyos", readback)
    assert model == parse("vyos", candidate)
    assert parse("vyos", translate("vyos", model)) == model
    assert len(model["opennv-rosetta:device"]["packet-filters"]["access-list"]) == 7
    for phase in PHASES:
        p = FIXTURES / phase

        def commands(file):
            return [s.fields for s in inspect("vyos", file.read_text()).statements]

        assert commands(p / "running-readback.set") == commands(p / "candidate.set")
