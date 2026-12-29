from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from opennv_rosetta import parse, translate

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab/vyos"
CANDIDATE = LAB / "ipoe/candidate.set"
SANITIZE = LAB / "sanitize-config-capture.py"
EXPECTED_SHA256 = "c1dbd1204eae9b7238b29fffa41a12c59dd244e02c76d9a62d8dcc372a873d42"
OPTIONAL_DEFAULTS = (
    "set service ipoe-server authentication mode 'local'",
    "set service ipoe-server interface eth0 mode 'l2'",
    "set service ipoe-server interface eth0 network 'shared'",
    "set service ipoe-server interface eth0 start-session 'dhcp'",
)
READBACK_ALIAS = "set service ipoe-server interface eth0"
BOOT = [
    "set system host-name vyos",
    "set interfaces ethernet eth0",
    "set interfaces ethernet eth0 hw-id 02:00:00:00:00:10",
]


def _lines():
    return CANDIDATE.read_text(encoding="ascii").splitlines()


def _without_defaults():
    optional = {tuple(line.replace("'", "").split()) for line in OPTIONAL_DEFAULTS}
    return [line for line in _lines() if tuple(line.replace("'", "").split()) not in optional]


def _raw(
    final: list[str], initial: list[str] | None = None, version="VyOS 2026.12.24-0014-rolling"
):
    return "\n".join(
        [
            f"Version: {version}",
            "ROSETTA_IPOE_INITIAL_START",
            "show configuration commands",
            *(BOOT if initial is None else initial),
            "ROSETTA_IPOE_INITIAL_END",
            "ROSETTA_IPOE_READBACK_START",
            "show configuration commands",
            *final,
            *[line for line in BOOT if "hw-id" in line],
            "ROSETTA_IPOE_READBACK_END",
            "",
        ]
    )


