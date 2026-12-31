"""Replay the actual SONiC storage and live team-device trials offline."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.sonic.export_campaign import canonical_input
from lab.sonic.lag import diagnostics, guest, run
from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig
from opennv_rosetta.sonic_paths import validate

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab/sonic"
CAP = ROOT / "fixtures/captures/sonic"
PLAN = json.loads((LAB / "campaign-lag-modes-6.json").read_bytes())
RESEARCH = {r["id"]: r for r in json.loads((ROOT / "fixtures/research/sonic.json").read_bytes())}
CAMPAIGN = CAP / "campaigns" / PLAN["campaign_id"]


def test_storage_trial_keeps_all_six_inputs_and_names_in_the_combined_test():
    manifest = json.loads((CAMPAIGN / "manifest.json").read_bytes())
    assert manifest["passed"] == 6 and not manifest["failed"]
    assert [r["case_id"] for r in manifest["cases"]] == PLAN["source_fixture_ids"]
    live = run.inputs()
    assert set(live["PORT"]) == {f"Ethernet{n * 4}" for n in range(12)}
    for i, key in enumerate(PLAN["source_fixture_ids"]):
        result = json.loads((CAMPAIGN / f"{key}.json").read_bytes())
        assert result["status"] == "passed" and not result["issues"]
        assert result["artifact"]["config_id"] == run.IMAGE == manifest["image_config_id"]
        assert (
            result["artifact"]["sha256"]
            == run.PIN["artifact_sha256"]
            == manifest["artifact_sha256"]
        )
        native = RESEARCH[key]["native"]
        expected = json.loads(native)
        assert result["expected_config"] == result["sanitized_readback_config"] == expected
        assert result["input_sha256"] == hashlib.sha256(canonical_input(expected)).hexdigest()
        checked = validate(native)
        assert checked.known_tables == 2
        assert checked.invalid_fields == checked.unverified_fields == checked.unverified_tables == 0
        assert json.loads(translate("sonic", parse("sonic", native))) == expected
        parent = f"PortChannel{10 * (i + 1)}"
        assert live["PORTCHANNEL"][parent] == {
            **expected["PORTCHANNEL"]["PortChannel10"],
            "admin_status": "up",
        }
        for n in range(2):
            assert live["PORTCHANNEL_MEMBER"][f"{parent}|Ethernet{8 * i + 4 * n}"] == {}
        check = check_device("sonic", native, readback=native)
        assert check.candidate.round_trip and not check.passed_offline_checks
        assert "sonic-portchannel-runner-and-peer-review-required" in check.candidate.issues
        assert (
            "sonic-static-bundle-conflicts-with-pinned-team-manager" in check.candidate.issues
        ) == key.endswith("-static")
        if "implicit" in key:
            with pytest.raises(ConfigError):
                to_openconfig(parse("sonic", native), platform="sonic")


def test_lacp_policy_from_another_platform_is_the_one_stored_on_the_switch():
    oc = json.loads((ROOT / "examples/iosxe-lacp.json").read_bytes())
    target = from_openconfig(
        oc,
        platform="sonic",
        interface_map={
            "Port-channel10": "PortChannel10",
            "GigabitEthernet1/0/1": "Ethernet0",
            "GigabitEthernet1/0/2": "Ethernet4",
        },
    )
    record = json.loads((CAMPAIGN / "sonic-lag-mode-fast.json").read_bytes())
    assert json.loads(translate("sonic", target)) == record["sanitized_readback_config"]


def test_stored_settings_did_not_produce_live_bundles():
    folder = CAP / "lag"
    assert (
        run.digest(folder / "trial.json")
        == "aef4d2f4bdf8670d656ea2e43ebaa42fb53914705e058898e06ef73865c1c8e8"
    )
    assert (
        run.digest(folder / "diagnostics.json")
        == "64d2fec94ccf9c8e4a168fef24ee9c7151a40dcbb2e6cb7b80ca90a11d89703c"
    )
    report = json.loads((folder / "trial.json").read_bytes())
    assert report["complete"] and report["removed"] and report["network"] == "none"
    assert (
        report["image_config_id"] == run.IMAGE
        and report["archive_sha256"] == PLAN["artifact_sha256"]
    )
    assert not report["peer_lacp_responses"] and not report["forwarding_tested"]
    assert report["inputs_sha256"] == run.hashes()
    observed = report["observation"]
    ports = run.inputs()
    for point in ("before", "first", "later", "removed_groups"):
        row = observed[point]
        applied = point in ("first", "later")
        assert row["members"] == (12 if applied else 0)
        assert row["config"] == dict.fromkeys(ports["PORTCHANNEL"], applied)
        assert row["runner"] == dict.fromkeys(ports["PORTCHANNEL"])
        assert row["state"] == row["linux"] == row["application"] == []
        if applied:
            assert row["carrier"] == 12 and "teammgrd" in row["running"]
    assert "teamsyncd" in observed["later"]["running"]
    for key in ("initial_frames", "later_frames"):
        assert observed[key] == {port: {} for port in ports["PORT"]}
    diag = json.loads((folder / "diagnostics.json").read_bytes())
    assert not diag["team_module_listed"]
    assert diag["errors"].keys() == ports["PORTCHANNEL"].keys()
    for status in diag["errors"].values():
        assert status["Failed to create team device"] > 0 and status["Operation not supported"] > 0


@pytest.mark.parametrize(
    "bits,label", [(0, "passive-slow"), (1, "active-slow"), (2, "passive-fast"), (3, "active-fast")]
)
def test_actor_probe_distinguishes_rate_and_activity_and_ignores_other_frames(bits, label):
    frame = bytearray(124)
    frame[:6] = bytes.fromhex("0180c2000002")
    frame[12:18] = bytes.fromhex("880901010114")
    frame[32] = bits | 4
    frame[36:38] = bytes.fromhex("0214")
    assert guest.actor(frame) == label
    assert guest.actor(frame[:40]) is None
    for offset in (0, 13, 14, 15, 16, 17, 36, 37):
        bad = frame.copy()
        bad[offset] ^= 1
        assert guest.actor(bad) is None


def test_diagnostics_only_count_the_correct_port_channel():
    result = diagnostics.counts(
        [
            "teamd_PortChannel100[1]: Operation not supported",
            "teamd_PortChannel10[1]: Operation not supported PRIVATE",
        ]
    )
    assert result["PortChannel10"]["Operation not supported"] == 1
    assert "PRIVATE" not in str(result)
