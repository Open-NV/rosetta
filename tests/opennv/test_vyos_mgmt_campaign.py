"""Offline preflight and strict readback tests for VyOS management VRF phase."""

import json
import subprocess
import sys
from pathlib import Path

from opennv_rosetta import parse, translate
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
LAB = ROOT / "lab/vyos"
FIXTURE = LAB / "mgmt/candidate.set"
SANITIZER = LAB / "sanitize-config-capture.py"
RUNNER = LAB / "run-vyos-config.exp"


def candidate() -> str:
    return FIXTURE.read_text(encoding="ascii")


def raw_readback(lines: list[str], *, missing: bool = False, extra: str | None = None) -> str:
    final = lines[:-1] if missing else lines
    return "\n".join(
        [
            "ROSETTA_MGMT_INITIAL_START",
            "show configuration commands",
            "set interfaces ethernet eth0",
            "set interfaces ethernet eth0 hw-id '02:00:00:00:00:01'",
            "ROSETTA_MGMT_INITIAL_END",
            "Version: VyOS 2026.12.24-0014-rolling",
            "ROSETTA_MGMT_READBACK_START",
            "show configuration commands",
            "set interfaces ethernet eth0 hw-id '02:00:00:00:00:01'",
            *final,
            *([extra] if extra else []),
            "ROSETTA_MGMT_READBACK_END",
            "RIB4BEGIN",
            '[{"dst":"203.0.113.0/24","dev":"eth0","gateway":"192.0.2.2"}]',
            "RIB4END",
            "MAIN4BEGIN",
            "[]",
            "MAIN4END",
            "RIB6BEGIN",
            '[{"dst":"2001:db8:200::/64","dev":"eth0","gateway":"2001:db8:100::2"}]',
            "RIB6END",
            "MAIN6BEGIN",
            "[]",
            "MAIN6END",
            "FWD4BEGIN",
            "0",
            "FWD4END",
            "FWD6BEGIN",
            "0",
            "FWD6END",
            "SSH4BEGIN",
            "LISTEN 0 128 192.0.2.1%MGMT:22 0.0.0.0:*",
            "SSH4END",
            "",
        ]
    )


def sanitize(scratch: Path, capture: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SANITIZER), str(scratch), str(capture), "mgmt"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )


def test_candidate_is_pinned_typed_and_round_trips():
    source = candidate()
    assert len(require_valid(source).commands) == 17
    model = parse("vyos", source)
    assert parse("vyos", translate("vyos", model)) == model
    assert "MGMT" in source and "route6 2001:db8:200::/64" in source
    assert "set service ssh vrf MGMT" in source
    assert "set service router-advert interface eth0 default-lifetime 0" in source


def test_sanitizer_accepts_only_complete_readback(tmp_path: Path):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    source = candidate()
    (scratch / "mgmt.set").write_text(source, encoding="ascii")
    (scratch / "mgmt.raw.txt").write_text(raw_readback(source.splitlines()), encoding="ascii")
    result = sanitize(scratch, capture)
    assert result.returncode == 0, result.stderr
    assert (capture / "candidate.set").read_text(encoding="ascii") == source
    assert (capture / "running-readback.set").read_text(encoding="ascii") == source
    provenance = json.loads((capture / "provenance.json").read_text(encoding="ascii"))
    assert provenance["phase"] == "mgmt"
    assert provenance["readback_statement_count"] == 17
    assert len(provenance["kernel_checks"]) == 7
    assert all(provenance["kernel_checks"].values())
    assert provenance["forwarding_asserted"] is False
    assert "02:00:00:00:00:01" not in (capture / "running-readback.set").read_text()
    assert not (scratch / "mgmt.raw.txt").exists()


def test_sanitizer_rejects_missing_or_unexpected_scoped_rows(tmp_path: Path):
    for kwargs in (
        {"missing": True},
        {"extra": "set vrf name OTHER table 1002"},
        {"extra": "set interfaces ethernet eth1 address 198.51.100.1/24"},
        {"extra": "set protocols static route 198.51.100.0/24 reject"},
        {"extra": "set vrf name MGMT protocols static route 198.51.100.0/24 reject"},
    ):
        scratch, capture = (
            tmp_path / str(len(list(tmp_path.iterdir()))),
            tmp_path / f"capture-{len(list(tmp_path.iterdir()))}",
        )
        scratch.mkdir()
        source = candidate()
        (scratch / "mgmt.set").write_text(source, encoding="ascii")
        (scratch / "mgmt.raw.txt").write_text(
            raw_readback(source.splitlines(), **kwargs), encoding="ascii"
        )
        result = sanitize(scratch, capture)
        assert result.returncode != 0
        assert not capture.exists()


def test_config_runner_dispatches_only_fixed_phase():
    shell = (LAB / "run.sh").read_text(encoding="utf-8")
    exp = RUNNER.read_text(encoding="utf-8")
    container_shell = (LAB / "run-container.sh").read_text(encoding="utf-8")
    container = (LAB / "run-container.py").read_text(encoding="utf-8")
    assert "|edge-services|mgmt|nat64|cgnat|filter|ipsec|bgppolicy|dhcp-rpki" in shell
    assert "edge-services mgmt nat64 cgnat filter ipsec bgppolicy monitoring conntrack}" in exp
    assert (
        "|edge-services|mgmt|nat64|cgnat|filter|ipsec|bgppolicy|monitoring|conntrack)"
        in container_shell
    )
    assert '"mgmt"' in container
    assert 'config_phase / "candidate.set"' in container


