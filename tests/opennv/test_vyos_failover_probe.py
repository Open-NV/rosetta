"""Offline safety and report-contract tests for the VyOS failover probe."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.vyos.failover import probe, report

ROOT = Path(__file__).resolve().parents[2]
FAILOVER = ROOT / "lab/vyos/failover"


def test_candidate_is_exact_bond_candidate():
    assert probe.CANDIDATE == (ROOT / "lab/vyos/bond/candidate.set").read_text()
    assert len(probe.EXPECTED) == 7


def topology():
    return [
        {"ifname": "lo", "address": "00:00:00:00:00:00"},
        *[{"ifname": name, "address": mac} for name, mac in probe.MACS.items()],
    ]


def test_preflight_requires_exact_guest_nics_and_clean_routes_addresses():
    links = topology()
    probe.verify_preflight(links, [], [], "", links)
    with pytest.raises(probe.Failed, match="preflight_interfaces"):
        probe.verify_preflight(links[:-1], [], [], "", links[:-1])
    with pytest.raises(probe.Failed, match="preflight_interfaces"):
        probe.verify_preflight(links + [links[1]], [], [], "", links)
    wrong_mac = [dict(row) for row in links]
    wrong_mac[1]["address"] = "52:54:00:12:34:aa"
    with pytest.raises(probe.Failed, match="preflight_interfaces"):
        probe.verify_preflight(wrong_mac, [], [], "", wrong_mac)
    with pytest.raises(probe.Failed, match="preflight_addresses"):
        probe.verify_preflight(
            links,
            [{"ifname": "eth1", "addr_info": [{"family": "inet", "local": "203.0.113.9"}]}],
            [],
            "",
            links,
        )


def test_preflight_rejects_default_routes_existing_namespace_and_bond():
    links = topology()
    with pytest.raises(probe.Failed, match="preflight_routes"):
        probe.verify_preflight(
            links, [], [{"type": "unicast", "gateway": "198.51.100.1"}], "", links
        )
    with pytest.raises(probe.Failed, match="preflight_namespace"):
        probe.verify_preflight(links, [], [], "rosetta-failover-peer (id: 7)\n", links)
    with pytest.raises(probe.Failed, match="preflight_bond"):
        probe.verify_preflight(
            links, [], [], "", links + [{"ifname": "bond0", "linkinfo": {"info_kind": "bond"}}]
        )


def test_initial_configuration_allows_only_interface_defaults_and_revision_default():
    rows = [f"set interfaces ethernet {name}" for name in probe.ETHERNET]
    rows.append("set system config-management commit-revisions 20")
    assert len(probe.initial_defaults(rows)) == 4
    for bad in (
        rows + ["set interfaces ethernet eth0 mtu 1500"],
        rows + ["set system config-management commit-confirm action reload"],
        rows + ["set system config-management commit-revisions 21"],
        rows + ["set interfaces ethernet eth9"],
    ):
        with pytest.raises(probe.Failed):
            probe.initial_defaults(bad)


def test_readback_requires_exactly_all_seven_candidate_lines():
    initial = [f"set interfaces ethernet {name}" for name in probe.ETHERNET]
    assert probe.encode_readback(initial + probe.CANDIDATE.splitlines(), initial) == "1,1,1,1,1,1,1"
    for lines in (
        probe.CANDIDATE.splitlines()[:-1],
        probe.CANDIDATE.splitlines() + [probe.CANDIDATE.splitlines()[-1]],
        probe.CANDIDATE.splitlines() + ["set interfaces ethernet eth0 address 198.51.100.1/24"],
    ):
        with pytest.raises(probe.Failed, match="readback"):
            probe.encode_readback(initial + lines, initial)


def test_bond_status_parses_members_independently_and_rejects_duplicates_or_partial_status():
    text = """Bonding Mode: fault-tolerance (active-backup)
