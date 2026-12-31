"""Compare the saved CONFIG_DB values and two isolated SonicYang checks."""

import json
from hashlib import sha256
from pathlib import Path

import pytest

from lab.sonic import copp_schema as runner
from lab.sonic.recorded_runner import runner_path
from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.sonic_paths import validate as paths

ROOT = Path(__file__).resolve().parents[2]
CAPTURES = ROOT / "fixtures/captures/sonic"
PLAN = json.loads(runner.PLAN.read_bytes())
CONFIGS = runner.cases()


def observed(trial):
    return json.loads((CAPTURES / f"copp-schema/trial-{trial}/observations.json").read_bytes())


def test_copp_probe_provenance_and_repeatability():
    initial = observed(1)
    expanded = runner.check(observed(2))
    assert (
        initial["model_sha256"]
        == expanded["model_sha256"]
        == ("f25eee5f88bf18068309cffcf74597dba21d72d626527b7d254813f4c77a9781")
    )
    assert len(initial["results"]) == 23 and len(expanded["results"]) == 32
    assert initial["results"].items() <= expanded["results"].items()
    for trial in (1, 2):
        directory = CAPTURES / f"copp-schema/trial-{trial}"
        provenance = json.loads((directory / "provenance.json").read_bytes())
        for key in ("image_config_id", "artifact_sha256", "source_revision", "build_label"):
            assert provenance[key] == PLAN[key]
        assert provenance["exit_code"] == 0 and provenance["removed"] is True
        assert (
            sha256((directory / "observations.json").read_bytes()).hexdigest()
            == provenance["observations_sha256"]
        )
        payload = {k: CONFIGS[k] for k in observed(trial)["results"]}
        assert (
            sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            == provenance["input_sha256"]
        )
        if trial == 2:
            for path, digest in provenance["runner_sha256"].items():
                assert sha256(runner_path(path, digest).read_bytes()).hexdigest() == digest


@pytest.mark.parametrize("name", PLAN["source_fixture_ids"])
def test_trap_binding_in_config_db_and_installed_validator(name):
    native = json.dumps(CONFIGS[name])
    checked = paths(native)
    assert checked.unverified_tables == checked.unverified_fields == checked.invalid_fields == 0
    folder = CAPTURES / "campaigns" / PLAN["campaign_id"]
    recorded = json.loads((folder / (name + ".json")).read_bytes())["sanitized_readback_config"]
    assert recorded == CONFIGS[name] == json.loads(translate("sonic", parse("sonic", native)))
    report = check_device("sonic", native, readback=json.dumps(recorded))
    assert not report.candidate.unresolved
    assert not report.passed_offline_checks
    missing = name == "sonic-copp-trap-host"
    assert (
        "sonic-copp-incomplete-rate-and-burst-vs-schema-review-required" in report.candidate.issues
    ) is missing
    assert observed(2)["results"][name] == ("rejected-during-load" if missing else "accepted")


@pytest.mark.parametrize("name", [k for k in CONFIGS if k.startswith(("control-", "rates-"))])
def test_extra_schema_cases_are_distinct_from_database_readbacks(name):
    assert name not in PLAN["source_fixture_ids"]
    result = observed(2)["results"][name]
    accepted = name in {"control-unknown-id", "rates-both", "rates-with-queue"}
    assert result == ("accepted" if accepted else "rejected-during-load")
    text = json.dumps(CONFIGS[name])
    if name == "control-orphan":
        issues = check_device("sonic", text).candidate.unresolved
        assert [i.code for i in issues] == ["sonic-copp-trap-group"]
    elif name.startswith("control-") or name in {"rates-single-zero", "rates-burst"}:
        with pytest.raises(ConfigError):
            parse("sonic", text)
    else:
        report = check_device("sonic", text)
        warning = "sonic-copp-incomplete-rate-and-burst-vs-schema-review-required"
        assert (warning in report.candidate.issues) is not accepted