def test_signed_guest_readback_replays_the_pinned_management_candidate():
    capture = ROOT / "fixtures/captures/vyos/mgmt"
    source = (capture / "candidate.set").read_text(encoding="ascii")
    observed = (capture / "running-readback.set").read_text(encoding="ascii")
    provenance = json.loads((capture / "provenance.json").read_text(encoding="ascii"))
    assert source == candidate()
    assert provenance["phase"] == "mgmt"
    assert provenance["guest_version"] == "VyOS 2026.12.24-0014-rolling"
    assert provenance["minisign_verified"] and provenance["commit_readback_confirmed"]
    assert provenance["iso_sha256"] == (capture / "vyos-iso.sha256").read_text().split()[0]
    assert len(require_valid(observed).commands) == provenance["readback_statement_count"] == 17
    model = parse("vyos", observed)
    assert model == parse("vyos", source) == parse("vyos", translate("vyos", model))
    for flag in (
        "host_network_used",
        "traffic_generated",
        "ssh_connectivity_asserted",
        "static_route_installation_or_reachability_asserted",
        "neighbor_discovery_packet_behavior_asserted",
        "router_advertisement_vrf_binding_asserted",
        "forwarding_asserted",
    ):
        assert provenance[flag] is False


def test_management_observations_keep_mismatches_without_exporting_raw_data(tmp_path):
    scratch, capture = tmp_path / "raw", tmp_path / "capture"
    scratch.mkdir()
    text = raw_readback(candidate().splitlines())
    text = text.replace('"gateway":"192.0.2.2"', '"gateway":"192.0.2.20"')
    text = text.replace("MAIN6BEGIN\n[]", 'MAIN6BEGIN\n[{"dst":"2001:db8:200::/64"}]')
    text = text.replace("FWD6BEGIN\n0", "FWD6BEGIN\n1").replace("192.0.2.1%MGMT:22", "0.0.0.0:22")
    (scratch / "mgmt.set").write_text(candidate())
    (scratch / "mgmt.raw.txt").write_text(text)
    assert sanitize(scratch, capture).returncode == 0
    provenance = (capture / "provenance.json").read_text()
    assert "192.0.2.20" not in provenance and "0.0.0.0:22" not in provenance
    assert json.loads(provenance)["kernel_checks"] == {
        "ipv4_table_1001_next_hop_matched": False,
        "ipv6_table_1001_next_hop_matched": True,
        "ipv4_exact_prefix_absent_from_main": True,
        "ipv6_exact_prefix_absent_from_main": False,
        "ipv4_global_forwarding_disabled": True,
        "ipv6_global_forwarding_disabled": False,
        "single_ipv4_listener_on_configured_address": False,
    }


def test_management_state_requires_complete_ordered_success_markers(tmp_path):
    original = raw_readback(candidate().splitlines())
    for index, text in enumerate(
        (
            original.replace("MAIN4END", ""),
            original.replace("SSH4BEGIN", "SSH4BEGIN\nSSH4BEGIN"),
            original.replace("RIB6BEGIN", "RIB6BEGIN\ninvalid-json"),
            original.replace("FWD4BEGIN\n0", "FWD4BEGIN\n"),
            original.replace("192.0.2.1%MGMT:22", "bogus"),
            original.replace("MAIN6BEGIN\n[]", 'MAIN6BEGIN\n[{"dst":"::/0"}]'),
        )
    ):
        scratch, capture = tmp_path / str(index), tmp_path / f"capture-{index}"
        scratch.mkdir()
        (scratch / "mgmt.set").write_text(candidate())
        (scratch / "mgmt.raw.txt").write_text(text)
        assert sanitize(scratch, capture).returncode != 0
        assert not capture.exists()


def test_second_management_trial_checks_kernel_state_separately_from_readback():
    capture = ROOT / "fixtures/captures/vyos/mgmt/trial-2"
    for filename in (
        "candidate.set",
        "running-readback.set",
        "vyos-iso.sha256",
        "vyos-iso-verification.txt",
    ):
        assert (capture / filename).read_bytes() == (capture.parent / filename).read_bytes()
    original = json.loads((capture.parent / "provenance.json").read_text())
    actual = json.loads((capture / "provenance.json").read_text())
    assert actual["capture_time_utc"] > original["capture_time_utc"]
    assert actual["phase"] == "mgmt"
    assert actual["minisign_verified"] and actual["commit_readback_confirmed"]
    assert actual["iso_sha256"] == original["iso_sha256"]
    assert actual["kernel_checks"] == {
        "ipv4_table_1001_next_hop_matched": True,
        "ipv6_table_1001_next_hop_matched": True,
        "ipv4_exact_prefix_absent_from_main": True,
        "ipv6_exact_prefix_absent_from_main": True,
        "ipv4_global_forwarding_disabled": True,
        "ipv6_global_forwarding_disabled": True,
        "single_ipv4_listener_on_configured_address": True,
    }
    for key in (
        "route_reachability_asserted",
        "forwarding_asserted",
        "traffic_generated",
        "neighbor_discovery_packet_behavior_asserted",
        "router_advertisement_vrf_binding_asserted",
        "ssh_connectivity_asserted",
        "host_network_used",
    ):
        assert actual[key] is False