Currently Active Slave: eth0
Slave Interface: eth0
MII Status: up
Speed: 1000 Mbps
Duplex: full
Slave Interface: eth1
MII Status: down
Speed: Unknown
Duplex: Unknown
"""
    assert probe.parse_bond_status(text) == ("eth0", {"eth0": "up", "eth1": "down"})
    for bad in (
        text + "Slave Interface: eth1\nMII Status: up\n",
        text.replace("MII Status: down", "MII Status: unknown"),
        text.replace("Currently Active Slave: eth0", "Currently Active Slave: eth9"),
        text.replace("(active-backup)", "(balance-rr)"),
    ):
        with pytest.raises(ValueError):
            probe.parse_bond_status(bad)


def test_stubbed_probe_success_prints_contract_in_order(monkeypatch, capsys):
    monkeypatch.setattr(probe, "preflight", lambda: None)
    monkeypatch.setattr(probe, "configure_and_readback", lambda: "1,1,1,1,1,1,1")
    monkeypatch.setattr(probe, "setup_peer", lambda created: created.__setitem__(0, True))
    monkeypatch.setattr(
        probe,
        "_wait_active",
        lambda **kwargs: (
            ("eth0", {"eth0": "up", "eth1": "up"})
            if not kwargs
            else ("eth1", {"eth0": "down", "eth1": "up"})
        ),
    )
    statuses = iter(
        [
            ("eth0", {"eth0": "up", "eth1": "up"}),
            ("eth1", {"eth0": "down", "eth1": "up"}),
            ("eth1", {"eth0": "up", "eth1": "up"}),
        ]
    )
    monkeypatch.setattr(probe, "_bond_status", lambda: next(statuses))
    monkeypatch.setattr(probe, "_ping", lambda reason: (3, 3))
    monkeypatch.setattr(probe, "_link_flags", lambda *args: {"UP"})
    monkeypatch.setattr(probe, "run", lambda *args, **kwargs: "")
    monkeypatch.setattr(probe, "_cleanup", lambda created: True)

    status, details = probe.probe()
    assert status == "PASS"
    assert probe.marker(status, details).startswith("ROSETTA_FAILOVER status=PASS ")
    assert capsys.readouterr().out.splitlines() == [
        "ROSETTA_FAILOVER_READBACK 1,1,1,1,1,1,1",
        "ROSETTA_FAILOVER_STAGE base 3 3",
        "ROSETTA_FAILOVER_STAGE down 3 3",
        "ROSETTA_FAILOVER_SWITCHED",
        "ROSETTA_FAILOVER_STAGE restore 3 3",
    ]


def test_report_decodes_complete_progress_and_rejects_bad_order_or_counts():
    sha = "a" * 64
    progress = "\n".join(
        [
            f"start {sha}",
            "login",
            "shell",
            "verified",
            "started",
            "readback 1,1,1,1,1,1,1",
            "base 3 3",
            "down 3 3",
            "switched",
            "restore 3 3",
            "pass",
        ]
    )
    result = report.decode(progress, sha, 0)
    assert result["status"] == "pass"
    assert result["configuration_readback_verified"] is True
    assert result["metrics"]["restore_rx"] == 3
    for invalid in (
        progress.replace("down 3 3", "down 3 2"),
        progress.replace("down 3 3\nswitched", "switched\ndown 3 3"),
        progress.replace("readback 1,1,1,1,1,1,1", "readback 1,1,1"),
    ):
        with pytest.raises(ValueError):
            report.decode(invalid, sha, 0)
    failed = report.decode(f"start {sha}\nlogin\nfail switch_timeout", sha, 1)
    assert failed["status"] == "fail"
    assert failed["reason"] == "switch_timeout"


def test_report_build_uses_external_probe_digest_and_candidate_path(tmp_path):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    source = Path(probe.__file__).resolve()
    (scratch / "probe.py").write_bytes(source.read_bytes())
    sha = hashlib.sha256(source.read_bytes()).hexdigest()
    (scratch / "progress").write_text(f"start {sha}\nlogin\n", encoding="ascii")
    report_data = report.build_report(scratch, 1)
    assert report_data["status"] == "fail"
    assert report_data["physical_failover_asserted"] is False
    assert report_data["physical_interfaces_or_identifiers_exported"] is False


def test_identity_checks_accept_only_complete_and_correct_nic_sets():
    rows = [f"set interfaces ethernet {name} hw-id {mac}" for name, mac in probe.MACS.items()]
    assert len(probe.initial_defaults(rows)) == 4
    for bad in (rows[0].split(" hw-id")[0], rows[0].replace(":56", ":57")):
        with pytest.raises(probe.Failed):
            probe.initial_defaults([bad, *rows[1:]])


def test_counters_before_readback_do_not_count_as_partial_evidence():
    sha = "b" * 64
    with pytest.raises(ValueError):
        report.decode(
            f"start {sha}\nlogin\nshell\nverified\nstarted\nbase 3 3\nfail member_down", sha, 1
        )


def test_launch_and_result_use_hard_line_boundaries(monkeypatch, capsys):
    monkeypatch.setattr(probe, "probe", lambda: ("FAIL", "preflight"))
    assert probe.main() == 1
    assert (
        capsys.readouterr().out
        == "\nROSETTA_STARTED\n\nROSETTA_FAILOVER status=FAIL reason=preflight\n"
    )


def test_first_guest_attempt_lacks_a_confirmed_launch():
    result = json.loads(
        (Path(__file__).parents[2] / "fixtures/captures/vyos/failover/trial-1.json").read_text()
    )
    assert result["status"] == "fail" and result["last_step"] == "verified"
    assert result["reason"] == "incomplete"
    assert not result["configuration_readback_verified"] and not result["metrics"]
    assert not result["observations"] and not result["physical_failover_asserted"]


def test_second_guest_verified_candidate_member_change_and_traffic():
    folder = ROOT / "fixtures/captures/vyos/failover"
    result = json.loads((folder / "trial-2.json").read_text())
    earlier = json.loads((folder / "trial-1.json").read_text())
    assert result["status"] == "pass" and result["last_step"] == "complete"
    assert result["reason"] is None
    assert (
        result["candidate_sha256"]
        == earlier["candidate_sha256"]
        == hashlib.sha256((FAILOVER.parent / "bond/candidate.set").read_bytes()).hexdigest()
    )
    assert (
        result["probe_sha256"] == hashlib.sha256((FAILOVER / "probe.py").read_bytes()).hexdigest()
    )
    assert result["probe_sha256"] != earlier["probe_sha256"]
    assert (
        result["iso"]
        == earlier["iso"]
        == {"name": report.ISO_NAME, "sha256": report.ISO_SHA256, "signature_verified": True}
    )
    assert result["container"] == {"cpus": 1, "network": "none", "memory_gib": 3}
    assert result["guest"]["vcpus"] == 1
    assert result["configuration_readback_verified"] and result["readback_statement_count"] == 7
    assert result["active_member_switch_confirmed"] and result["member_restore_confirmed"]
    assert not result["physical_failover_asserted"]
    assert result["observations"] == [
        {"stage": "base", "rx": 3, "tx": 3},
        {"stage": "down", "rx": 3, "tx": 3},
        {"stage": "member-switch-confirmed"},
        {"stage": "restore", "rx": 3, "tx": 3},
    ]
    assert result["metrics"] == {
        f"{stage}_{direction}": 3
        for stage in ("base", "down", "restore")
        for direction in ("tx", "rx")
    }
