"""Batch compatibility, restore verification, and counting without a live switch."""

import json
from types import SimpleNamespace

import pytest

from lab import batch
from lab.eos.campaign import compare, reuse, run

NAMES = ("campaign-standard-acl", "campaign-pvlan", "campaign-route-metric-2")
IDS = ["eos-standard-acl-v1", "eos-pvlan-v1", "eos-route-metric-v2"]


def test_groups_share_one_guest_and_private_directory(tmp_path):
    jobs, _ = batch.arguments([value for name in NAMES for value in ("--eos", name)])
    assert jobs == [batch.Job("eos", NAMES)]
    cmd, env = batch.prepare(jobs[0], tmp_path / "eos", tmp_path)
    assert cmd[2:] == ["batch-readback", *NAMES]
    assert env["ROSETTA_BATCH_PROFILE"] == "eos"
    assert reuse.plan(NAMES) == IDS
    for name, key in reuse.PLANS.items():
        assert run.get_case_set(key)[0] == key
        assert batch.arguments(["--eos", name])[0][0].args == (name,)


@pytest.mark.parametrize(
    "other", [NAMES[0], "bgp-reflector", "campaign-link-openconfig", "unknown"]
)
def test_incompatible_or_duplicate_requests_never_discard_a_group(other):
    with pytest.raises(SystemExit):
        batch.arguments(["--eos", NAMES[0], "--eos", other])


@pytest.mark.parametrize(
    "failure", [None, "partial", "different", "readback", "restore", "rejected"]
)
def test_stop_before_next_group_on_failed_restore_or_readback(failure, tmp_path):
    events = []
    initial = "! device: switch\ninterface Ethernet1\nend"

    class Cli:
        def command(self, text, mode, retries):
            assert mode == "exec" and not retries
            events.append(text)
            if text == "show running-config":
                if failure == "partial":
                    return initial[:-4]
                if failure == "different" and reuse.RESTORE in events:
                    return initial.replace("Ethernet1", "Ethernet2")
                return initial
            if text == reuse.RESTORE and failure == "restore":
                raise run.CampaignError("restore failed")

        def close(self):
            events.append("closed")

    def readback(cid, case_set):
        events.append(case_set)
        path = tmp_path / "result.json"
        if failure == "rejected" and case_set == IDS[1]:
            path.write_text(json.dumps({"overall_status": "mismatches"}))
            return 1, path
        path.write_text(json.dumps({"overall_status": "preflight_or_session_failure"}))
        return int(failure == "readback"), path

    runner = SimpleNamespace(
        CampaignCli=lambda *_: Cli(),
        verify_owned_container=lambda cid: events.append(("owned", cid)),
        get_case_set=run.get_case_set,
        RUN_DEADLINE_SECONDS=90,
        run_campaign=readback,
    )
    if failure and failure != "rejected":
        with pytest.raises((ValueError, run.CampaignError)):
            reuse.execute("guest", NAMES, runner)
        assert IDS[1] not in events
    else:
        result = reuse.execute("guest", NAMES, runner)
        assert result == {
            "case_sets": IDS,
            "verified_restores": 3,
            "mismatches": [IDS[1]] if failure else [],
        }
        assert events.count(reuse.SAVE) == 1
        assert events.count(("owned", "guest")) == 4
        assert [event for event in events if event in IDS or event == reuse.RESTORE] == [
            item for case in IDS for item in (case, reuse.RESTORE)
        ]
    assert events[-1] == "closed"


