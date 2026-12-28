"""Per-trial Ethernet isolation and exact post-commit projections."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from opennv_rosetta import parse, translate
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab/vyos"
COUNTS = {"filter": 12, "nat64": 7, "cgnat": 9, "ipsec": 13, "bgppolicy": 26, "transit": 17}


def source(phase):
    return (LAB / phase / "candidate.set").read_text(encoding="ascii")


@pytest.mark.parametrize("phase", COUNTS)
def test_fixed_edge_candidate(phase):
    text = source(phase)
    address = "198.51.100.30/24" if phase == "transit" else "192.0.2.1/24"
    assert text.splitlines()[1] == "set interfaces ethernet eth0 address " + address
    assert len(require_valid(text).commands) == COUNTS[phase]
    model = parse("vyos", text)
    assert parse("vyos", translate("vyos", model)) == model
    result = subprocess.run(
        [sys.executable, str(LAB / "validate-extra.py"), str(LAB / phase / "candidate.set")],
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": str(ROOT)},
        capture_output=True,
        timeout=15,
        check=False,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("phase", COUNTS)
@pytest.mark.parametrize("change", ["complete", "missing", "duplicate", "extra", "other-phase"])
def test_edge_phase_rejects_unexpected_configuration(tmp_path, phase, change):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    text = source(phase)
    (scratch / f"{phase}.set").write_text(text, encoding="ascii")
    lines = text.splitlines()[::-1]
    if change == "missing":
        lines.pop(0)
    if change == "duplicate":
        lines.append(lines[0])
    if change == "extra":
        lines.append("set interfaces ethernet eth1 address 198.51.100.1/24")
    if change == "other-phase":
        if phase == "transit":
            lines.append("set protocols nhrp tunnel tun110 shortcut")
        else:
            lines.append(source("filter" if phase != "filter" else "nat64").splitlines()[-1])
    tag = "ROSETTA_" + phase.upper()
    hw = "set interfaces ethernet eth0 hw-id '02:00:00:00:00:01'"
    raw = "\n".join(
        [
            tag + "_INITIAL_START",
            "show configuration commands",
            "set interfaces ethernet eth0",
            hw,
            tag + "_INITIAL_END",
            "Version: VyOS 2026.12.24-0014-rolling",
            tag + "_READBACK_START",
            "show configuration commands",
            hw,
            *lines,
            tag + "_READBACK_END",
        ]
    )
    log = scratch / f"{phase}.raw.txt"
    log.write_text(raw, encoding="ascii")
    result = subprocess.run(
        [
            sys.executable,
            str(LAB / "sanitize-config-capture.py"),
            str(scratch),
            str(capture),
            phase,
        ],
        capture_output=True,
        timeout=10,
        check=False,
    )
    if change != "complete":
        assert result.returncode != 0
        assert not capture.exists()
        return
    assert result.returncode == 0, result.stderr
    assert not log.exists()
    assert (capture / "running-readback.set").read_text() == text
    provenance = json.loads((capture / "provenance.json").read_text())
    assert provenance["phase"] == phase
    assert provenance["readback_statement_count"] == COUNTS[phase]
    assert provenance["bare_ethernet_parent_replaced_by_addresses"]
    assert not provenance["traffic_generated"]
    assert not provenance["forwarding_asserted"]
    assert not provenance["translation_behavior_asserted"]
    assert not provenance["firewall_behavior_asserted"]


@pytest.mark.parametrize(
    ("phase", "review", "before", "changed"),
    [
        (
            "nat64",
            "vyos-nat64-prefix-routing-and-kernel-port-review-required",
            "8192-16383",
            "8192-16384",
        ),
        (
            "cgnat",
            "vyos-cgnat-subscriber-allocation-and-logging-review-required",
            "port 1024\n",
            "port 1025\n",
        ),
        (
            "filter",
            "vyos-firewall-input-policy-review-required",
            "default-action drop",
            "default-action accept",
        ),
        ("filter", "vyos-firewall-rate-limit-review-required", "10/second", "11/second"),
        ("filter", "vyos-firewall-dscp-trust-and-marking-review-required", "dscp 46", "dscp 34"),
    ],
)
def test_review_flags_and_drift_do_not_depend_on_presentation(phase, review, before, changed):
    from opennv_rosetta import check_device

    candidate = source(phase)
    assert candidate.count(before) == 1
    rendered = translate("vyos", parse("vyos", candidate))
    assert check_device("vyos", candidate, readback=rendered).comparison in {
        "identical",
        "equivalent-model",
    }
    result = check_device("vyos", candidate.replace(before, changed), readback=rendered)
    assert result.comparison == "different"
    assert result.readback.round_trip
    assert review in result.readback.issues
    assert not result.passed_offline_checks


@pytest.mark.parametrize("phase", COUNTS)
def test_signed_image_projection_matches_pinned_input_and_model(phase):
    from opennv_rosetta import check_device

    directory = ROOT / "fixtures/captures/vyos" / phase
    provenance = json.loads((directory / "provenance.json").read_text())
    assert provenance["phase"] == phase
    assert provenance["guest_version"] == "VyOS 2026.12.24-0014-rolling"
    assert provenance["readback_statement_count"] == COUNTS[phase]
    assert provenance["iso_sha256"] == (directory / "vyos-iso.sha256").read_text().split()[0]
    assert provenance["minisign_verified"] and provenance["commit_readback_confirmed"]
    assert provenance["guest_resources"]["vcpus"] == 1
    assert provenance["container_limits"]["network"] == "none"
    assert provenance["raw_transcript_removed_after_sanitization"]
    if phase == "transit":
        assert not provenance["peer_exchange_asserted"]
        assert not provenance["rule_installation_asserted"]
        assert not provenance["nhrp_registration_asserted"]
        assert parse("vyos", source(phase)) == json.loads((directory / "expected.json").read_text())
    if phase == "bgppolicy":
        assert provenance["peer_exchange_asserted"] is False
    if phase == "ipsec":
        assert not provenance["peer_configured"]
        assert not provenance["security_association_asserted"]
    for flag in (
        "traffic_generated",
        "host_network_used",
        "forwarding_asserted",
        "translation_behavior_asserted",
        "firewall_behavior_asserted",
    ):
        assert provenance[flag] is False
    expected = (directory / "candidate.set").read_text()
    observed = (directory / "running-readback.set").read_text()
    assert expected == source(phase)
    assert len(require_valid(observed).commands) == COUNTS[phase]
    assert parse("vyos", expected) == parse("vyos", observed)
    result = check_device("vyos", expected, readback=observed)
    assert result.comparison in {"equivalent-model", "identical"}
    assert result.candidate.issues == result.readback.issues
    assert not result.passed_offline_checks
