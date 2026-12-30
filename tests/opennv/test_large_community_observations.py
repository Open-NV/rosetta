"""Offline regression checks for captured IOS XE and SONiC large-community evidence."""

from __future__ import annotations

import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest

from lab.c8000v import replay_policy
from lab.sonic.largecomm import probe as sonic_probe
from opennv_rosetta import ConfigError, bgp_filters, large_community, parse

ROOT = Path(__file__).resolve().parents[2]
IOS_OUT = ROOT / "fixtures/captures/iosxe/c8000v-largecomm"
SONIC_OUT = ROOT / "fixtures/captures/sonic/largecomm"
CAMPAIGN_OUT = ROOT / "fixtures/captures/sonic/campaigns/sonic-large-communities-6"


def _digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _utc(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _typed_iosxe_large_community(text: str) -> str:
    """Decode only the captured IOS XE large-community lines into typed policy rows."""
    filters = bgp_filters.Filters()
    route_maps: dict[tuple[str, int], dict] = {}
    current: dict | None = None
    for raw in text.splitlines():
        if not raw:
            continue
        if raw.startswith("ip large-community-list "):
            filters.cli("iosxe", SimpleNamespace(parents=(), command=raw))
        elif raw.startswith("route-map "):
            fields = raw.split()
            assert len(fields) == 4 and fields[2] in {"permit", "deny"}
            key = (fields[1], int(fields[3]))
            assert key not in route_maps
            current = {"name": fields[1], "action": fields[2], "sequence": int(fields[3])}
            route_maps[key] = current
        elif raw.startswith(" "):
            assert current is not None and not raw.startswith("  ")
            command = raw[1:]
            assert large_community.cli("iosxe", current, command)
        else:
            raise AssertionError("unrecognized captured IOS XE syntax")
    groups = list(filters.groups.values())
    bgp_filters.validate({"bgp-filter": groups})
    definitions = {(group["profile"], group["name"]): group for group in groups}
    for row in route_maps.values():
        large_community.validate(row, definitions)
    return json.dumps(
        {
            "lists": sorted(groups, key=lambda item: item["name"]),
            "route_maps": sorted(
                route_maps.values(), key=lambda item: (item["name"], item["sequence"])
            ),
        },
        sort_keys=True,
    )


def test_iosxe_capture_hashes_exact_command_observations_and_typed_reorder():
    trial = json.loads((IOS_OUT / "trial-1.json").read_text())
    selected_path = IOS_OUT / "selected.cfg"
    readback_path = IOS_OUT / "readback.txt"
    selected = selected_path.read_text()
    readback = readback_path.read_bytes()
    candidate_path = ROOT / trial["candidate"]

    assert trial["platform"] == "iosxe" and trial["release"] == "17.18.5"
    assert trial["image"] == "c8000v-universalk9_8G_serial.17.18.05.qcow2"
    assert trial["image_sha512"] == (
        "4bada9586fe6caf77e39257bfb12090f01929dcf3102fd6fbfb44f5fd6b640167320c4e355e27015a00920de167330cc742db92a7310c451d1b50ded71edceac"
    )
    assert trial["resources"] == {
        "cpus": 1,
        "container_memory_gib": 6,
        "network": "none",
        "host_mounts": False,
    }
    assert trial["runner_revision"] == "1925981977e2601989a810b81405b352c80ba07e"
    assert trial["status"] == "complete" and trial["exit_code"] == 0
    assert trial["candidate_lines"] == len(selected.splitlines()) == 18
    assert trial["readback_scope"] == "complete" and trial["readback_verified"] is True
    assert all(
        trial[key] is False
        for key in (
            "policy_attached",
            "peer_tested",
            "route_selection_tested",
            "forwarding_tested",
            "persistence_tested",
            "restart_tested",
        )
    )
    assert trial["command_results"] == ["accepted"] * 18
    assert trial["selected_sha256"] == _digest(selected_path)
    assert trial["readback_sha256"] == sha256(readback).hexdigest()
    assert trial["runner_sha256"]["lab/c8000v/largecomm.cfg"] == _digest(candidate_path)
    # The shared launcher gained new phases after this observation.
    historical = {
        "lab/c8000v/Dockerfile": "058fa3ad189056f8c8e8d3d70b9153532c81d7010eb971a577a2c7e8701041b8",
        "lab/c8000v/run.sh": "2b98277096bea612b441b9242f8a825d515e692fdb267b166f5c796a3fed6ef8",
        "lab/c8000v/run-container.sh": "1fabafc7f55554c8ee550e10282158cce73518b13cf69cda0ee8b38918e720c6",
        "lab/c8000v/run-c8000v.exp": "e85541409dec8c4bc522ed0e7683519fec8b2769cd28e8bb7cabfea10ebce66d",
    }
    for relative, expected in trial["runner_sha256"].items():
        assert (
            historical[relative] if relative in historical else _digest(ROOT / relative)
        ) == expected

    evidence = replay_policy.verify(readback, mode="largecomm")
    assert replay_policy.matched(evidence, mode="largecomm")
    reconstructed = replay_policy.selected_config(evidence, mode="largecomm")
    assert reconstructed == selected
    assert [index for index, status in evidence["observed"] if status == "exact"] == [
        1,
        2,
        5,
        3,
        4,
        6,
        7,
        8,
        9,
        10,
        11,
        12,
        13,
        14,
        15,
        16,
        17,
        18,
    ]
    assert _typed_iosxe_large_community(reconstructed) == _typed_iosxe_large_community(
        candidate_path.read_text()
    )


def test_sonic_frr_capture_pins_parser_outcomes_and_keeps_invalid_literals_rejected():
    syntax = json.loads((SONIC_OUT / "syntax.json").read_text())
    provenance = json.loads((SONIC_OUT / "provenance.json").read_text())
    cases = json.loads(sonic_probe.CASES.read_text())
    assert syntax["cases_sha256"] == _digest(sonic_probe.CASES)
    assert syntax["cases_sha256"] == sonic_probe.CASES_SHA
    assert provenance["runner_revision"] == "bd971a0a8079b3e74337b3170b30095504e84ace"
    assert provenance["syntax"]["artifact_sha256"] == _digest(SONIC_OUT / "syntax.json")
    assert syntax["matched"] is False
    assert syntax["mode"] == "bgp-large-community-frr-syntax-only"
    assert (
        syntax["image_config_id"]
        == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934"
    )
    assert (
        syntax["archive_sha256"]
        == "70edc08645b119c226d217b0be2265e79af7dd9c52c23e5317e5d214f29b7f15"
    )
    assert syntax["network"] == "none" and syntax["read_only_root"] is True
    assert syntax["config_db_applied"] is False
    assert syntax["routing_daemons_started"] is False and syntax["traffic_generated"] is False
    assert syntax["daemons"]["bgpd"] == {"executable": True, "packaged_setting": "no"}
    mismatches = {
        case["id"]
        for case in cases
        if not sonic_probe.shared.accepted(case, syntax["results"][case["id"]])
    }
    assert mismatches == {
        "largecomm-set-none-control",
        "largecomm-selective-delete",
        "largecomm-malformed-triple",
        "largecomm-overflow",
    }
    assert set(provenance["syntax"]["unexpected"]) == mismatches
    for relative, expected in provenance["syntax"]["runner_sha256"].items():
        assert _digest(ROOT / relative) == expected

    for source in (
        "route-map BAD permit 10\n set large-community 65000:1\n",
        "route-map BAD permit 10\n set large-community 4294967296:1:1\n",
    ):
        with pytest.raises(ConfigError):
            parse("iosxe", source)


def test_sonic_campaign_is_six_configdb_only_cases_with_matching_input_and_runner_hashes():
    campaign = json.loads((ROOT / "lab/sonic/campaign-large-communities-6.json").read_text())
    manifest = json.loads((CAMPAIGN_OUT / "manifest.json").read_text())
    provenance = json.loads((SONIC_OUT / "provenance.json").read_text())
    research = json.loads((ROOT / "fixtures/research/sonic.json").read_text())
    source_cases = {case["id"]: case for case in research}
    capture_files = sorted(CAMPAIGN_OUT.glob("sonic-*.json"))

    assert campaign["campaign_id"] == manifest["campaign_id"] == "sonic-large-communities-6"
    assert (
        campaign["source_revision"]
        == manifest["source_revision"]
        == ("cbd805516d447590cbfaa934ee0a444a66673b2f")
    )
    assert provenance["runner_revision"] == "bd971a0a8079b3e74337b3170b30095504e84ace"
    assert manifest["artifact_sha256"] == campaign["artifact_sha256"]
    assert manifest["image_config_id"] == campaign["image_config_id"]
    assert manifest["build_label"] == campaign["build_label"]
    assert manifest["passed"] == 6 and manifest["failed"] == 0
    assert len(capture_files) == 6
    assert provenance["configdb"]["exit_code"] == 0
    assert provenance["configdb"]["artifact_sha256"]["manifest.json"] == _digest(
        CAMPAIGN_OUT / "manifest.json"
    )
    # The launcher subsequently gained a separate VXLAN validation command.
    # tools/runner_history.py also checks the original blob against Git.
    assert provenance["runner_revision"] == "bd971a0a8079b3e74337b3170b30095504e84ace"
    original = provenance["configdb"]["runner_sha256"]
    assert (
        original["lab/sonic/run.sh"]
        == "f9dd2cf3a7633246e6bd1780a5674c7becbae56cb462b608593c31185ae4f704"
    )
    assert set(original) == {
        "lab/sonic/" + name
        for name in (
            "campaign-large-communities-6.json",
            "run.sh",
            "export_campaign.py",
            "verify_readback.py",
            "compare_campaign.py",
        )
    }
    for relative, expected in original.items():
        # Both launch and comparison utilities have evolved. The original
        # Git objects are checked by tools/runner_history.py.
        if relative == "lab/sonic/compare_campaign.py":
            assert expected == "542d08b3e3e33e7179d68546982586aa17b63355ebd5847a7856199477ab433d"
        elif relative != "lab/sonic/run.sh":
            assert _digest(ROOT / relative) == expected

    assert provenance["configdb"]["started_utc"] == "2026-12-29T16:41:38Z"
    assert provenance["configdb"]["finished_utc"] == "2026-12-29T16:42:34Z"
    ios_trial = json.loads((IOS_OUT / "trial-1.json").read_text())
    assert _utc(ios_trial["started_utc"]) < _utc(ios_trial["finished_utc"])
    syntax_capture_time = json.loads((SONIC_OUT / "syntax.json").read_text())["captured_utc"]
    assert _utc(provenance["syntax"]["started_utc"]) <= _utc(provenance["syntax"]["finished_utc"])
    assert _utc(provenance["syntax"]["started_utc"]) <= _utc(syntax_capture_time)
    assert _utc(syntax_capture_time) < _utc(provenance["configdb"]["started_utc"])
    assert _utc(ios_trial["finished_utc"]) < _utc(provenance["syntax"]["started_utc"])
    assert _utc(provenance["configdb"]["started_utc"]) < _utc(
        provenance["configdb"]["finished_utc"]
    )

    cases_by_id = {item["case_id"]: item for item in manifest["cases"]}
    assert set(cases_by_id) == set(campaign["source_fixture_ids"])
    observed_modes = set()
    for path in capture_files:
        item = json.loads(path.read_text())
        case_id = item["case_id"]
        assert provenance["configdb"]["artifact_sha256"][path.name] == _digest(path)
        source = source_cases[case_id]
        assert item["schema"] == "opennv-rosetta-sonic-configdb-capture/v1"
        assert item["status"] == cases_by_id[case_id]["status"] == "passed"
        assert item["input_sha256"] == cases_by_id[case_id]["input_sha256"]
        assert sha256(source["native"].encode()).hexdigest() == item["input_sha256"]
        assert item["artifact"]["sha256"] == manifest["artifact_sha256"]
        assert item["artifact"]["config_id"] == manifest["image_config_id"]
        assert item["provenance"]["database"] == "CONFIG_DB"
        assert item["provenance"]["campaign_id"] == campaign["campaign_id"]
        assert item["expected_config"] == item["sanitized_readback_config"]
        assert set(item["expected_config"]) == {"BGP_GLOBALS", "BGP_NEIGHBOR", "BGP_NEIGHBOR_AF"}
        assert item["issues"] == []
        neighbor_af = next(iter(item["expected_config"]["BGP_NEIGHBOR_AF"].values()))
        observed_modes.add(neighbor_af["send_community"])
    assert observed_modes == {"standard", "large", "all"}