def test_counters_require_complete_distinct_validated_reports(tmp_path, monkeypatch):
    folder = tmp_path / "campaign"
    folder.mkdir()
    result = {"case_sets": IDS, "verified_restores": 3, "mismatches": []}
    (tmp_path / "restores.json").write_text(json.dumps(result))
    monkeypatch.setattr(compare, "differences", lambda data: [])

    def read():
        return compare.counts(NAMES, tmp_path, lambda path: None)

    for index, key in enumerate(IDS):
        report = {"case_set_id": key, "overall_status": "passed", "cases": [{"status": "passed"}]}
        path = folder / f"campaign-{index}.json"
        path.write_text(json.dumps(report))
    assert read() == {"passed": 3, "failed": 0, "verified_restores": 3, "changed_cases": []}
    path.write_text(json.dumps(dict(report, case_set_id=IDS[0])))
    with pytest.raises(ValueError, match="restore sequence"):
        read()
    path.write_text(json.dumps(report))
    (tmp_path / "restores.json").write_text(json.dumps(dict(result, verified_restores=2)))
    with pytest.raises(ValueError, match="restore sequence"):
        read()
    path.unlink()
    with pytest.raises(ValueError, match="Missing"):
        read()


def test_all_access_campaigns_have_an_independent_baseline():
    jobs, _ = batch.arguments(["--eos-access"])
    assert jobs == [batch.Job("eos", tuple(reuse.PLANS))]
    assert set(reuse.PLANS.values()) == compare.BASELINES.keys()
    with pytest.raises(SystemExit):
        batch.arguments(["--eos-access", "--eos", NAMES[0]])
    for key, relative in compare.BASELINES.items():
        previous = json.loads((compare.STANDALONE / relative).read_bytes())
        assert previous["case_set_id"] == key
        assert [r["id"] for r in previous["cases"]] == [r["id"] for r in run.get_case_set(key)[1]]
        assert compare.differences(previous) == []


def test_compare_ignores_retry_times_and_catches_changes_to_rejections():
    key = "eos-route-metric-v2"
    previous = json.loads((compare.STANDALONE / compare.BASELINES[key]).read_bytes())
    case = next(c for c in previous["cases"] if c["id"] == "metric-spaced")
    assert case["status"] == "cli_rejected"
    case["commands"][0]["attempts"] += 1
    assert not compare.differences(previous)
    case["failed_command"] = "different"
    assert compare.differences(previous) == [key + "/metric-spaced"]
    previous["cases"].append(case)
    with pytest.raises(ValueError, match="Duplicate"):
        compare.differences(previous)


def test_recorded_access_readbacks_match_each_individual_switch():
    import hashlib
    from collections import Counter

    history = json.loads(
        (batch.ROOT / "fixtures/captures/batch/access-readbacks.json").read_bytes()
    )
    assert set(history) == {"initial", "full", "quick"}
    for attempt, record in history.items():
        wave = record["run"]
        assert wave["simultaneously_running"] == ["eos", "sonic"]
        eos, sonic = (wave["results"][name] for name in ("eos", "sonic"))
        assert sonic["exit_code"] == sonic["failed"] == 0
        assert sonic["passed"] == len(batch.sonic_plan(sonic["inputs"])["source_fixture_ids"])
        observed = record["eos_comparison"]
        assert list(observed) == reuse.plan(eos["inputs"])
        totals = Counter()
        for key, result in observed.items():
            assert result["standalone"] == compare.BASELINES[key]
            original = json.loads((compare.STANDALONE / result["standalone"]).read_bytes())
            outcomes = compare.outcomes(original)
            serialized = json.dumps(outcomes, sort_keys=True).encode()
            assert result["outcomes_sha256"] == hashlib.sha256(serialized).hexdigest()
            assert result["counts"] == Counter(case["status"] for case in outcomes.values())
            totals.update(result["counts"])
        if attempt == "initial":
            assert eos["exit_code"] == 1 and "verified_restores" not in eos
            assert totals == {"passed": 12, "cli_rejected": 1}
        elif attempt == "full":
            assert eos["exit_code"] == 1 and eos["verified_restores"] == len(reuse.PLANS) == 13
            assert totals == {"passed": 67, "cli_rejected": 3, "readback_mismatch": 5}
            assert (eos["passed"], eos["failed"], sonic["passed"]) == (67, 8, 20)
        else:
            assert attempt == "quick"
            assert eos["exit_code"] == 0 and eos["verified_restores"] == 2
            assert eos["changed_cases"] == [] and totals == {"passed": 7}
            assert (eos["passed"], eos["failed"], sonic["passed"]) == (7, 0, 8)
