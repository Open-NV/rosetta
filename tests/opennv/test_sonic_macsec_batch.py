import json

import pytest

from lab.batch import Job, arguments, case_counts, prepare, ready_jobs, waves
from lab.sonic.macsec import report


def test_macsec_option_selects_fixed_sonic_job():
    jobs, _ = arguments(["--sonic-macsec", "--plan"])
    assert jobs == [Job("sonic-macsec", ("macsec-metadata",))]


def test_macsec_can_share_wave_with_other_platform_but_not_sonic():
    macsec = Job("sonic-macsec", ("macsec-metadata",))
    vyos = Job("vyos", ("basic",))
    sonic = Job("sonic", ("campaign-example.json",))
    assert macsec.name == sonic.name == "opennv-rosetta-lab-sonic"
    assert [set(group) for group in waves([macsec, vyos], 6, 2)] == [{macsec, vyos}]
    assert all(len(group) == 1 for group in waves([macsec, sonic], 6, 2))


def test_follow_on_scheduler_does_not_overlap_sonic_profiles(monkeypatch):
    macsec = Job("sonic-macsec", ("macsec-metadata",))
    sonic = Job("sonic", ("campaign-example.json",))
    monkeypatch.setattr("lab.batch.capacity", lambda pending: (6, 2))
    assert ready_jobs({macsec: object()}, [sonic]) == []


def test_prepare_uses_fixed_runner_and_private_cached_artifacts(tmp_path):
    cache = tmp_path / "cache"
    cache.mkdir()
    for name in ("docker-sonic-vs.gz", "docker-sonic-vs.gz.sha256", "sonic-image.ref"):
        (cache / name).write_text("fixture")
    folder = tmp_path / "job"
    command, env = prepare(Job("sonic-macsec", ("macsec-metadata",)), folder, cache)
    assert command[-1] == "macsec-metadata"
    assert command[-2].endswith("lab/sonic/run.sh")
    assert env["ROSETTA_BATCH_PROFILE"] == "sonic"
    assert all(
        (folder / name).is_symlink()
        for name in ("docker-sonic-vs.gz", "docker-sonic-vs.gz.sha256", "sonic-image.ref")
    )


def metadata():
    plan = json.loads(report.PLAN.read_text())
    doc = report.report("1101", plan["artifact_sha256"], plan["image_config_id"], batch=True)
    return {**doc, "observed_utc": "2027-01-01T00:00:00+00:00"}


def test_case_counts_reads_only_four_fixed_boolean_outcomes(tmp_path):
    result = metadata()
    job = Job("sonic-macsec", ("macsec-metadata",))
    assert result["limits"]["container_name"] == job.name
    (tmp_path / "macsec-metadata-result.json").write_text(json.dumps(result))
    assert case_counts(job, tmp_path) == {"passed": 3, "failed": 1}


@pytest.mark.parametrize("alter", ["case", "input", "type", "owner", "forwarding"])
def test_case_counts_rejects_unexpected_report(tmp_path, alter):
    result = metadata()
    first = result["checks"][0]
    if alter == "case":
        first["name"] = "unrecognized"
    elif alter == "input":
        first["public_input"] = {}
    elif alter == "type":
        first["exact_match_in_guest"] = 1
    elif alter == "owner":
        result["limits"]["container_name"] = "opennv-rosetta-lab"
    else:
        result["forwarding_verified"] = True
    (tmp_path / "macsec-metadata-result.json").write_text(json.dumps(result))
    with pytest.raises(ValueError, match="Unexpected SONiC MACsec"):
        case_counts(Job("sonic-macsec", ("macsec-metadata",)), tmp_path)