def _sanitize(
    tmp_path: Path, final=None, initial=None, version="VyOS 2026.12.24-0014-rolling", candidate=None
):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir(parents=True)
    (scratch / "ipoe.set").write_text(
        CANDIDATE.read_text() if candidate is None else candidate, encoding="utf-8"
    )
    default_final = _without_defaults() + [READBACK_ALIAS]
    (scratch / "ipoe.raw.txt").write_text(
        _raw(default_final if final is None else final, initial, version), encoding="utf-8"
    )
    result = subprocess.run(
        [sys.executable, str(SANITIZE), str(scratch), str(capture), "ipoe"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    return result, scratch, capture


def test_fixed_ipoe_candidate_is_sealed_and_candidate_round_trips():
    raw = CANDIDATE.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == EXPECTED_SHA256
    assert len(_lines()) == 12
    model = parse("vyos", raw.decode("ascii"))
    ipoe = model["opennv-rosetta:device"]["vyos-ipoe"]
    assert ipoe["default-pool"] == "IPOE-LAB"
    assert ipoe["interface"] == [
        {"name": "eth0", "mode": "l2", "network": "shared", "start-session": "dhcp"}
    ]
    assert ipoe["ipoe-client"] == [
        {
            "interface": "eth0",
            "mac": "02:00:00:00:00:10",
            "ip-address": "192.0.2.50",
            "rate-limit": {"download": 50000, "upload": 10000},
        }
    ]
    assert parse("vyos", translate("vyos", model)) == model


def test_sanitizer_accepts_only_documented_default_omissions(tmp_path):
    result, scratch, capture = _sanitize(tmp_path)
    assert result.returncode == 0, result.stderr
    assert not (scratch / "ipoe.raw.txt").exists()
    readback = (capture / "running-readback.set").read_text().splitlines()
    assert readback == _without_defaults() + [READBACK_ALIAS]
    provenance = json.loads((capture / "provenance.json").read_text())
    assert provenance["phase"] == "ipoe"
    assert provenance["commit_readback_confirmed"] is True
    assert provenance["candidate_statement_count"] == 12
    assert provenance["readback_statement_count"] == len(readback)
    assert provenance["candidate_sha256"] == EXPECTED_SHA256
    assert len(provenance["known_default_omissions"]) == 4
    assert provenance["traffic_generated"] is False
    assert provenance["dhcp_discover_sent"] is False
    assert provenance["session_asserted"] is False
    candidate_model = parse("vyos", CANDIDATE.read_text())
    observed_model = parse("vyos", "\n".join(readback) + "\n")
    assert observed_model == candidate_model
    canonical = translate("vyos", observed_model)
    assert parse("vyos", canonical) == observed_model
    for default in OPTIONAL_DEFAULTS:
        assert default.replace("'", "") in canonical


def test_sanitizer_accepts_full_default_readback_too(tmp_path):
    result, _, capture = _sanitize(tmp_path, _lines() + [READBACK_ALIAS])
    assert result.returncode == 0, result.stderr
    provenance = json.loads((capture / "provenance.json").read_text())
    assert provenance["known_default_omissions"] == []


def test_sanitizer_rejects_readback_without_any_interface_presence(tmp_path):
    final = [line for line in _without_defaults() if "interface eth0" not in line]
    result, _, capture = _sanitize(tmp_path, final)
    assert result.returncode != 0
    assert not capture.exists()


def test_sanitizer_rejects_missing_required_duplicate_or_unexpected_commands(tmp_path):
    final = _without_defaults() + [READBACK_ALIAS]
    cases = (
        [line for line in final if "default-pool" not in line],
        final + [final[0]],
        final + ["set service ipoe-server authentication mode radius"],
        final + ["set interfaces ethernet eth0 address 203.0.113.1/24"],
    )
    for index, rows in enumerate(cases):
        result, _, capture = _sanitize(tmp_path / f"case-{index}", rows)
        assert result.returncode != 0
        assert not capture.exists()


def test_sanitizer_rejects_initial_overlap_wrong_release_and_wrong_candidate(tmp_path):
    cases = (
        (
            None,
            BOOT + ["set service ipoe-server default-pool OLD"],
            "VyOS 2026.12.24-0014-rolling",
            None,
        ),
        (None, None, "VyOS other-release", None),
        (
            None,
            None,
            "VyOS 2026.12.24-0014-rolling",
            CANDIDATE.read_text() + "set service ipoe-server noauth\n",
        ),
    )
    for index, (final, initial, version, candidate) in enumerate(cases):
        result, _, capture = _sanitize(
            tmp_path / f"case-{index}", final, initial, version, candidate
        )
        assert result.returncode != 0
        assert not capture.exists()


def test_ipoe_runner_dispatches_config_only_isolated_phase():
    run = (LAB / "run.sh").read_text()
    runner = (LAB / "run-container.py").read_text()
    wrapper = (LAB / "run-vyos-config.exp").read_text()
    sanitizer = SANITIZE.read_text()
    assert "ipoe)" in run and "vyos-ipoe" in run
    assert '"ipoe",' in runner and 'Path(__file__).parent / "ipoe/candidate.set"' in runner
    assert wrapper.count("in {webproxy ipoe updates reststrict ") == 2
    assert '"ipoe": {' in sanitizer and EXPECTED_SHA256 in sanitizer


def test_ip_address_and_both_rates_can_represent_one_populated_mac_node(tmp_path):
    parent = "set service ipoe-server authentication interface eth0 mac '02:00:00:00:00:10'"
    assert _lines().count(parent) == 1
    final = [line for line in _lines() if line != parent]
    result, _, capture = _sanitize(tmp_path / "full", final)
    assert result.returncode == 0, result.stderr
    evidence = json.loads((capture / "provenance.json").read_text())
    assert evidence["mac_parent_represented_by_children"] is True
    assert evidence["known_default_omissions"] == []
    observed = (capture / "running-readback.set").read_text()
    assert parent not in observed.splitlines()
    assert parse("vyos", observed) == parse("vyos", CANDIDATE.read_text())
    for index, token in enumerate(("ip-address", "download", "upload")):
        incomplete = [line for line in final if token not in line]
        result, _, capture = _sanitize(tmp_path / str(index), incomplete)
        assert result.returncode != 0 and not capture.exists()
        assert "IPoE missing required candidate lines" in result.stderr
        assert "02:00:" not in result.stderr
