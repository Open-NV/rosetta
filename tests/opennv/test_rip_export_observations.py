"""Replay the selected Ethernet RIPv2 control-plane evidence offline."""

import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from lab.eos.rip.export import run as eos
from opennv_rosetta import check_device

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "fixtures"


def checksum(path):
    return sha256(path.read_bytes()).hexdigest()


def research(platform, stage):
    data = json.loads((FIXTURES / f"research/{platform}.json").read_bytes())
    native = next(
        r["native"] for r in data if r["id"] == f"{platform}-rip-policy-transition-{stage}"
    )
    result = check_device(platform, native).candidate
    assert result.round_trip and not result.unresolved
    assert "redistribution-route-export-review-required" in result.issues
    return native


def trial(platform, n, digest):
    folder = FIXTURES / f"captures/{platform}/rip-export/trial-{n}"
    index = folder / "provenance.json"
    assert checksum(index) == digest
    info = json.loads(index.read_bytes())
    assert (info["trial"], info["platform"]) == (n, platform)
    assert info["container"] == dict(
        network="none",
        cpu_limit=1,
        memory_limit_bytes=3221225472,
        mounts=0 if platform == "eos" else 3,
    )
    assert info["removed"] and not info["forwarding_tested"] and not info["startup_saved"]
    assert info["command"] == f"bash lab/{platform}/run.sh rip-export"
    assert info["artifact_sha256"] == {p.name: checksum(p) for p in folder.iterdir() if p != index}
    assert info["runner_revision"] and info["runner_sha256"]
    assert datetime.fromisoformat(info["started_utc"]) < datetime.fromisoformat(
        info["finished_utc"]
    )
    name = "static-redistribution-export.json" if platform == "eos" else "trial.json"
    return folder, info, json.loads((folder / name).read_bytes())


def test_eos_static_export_selection_and_withdrawal():
    _, first, failed = trial(
        "eos", 1, "8ab5e8b1288f8e0ad5196a0bd4166c234620592533d9a64f0e278948ee52936c"
    )
    _, second, passed = trial(
        "eos", 2, "ef0e50866e5b429c0486fec8a016d088baadf1c23f2b0eed2bca136de686ec35"
    )
    assert first["exit_status"] == 1 and not first["peer_window_completed"]
    assert (
        failed["status"] == "failed" and failed["failure_category"] == "static_route_not_installed"
    )
    assert failed["stages"] == [] and "installed_static_prefixes" not in failed
    assert first["finished_utc"] <= second["started_utc"]
    assert second["exit_status"] == 0 and second["peer_window_completed"]
    assert first["docker_image_id"] == second["docker_image_id"]
    assert passed["status"] == "passed"
    disabled = research("eos", "shutdown")
    assert disabled == eos.CONFIG_PATH.read_text()
    selected = "\n".join(passed["config_readback_lines"]) + "\n"
    assert selected == disabled.replace(" no shutdown\n", "")
    # A selected subset is not evidence of a full equivalent readback.
    assert check_device("eos", disabled, readback=selected).comparison == "different"
    active = research("eos", "active")
    assert active == disabled.removesuffix(" shutdown\n") + " no shutdown\n"
    expected = active
    for prefix in eos.PREFIXES:
        expected = expected.replace(f"ip route {prefix} Null0\n", "")
    assert research("eos", "withdrawn") == expected
    for data in (failed, passed):
        assert data["cleanup_verified"] and not data["data_forwarding_asserted"]
        assert data["candidate_sha256"] == checksum(eos.CONFIG_PATH)
        assert data["config_readback_lines"] == eos.checked_config()[1]
        assert data["missing_candidate_indices"] == []
        assert not data["raw_cli_retained"]
    assert passed["explicit_no_shutdown_readback"] and passed["denied_static_retained"]
    assert passed["worker_sha256"] == sha256(eos.worker_source().encode()).hexdigest()
    assert passed["installed_static_prefixes"] == [*eos.PREFIXES, "198.18.5.0/24"]
    for key, mask in (
        ("initial_route_state", [True, True, True]),
        ("final_route_state", [False, False, True]),
    ):
        assert [r["prefix"] for r in passed[key]] == passed["installed_static_prefixes"]
        assert [r["in_static_table"] for r in passed[key]] == mask
        assert [r["route_type"] != "absent" for r in passed[key]] == mask
    assert passed["observation_order"] == ["shutdown", "active", "withdrawn"]
    assert not passed["denied_prefix_exported"]
    for row, name, mask, count, duration in zip(
        passed["stages"],
        passed["observation_order"],
        ("00", "11", "00"),
        (0, 8, 4),
        (35, 75, 35),
        strict=True,
    ):
        assert row["name"] == name and not row["denied_prefix_reachable"]
        assert row["live_mask"] == mask == passed[name + "_live_mask"]
        assert passed[name + "_window_seconds"] == duration
        assert row["updates"] == count == passed[name + "_updates"]
    assert set(passed["stages"][-1]["poison_prefixes"]) == set(eos.PREFIXES)
    assert passed["withdrawn_poison_prefixes"] == passed["stages"][-1]["poison_prefixes"]


def test_vyos_policy_swap_and_route_withdrawal():
    from lab.vyos.rip_export import bundle, probe

    directory, record, data = trial(
        "vyos", 1, "140a7b5de585fa7d15b9372d0645ff1666113f6eaeb1e78938a8fd44b5b3067c"
    )
    assert record["exit_status"] == 0 and record["peer_window_completed"]
    assert record["signature_verified"] and record["qemu"]["cpu_count"] == 1
    assert data["status"] == "pass" and data["reason"] is None
    assert data["archive_sha256"] == sha256(bundle.archive()).hexdigest()
    assert data["last_step"] == "observed WITHDRAWAL"
    assert len(data["claims"]) == 4 and all(data["claims"].values())
    assert not data["packet_forwarding_tested"] and not data["authentication_tested"]
    assert not data["independent_router_interoperability_tested"]
    assert data["readback_statements"] == {"24": 19, "25": 19, "WITHDRAW": 18}
    assert (
        record["candidate_sha256"]
        == data["candidate_sha256"]
        == {
            key: sha256(text.encode()).hexdigest()
            for key, text in zip(("24", "25"), probe.CASES, strict=True)
        }
    )
    for stage, source, stored in (
        ("permit-24", probe.CASE24, "case-24.set"),
        ("permit-25", probe.CASE25, "case-25.set"),
        (
            "withdrawn",
            probe.CASE25.replace(
                "set protocols static route 198.51.100.128/25 next-hop 192.0.2.14\n", ""
            ),
            "withdrawal.set",
        ),
    ):
        assert source == research("vyos", stage)
        report = check_device("vyos", source, readback=(directory / stored).read_text())
        assert report.comparison == "equivalent-model" and not report.passed_offline_checks
    for stage in ("24", "25"):
        assert data["observations"][stage] == dict(
            negative_absence_updates=13,
            positive_updates=13,
            valid_updates=13,
            withdrawal_poison_updates=0,
        )
    assert data["observations"]["WITHDRAWAL"] == dict(
        negative_absence_updates=16,
        positive_updates=0,
        valid_updates=16,
        withdrawal_poison_updates=16,
    )
