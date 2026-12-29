"""Offline DNS forwarding probe validation and report checks."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from lab.vyos.dns_probe.probe import CANDIDATE as GUEST_CANDIDATE
from opennv_rosetta import parse, translate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
LAB = ROOT / "lab/vyos"
PROBE_DIR = LAB / "dns_probe"
PROBE = PROBE_DIR / "probe.py"
REPORT = PROBE_DIR / "report.py"
CANDIDATE = (PROBE_DIR / "candidate.set").read_text(encoding="ascii")


def test_probe_candidate_is_path_valid_and_typed():
    assert len(require_valid(CANDIDATE).commands) == 5
    assert CANDIDATE == GUEST_CANDIDATE
    model = parse("vyos", CANDIDATE)
    device = model["opennv-rosetta:device"]
    assert device["dns"]["forwarding"] == {
        "listen-address": ["192.0.2.1"],
        "allow-from": ["192.0.2.0/24"],
        "name-server": ["192.0.2.53"],
    }
    assert parse("vyos", translate("vyos", model)) == model
    assert "set interfaces bridge br10 address 192.0.2.1/24" in CANDIDATE


def test_candidate_rejects_open_access_and_probe_scope_is_fixed():
    source = CANDIDATE.replace(
        "set service dns forwarding allow-from 192.0.2.0/24",
        "set service dns forwarding allow-from 192.0.2.1/24",
    )
    with pytest.raises(ConfigError):
        parse("vyos", source)


def test_guest_probe_scope_is_private_and_fixed():
    source = PROBE.read_text(encoding="utf-8")
    assert 'NAMESPACE = "rosetta-dns-client"' in source
    assert 'UPSTREAM = "192.0.2.53"' in source
    assert 'ANSWER = "203.0.113.9"' in source
    assert 'ALLOWED_NAME = "net.lab.example.com"' in source
    assert '"netns",' in source and '"exec",' in source
    assert "subprocess.Popen" in source
    assert source.count("def _client_query(") == 1
    assert 'DENIED_SOURCE + "/32", "dev", BRIDGE' in source
    assert "peer != (LISTENER, 53)" in source
    assert "after_control" in source
    assert "shell=True" not in source
    assert '"-netdev"' not in source


def test_runner_dispatch_has_one_isolated_guest_nic_and_fixed_marker_allowlist():
    shell = (LAB / "run-container.sh").read_text(encoding="utf-8")
    expect = (LAB / "macsec/run.exp").read_text(encoding="utf-8")
    container = (LAB / "run-container.py").read_text(encoding="utf-8")
    accepted = expect.split("$phase ni {", 1)[1].split("}}", 1)[0].split()
    assert "dns-probe" in accepted
    assert "|dns-probe|" in shell
    assert "dns-probe" in container and "dns_probe" in container
    assert "($phase in {dhcp-lease dns-probe pref64} ? 1 : 2)" in expect
    assert (
        "ROSETTA_DNS status=PASS accepted=2 answer=2 upstream_seen=2 denied=1 denied_upstream=0 cleanup=1"
        in expect
    )
    assert "denied_upstream_seen" in expect
    assert "ROSETTA_DNS_READBACK ([1-9](,[1-9]){4})" in expect


def _progress(
    return_code: int = 0, *, marker: str | None = None, readback: str = "1,2,3,4,5"
) -> tuple[str, str]:
    digest = hashlib.sha256(PROBE.read_bytes()).hexdigest()
    lines = [f"start {digest}", "login", "shell", "verified", "started"]
    if return_code:
        lines.append("fail allowed_response")
    else:
        lines.extend(
            [
                f"readback {readback}",
                marker
                or "ROSETTA_DNS status=PASS accepted=2 answer=2 upstream_seen=2 denied=1 denied_upstream=0 cleanup=1",
            ]
        )
    return digest, "\n".join(lines) + "\n"


def test_report_accepts_synthetic_positive_result(tmp_path: Path):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    (scratch / "probe.py").write_bytes(PROBE.read_bytes())
    digest, progress = _progress()
    (scratch / "progress").write_text(progress, encoding="ascii")
    result = subprocess.run(
        [sys.executable, str(REPORT), str(scratch), str(capture), "0"],
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert result.returncode == 0, result.stderr
    trial = json.loads((capture / "trial.json").read_text(encoding="utf-8"))
    assert trial["status"] == "pass"
    assert trial["accepted_synthetic_queries_forwarded_and_answered"] is True
    assert trial["out_of_prefix_query_not_forwarded_to_stub"] is True
    assert trial["public_dns_resolution_asserted"] is False
    assert (capture / "running-readback.set").read_text(encoding="ascii") == CANDIDATE
    assert digest == trial["probe_sha256"]


def test_report_accepts_fixed_failure_enum_without_values(tmp_path: Path):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    (scratch / "probe.py").write_bytes(PROBE.read_bytes())
    _, progress = _progress(return_code=1)
    (scratch / "progress").write_text(progress, encoding="ascii")
    result = subprocess.run(
        [sys.executable, str(REPORT), str(scratch), str(capture), "1"],
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert result.returncode == 1
    trial = json.loads((capture / "trial.json").read_text(encoding="utf-8"))
    assert trial["status"] == "fail" and trial["reason"] == "allowed_response"
    assert "raw" not in " ".join(trial)
    assert not (capture / "running-readback.set").exists()


@pytest.mark.parametrize(
    "marker,mask",
    [
        (
            "ROSETTA_DNS status=PASS accepted=1 answer=0 upstream_seen=1 denied=1 denied_upstream=0 cleanup=1",
            "1,2,3,4,5",
        ),
        (
            "ROSETTA_DNS status=PASS accepted=1 answer=1 upstream_seen=1 denied=1 denied_upstream=1 cleanup=1",
            "1,2,3,4,5",
        ),
        (
            "ROSETTA_DNS status=PASS accepted=2 answer=2 upstream_seen=2 denied=1 denied_upstream=0 cleanup=1 extra=1",
            "1,2,3,4,5",
        ),
        (
            "ROSETTA_DNS status=PASS accepted=2 answer=2 upstream_seen=2 denied=1 denied_upstream=0 cleanup=1",
            "1,1,1,1",
        ),
    ],
)
def test_report_rejects_modified_success_or_incomplete_readback(
    tmp_path: Path, marker: str, mask: str
):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    (scratch / "probe.py").write_bytes(PROBE.read_bytes())
    _, progress = _progress(marker=marker, readback=mask)
    (scratch / "progress").write_text(progress, encoding="ascii")
    result = subprocess.run(
        [sys.executable, str(REPORT), str(scratch), str(capture), "0"],
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert result.returncode == 2
    assert "invalid evidence" in result.stderr
    assert not capture.exists()


def test_forwarder_can_choose_different_upstream_ids(monkeypatch, tmp_path):
    from lab.vyos.dns_probe import probe

    questions = iter(
        [
            ("unrelated.example.com", 0x5000),
            (probe.ALLOWED_NAME, 0x5001),
            (probe.DENIED_NAME, 0x5002),
            (probe.CONTROL_NAME, 0x5003),
        ]
    )
    peer = (probe.LISTENER, 41298)
    answers = []

    class StubSocket:
        def bind(self, pair):
            assert pair == (probe.UPSTREAM, 53)

        def settimeout(self, n):
            assert n > 0

        def recvfrom(self, n):
            name, ident = next(questions)
            return probe._query(name, ident), peer

        def sendto(self, message, destination):
            assert destination == peer
            answers.append(message)

    monkeypatch.setattr(probe.socket, "socket", lambda *args: StubSocket())
    counter = tmp_path / "stub"
    with pytest.raises(StopIteration):
        probe._stub_main(counter)
    assert probe._counter(counter) == (2, 1)
    assert len(answers) == 3
    assert probe._response_address(answers[0], 0x5001, probe.ALLOWED_NAME) == probe.ANSWER
    assert probe._response_address(answers[0], 0x4521, probe.ALLOWED_NAME) is None
    assert not probe._refused(answers[1], 0x5002)
    response = (
        bytes.fromhex("452281850001000000000000") + probe._query(probe.DENIED_NAME, 0x4522)[12:]
    )
    assert probe._refused(response, 0x4522)
    assert not probe._refused(response, 0x4521)
    assert not probe._refused(response[:12], 0x4522)
    assert not probe._refused(response.replace(b"denied", b"random"), 0x4522)


def test_observed_order_kept_without_exporting_other_guest_data(tmp_path):
    from lab.vyos.dns_probe import probe

    reversed_readback = "\n".join(reversed(CANDIDATE.splitlines())) + "\n"
    initial = [("set", "system", "host-name", "PRIVATE")]
    order = probe.encode_readback("set system host-name PRIVATE\n" + reversed_readback, initial)
    assert order == "5,4,3,2,1"
    with pytest.raises(probe.Failed):
        probe.encode_readback(reversed_readback + "set unknown data\n", [])
    scratch, capture = tmp_path / "scratch", tmp_path / "output"
    scratch.mkdir()
    (scratch / "probe.py").write_bytes(PROBE.read_bytes())
    for mask in ("1,2,3,4,4", "1,2,3,4,6", order):
        (scratch / "progress").write_text(_progress(readback=mask)[1])
        proc = subprocess.run(
            [sys.executable, str(REPORT), str(scratch), str(capture), "0"], capture_output=True
        )
        assert proc.returncode == (0 if mask == order else 2)
    assert (capture / "running-readback.set").read_text() == reversed_readback
    assert json.loads((capture / "trial.json").read_text())["readback_order"] == [5, 4, 3, 2, 1]


def test_real_guest_service_readback_and_boundaries():
    from opennv_rosetta import check_device

    capture = ROOT / "fixtures/captures/vyos/dns-probe/trial-1"
    observed = (capture / "running-readback.set").read_text()
    trial = json.loads((capture / "trial.json").read_text())
    assert trial["case_id"] == "vyos-dns-forwarding-allow-from-guest-veth"
    assert (capture / "candidate.set").read_text() == CANDIDATE
    assert hashlib.sha256(CANDIDATE.encode()).hexdigest() == trial["candidate_sha256"]
    assert hashlib.sha256(PROBE.read_bytes()).hexdigest() == trial["probe_sha256"]
    assert trial["status"] == "pass" and trial["reason"] is None
    assert trial["iso"] == {
        "name": "vyos-2026.12.24-0014-rolling-generic-amd64.iso",
        "sha256": "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7",
        "signature_verified": True,
    }
    assert trial["container"] == {"network": "none", "cpus": 1, "memory_gib": 3}
    assert trial["guest"]["vcpus"] == 1
    assert trial["readback_order"] == [1, 2, 4, 3, 5]
    assert observed.splitlines() == [
        CANDIDATE.splitlines()[index - 1] for index in trial["readback_order"]
    ]
    for key in (
        "dns_listener_and_forwarding_commit_readback",
        "accepted_synthetic_queries_forwarded_and_answered",
        "out_of_prefix_query_not_forwarded_to_stub",
    ):
        assert trial[key] is True
    for key in (
        "external_dns_or_host_network_used",
        "public_dns_resolution_asserted",
        "physical_network_behavior_asserted",
    ):
        assert trial[key] is False
    result = check_device("vyos", CANDIDATE, readback=observed)
    assert result.comparison == "equivalent-model" and not result.passed_offline_checks
    assert {issue.code for issue in result.candidate.unresolved} == {"bridge-member-interface"}
    assert "dns-listener-and-client-scope-review-required" in result.candidate.issues
    for before, after in (
        ("192.0.2.0/24", "192.0.2.0/25"),
        ("192.0.2.53", "192.0.2.54"),
        ("listen-address 192.0.2.1", "listen-address 192.0.2.2"),
    ):
        report = check_device("vyos", CANDIDATE, readback=observed.replace(before, after))
        assert report.comparison == "different"
