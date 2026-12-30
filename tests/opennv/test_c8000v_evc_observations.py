"""Check the IOS XE lab projections against the pinned plans and local parser."""

import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from lab.c8000v import evc_report, replay_evc
from opennv_rosetta import check_device

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
BASE = FIXTURES / "captures/iosxe/c8000v-evc"


def replay(number, digest, phase, plan_sha, case):
    folder = BASE / f"trial-{number}"
    index = folder / "provenance.json"
    assert sha256(index.read_bytes()).hexdigest() == digest
    info = json.loads(index.read_bytes())
    assert info["trial"] == number and info["exit_code"] == 0 and info["removed"]
    assert datetime.fromisoformat(info["started_utc"]) < datetime.fromisoformat(
        info["finished_utc"]
    )
    assert not any(
        info[f"{item}_tested"] for item in ("forwarding", "managed", "persistence", "peer")
    )
    assert info["candidate"] == f"lab/c8000v/{phase}.psv"
    assert info["runner_sha256"][info["candidate"]] == plan_sha
    assert info["artifact_sha256"] == {
        p.name: sha256(p.read_bytes()).hexdigest() for p in folder.iterdir() if p != index
    }
    assert set(info["selected_lines"]) == {"baseline", "first", "repeat"}
    raw = folder / "projection.txt"
    assert evc_report.summary(raw, phase) == info["command_results"]
    observed = evc_report.selected(raw, phase)
    assert observed == (folder / "selected.cfg").read_text()
    candidate = (folder / "candidate.cfg").read_text()
    plan = replay_evc.plan(phase)
    assert candidate == "".join(
        " " * evc_report._depth(parent, plan) + command + "\n" for _, parent, _, command, _ in plan
    )
    example = next(
        r
        for r in json.loads((FIXTURES / "research/iosxe.json").read_bytes())
        if r["id"] == "iosxe-efp-policer-" + case
    )
    assert candidate == example["native"]
    result = check_device("iosxe", candidate, readback=observed)
    assert not result.passed_offline_checks
    assert result.candidate.round_trip and not result.candidate.unresolved
    assert "iosxe-efp-qos-direction-and-hardware-review-required" in result.candidate.issues
    return info, result


def test_8000v_short_rate_is_a_negative_device_example():
    info, result = replay(
        1,
        "9a602a12df647cacde6af468570b8fd081a5ca031ea57ccd96c21950a8227083",
        "evc",
        replay_evc.PLAN_SHA256,
        "lab-shorthand",
    )
    assert info["runner_revision"] == "2f5b98999b111ad7c4a984b239de6a794b7c2175"
    assert info["command_results"]["counts"] == {
        "baseline-default": 2,
        "readback": 9,
        "rejected": 1,
        "unobserved": 1,
    }
    grades = info["command_results"]["by_id"]
    assert grades["police"] == "rejected"
    assert grades["match-cos"] == "unobserved"
    assert grades["no-ip"] == grades["interface"] == "baseline-default"
    assert {
        grades[key]
        for key in (
            "evc",
            "service-instance",
            "encapsulation",
            "rewrite",
            "bridge-domain",
            "service-policy",
        )
    } == {"readback"}
    assert "iosxe-police-3000-c8000v-lab-rejection" in result.candidate.issues
    assert result.comparison == "unavailable"


def test_observed_rejection_is_not_generalized_to_other_inputs():
    native = (BASE / "trial-1/candidate.cfg").read_text()
    for command in (
        "police 1000000",
        "police 3000 1024 conform-action transmit exceed-action drop",
    ):
        item = check_device("iosxe", native.replace("police 3000", command)).candidate
        assert item.round_trip
        assert "iosxe-police-3000-c8000v-lab-rejection" not in item.issues


def test_8000v_explicit_policer_and_alternate_cos_spacing():
    from opennv_rosetta import parse, translate

    info, result = replay(
        2,
        "e0f1a3413ffeb239997a45429643de3be523c0c89dcd9c7b88bcfad86c0bd0c4",
        "evc-explicit",
        replay_evc.EXPLICIT_SHA256,
        "lab-cir",
    )
    assert info["runner_revision"] == "6c73e6781e0ab25c9d927ec44cc27e191bb68344"
    previous = json.loads((BASE / "trial-1/provenance.json").read_bytes())
    assert (
        previous["finished_utc"] <= info["started_utc"]
        and previous["image_sha512"] == info["image_sha512"]
    )
    assert info["command_results"]["counts"] == {
        "baseline-default": 2,
        "readback": 12,
        "alternate": 1,
    }
    grades = info["command_results"]["by_id"]
    assert grades["match-cos"] == "alternate"
    assert grades["no-ip"] == grades["interface"] == "baseline-default"
    assert {grades[key] for key in ("police", "conform", "exceed", "service-policy")} == {
        "readback"
    }
    assert result.comparison == "equivalent-model"
    selected = (BASE / "trial-2/selected.cfg").read_text()
    assert " match cos  2\n" in selected
    model = parse("iosxe", selected)
    rendered = translate("iosxe", model)
    assert "police cir 1000000 bc 32000" in rendered
    assert parse("iosxe", rendered) == model
    for token in ("conform-action transmit", "exceed-action drop"):
        missing = "\n".join(line for line in selected.splitlines() if line.strip() != token) + "\n"
        assert check_device("iosxe", rendered, readback=missing).comparison == "unavailable"
