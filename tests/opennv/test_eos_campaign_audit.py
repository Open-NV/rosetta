"""Preserve failed cEOS attempts separately from scoped readback and model success."""

import json

import pytest

from tools.eos_campaign_audit import (
    EOS,
    HISTORY,
    PACKET,
    ROOT,
    inspect_case,
    ledger,
    reports,
    summary,
)


def test_captured_reports_are_complete_and_replayable():
    records = list(reports())
    assert len({r["record"] for r in records}) == len(records)
    assert {r["record"] for r in records if r["plan_check"] == "historical"} == HISTORY
    assert {r["record"] for r in records if r["plan_check"] == "packet-extended"} == {PACKET}
    assert ledger(records) == (ROOT / "inventory/eos-campaigns.psv").read_text(encoding="utf-8")
    totals = summary(records)
    assert totals["checks"] >= 478
    guide = (ROOT / "docs/recorded-readbacks.md").read_text()
    for label, key in (
        ("Selected lines matched", "passed"),
        ("CLI rejected a command", "cli_rejected"),
        ("Unexpected prompt", "prompt_mismatch"),
        ("Expected lines missing after accepted commands", "readback_mismatch"),
    ):
        assert f"| {label} | {totals['status'][key]} |" in guide
    assert f"{totals['checks']} attempts in {len(records)} reports" in guide
    assert f"{totals['offline_pass']} passed all offline checks" in guide
    for key, phrase in (
        ("identical", "were identical"),
        ("equivalent-model", "produced equivalent structured data"),
        ("unavailable", "lacked a complete standalone comparison"),
    ):
        assert f"{totals['comparison'][key]} {phrase}" in guide
    assert sum(totals["comparison"].values()) == totals["status"]["passed"]
    assert (
        totals["offline_pass"]
        <= totals["comparison"]["identical"] + totals["comparison"]["equivalent-model"]
    )
    for record in records:
        for case in record["cases"]:
            assert (case["status"] == "passed") == ("comparison" in case)
            if case.get("offline_pass"):
                assert case["comparison"] in {"identical", "equivalent-model"}
            assert not {"commands", "expected_readback", "readback"}.intersection(case)


def test_passive_trials_count_only_the_two_initial_cli_cases_per_guest():
    baselines = {r["record"]: r for r in reports() if r["record"].startswith("isis/passive/")}
    assert set(baselines) == {f"isis/passive/trial-{n}/baseline.json" for n in range(1, 7)}
    for record in baselines.values():
        assert record["plan_check"] == "current-plan"
        assert [c["status"] for c in record["cases"]] == ["passed", "passed"]


@pytest.mark.parametrize("attribute", ["config_sha256", "case_set_id", "raw_cli_retained"])
def test_peer_files_cannot_mask_a_changed_or_unrelated_baseline(tmp_path, monkeypatch, attribute):
    from tools import eos_campaign_audit

    rel = "isis/passive/trial-1"
    source, target = EOS / rel, tmp_path / rel
    target.mkdir(parents=True)
    (target / "baseline.json").write_bytes((source / "baseline.json").read_bytes())
    peer = json.loads((source / "observations.json").read_bytes())
    del peer[attribute]
    (target / "observations.json").write_text(json.dumps(peer))
    monkeypatch.setattr(eos_campaign_audit, "EOS", tmp_path)
    with pytest.raises(ValueError, match="Inconsistent cEOS evidence"):
        list(reports())


def historical_case(status):
    trial = json.loads((EOS / "campaign/trial-1.json").read_bytes())
    return next(c for c in trial["cases"] if c["status"] == status)


@pytest.mark.parametrize("status", ["prompt_mismatch", "cli_rejected", "readback_mismatch"])
def test_negative_result_cannot_be_promoted_by_relabeling(status):
    case = historical_case(status)
    assert inspect_case(case, "example") == {"id": case["id"], "status": status}
    case["status"] = "passed"
    with pytest.raises(ValueError):
        inspect_case(case, "example")


def test_omission_extra_output_or_skipped_command_blocks_positive_check():
    for mutation in ("skip", "omit", "extra"):
        case = historical_case("passed")
        if mutation == "skip":
            case["commands"][0]["status"] = "not_run"
        elif mutation == "omit":
            case["readback"].pop()
        else:
            case["readback"].append("unexpected configuration")
        with pytest.raises(ValueError, match="Inconsistent cEOS evidence") as exc:
            inspect_case(case, "historical")
        assert "unexpected configuration" not in str(exc.value)


def test_readback_order_and_per_trial_exceptions_are_visible():
    trial = json.loads((EOS / "pvlan/trial-1.json").read_bytes())
    selected = next(c for c in trial["cases"] if c["id"] == "pvlan-secondary-trunk")
    # The attachment matches on the guest. The definitions needed to resolve
    # the primary/secondary relationship are in separate cases in this trial.
    assert selected["expected_readback"] != selected["readback"]
    assert inspect_case(selected, "pvlan") == {
        "id": "pvlan-secondary-trunk",
        "status": "passed",
        "comparison": "unavailable",
        "offline_pass": False,
    }


@pytest.mark.parametrize(
    "attribute", ["removed", "container", "plan_sha256", "exit_status", "artifact_sha256"]
)
def test_guard_diagnostics_are_checked_separately_from_campaigns(tmp_path, monkeypatch, attribute):
    from tools import eos_campaign_audit

    rel = "source-guard/trial-1"
    source, target = EOS / rel, tmp_path / rel
    target.mkdir(parents=True)
    (target / "observations.json").write_bytes((source / "observations.json").read_bytes())
    meta = json.loads((source / "provenance.json").read_bytes())
    evidence = target / "provenance.json"
    evidence.write_text(json.dumps(meta))
    monkeypatch.setattr(eos_campaign_audit, "EOS", tmp_path)
    assert not list(reports())
    del meta[attribute]
    evidence.write_text(json.dumps(meta))
    with pytest.raises(ValueError, match="Inconsistent cEOS evidence"):
        list(reports())
