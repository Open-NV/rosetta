from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from opennv_rosetta import parse, translate

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab/vyos"
CANDIDATE = LAB / "webproxy/candidate.set"
SANITIZE = LAB / "sanitize-config-capture.py"
EXPECTED_SHA256 = "b4aa6d783d4c77181d2ec28cc0a3b41d667be843c2a6cc566223fc8ac46e56eb"


def _lines():
    return CANDIDATE.read_text(encoding="ascii").splitlines()


def _raw(final: list[str], initial: list[str] | None = None) -> str:
    return "\n".join(
        [
            "Version: VyOS 2026.12.24-0014-rolling",
            "ROSETTA_WEBPROXY_INITIAL_START",
            "show configuration commands",
            *(
                initial
                or [
                    "set system host-name vyos",
                    "set interfaces ethernet eth0",
                    "set interfaces ethernet eth0 hw-id 02:00:00:00:00:10",
                ]
            ),
            "ROSETTA_WEBPROXY_INITIAL_END",
            "ROSETTA_WEBPROXY_READBACK_START",
            "show configuration commands",
            *final,
            "set system host-name vyos",
            "set interfaces ethernet eth0 hw-id 02:00:00:00:00:10",
            "ROSETTA_WEBPROXY_READBACK_END",
            "",
        ]
    )


def _sanitize(tmp_path: Path, final=None, initial=None):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir(parents=True)
    (scratch / "webproxy.set").write_bytes(CANDIDATE.read_bytes())
    (scratch / "webproxy.raw.txt").write_text(
        _raw(_lines() + ["set system host-name vyos"] if final is None else final, initial),
        encoding="utf-8",
    )
    result = subprocess.run(
        [sys.executable, str(SANITIZE), str(scratch), str(capture), "webproxy"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    return result, scratch, capture


def test_fixed_webproxy_candidate_is_sealed_and_typed_round_trips():
    raw = CANDIDATE.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == EXPECTED_SHA256
    assert len(_lines()) == 4
    model = parse("vyos", raw.decode("ascii"))
    assert parse("vyos", translate("vyos", model)) == model
    device = model["opennv-rosetta:device"]
    assert device["vyos-edge-services"]["webproxy"]["listen-address"] == [
        {"address": "192.0.2.1", "port": 3128, "disable-transparent": True}
    ]
    assert device["vyos-edge-services"]["webproxy"]["domain-block"] == ["example.invalid"]


def test_sanitizer_exports_only_exact_allowlist_and_removes_private_raw(tmp_path):
    final = _lines() + ["set system host-name vyos"]
    result, scratch, capture = _sanitize(tmp_path, final)
    assert result.returncode == 0, result.stderr
    assert not (scratch / "webproxy.raw.txt").exists()
    assert (capture / "running-readback.set").read_text().splitlines() == _lines()
    assert (capture / "candidate.set").read_text().splitlines() == _lines()
    provenance = json.loads((capture / "provenance.json").read_text())
    assert provenance["phase"] == "webproxy"
    assert provenance["commit_readback_confirmed"] is True
    assert provenance["readback_statement_count"] == 4
    assert provenance["candidate_sha256"] == EXPECTED_SHA256
    assert provenance["traffic_generated"] is False
    assert provenance["proxy_behavior_asserted"] is False
    assert provenance["tls_interception_enabled"] is False


def test_sanitizer_rejects_unexpected_webproxy_statements_in_initial_or_final(tmp_path):
    cases = (
        (None, ["set service webproxy authentication mode local"]),
        (_lines() + ["set service webproxy access-log"], None),
    )
    for index, (final, initial) in enumerate(cases):
        result, _, capture = _sanitize(tmp_path / f"case-{index}", final, initial)
        assert result.returncode != 0
        assert not capture.exists()


def test_sanitizer_rejects_missing_duplicate_and_unexpected_ethernet_readback(tmp_path):
    cases = (
        _lines()[:-1],
        _lines() + [_lines()[0]],
        _lines() + ["set interfaces ethernet eth0 address 203.0.113.1/24"],
    )
    for index, final in enumerate(cases):
        result, _, capture = _sanitize(tmp_path / f"case-{index}", final)
        assert result.returncode != 0
        assert not capture.exists()


def test_webproxy_runner_uses_config_only_phase_and_private_sanitizer():
    run = (LAB / "run.sh").read_text()
    runner = (LAB / "run-container.py").read_text()
    wrapper = (LAB / "run-vyos-config.exp").read_text()
    sanitizer = SANITIZE.read_text()
    assert "webproxy)" in run and "vyos-webproxy" in run
    assert '"webproxy",' in runner and 'Path(__file__).parent / "webproxy/candidate.set"' in runner
    assert "webproxy" in wrapper and "show configuration commands" in wrapper
    assert '"webproxy": {' in sanitizer and EXPECTED_SHA256 in sanitizer
