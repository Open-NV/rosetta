"""Preserve SONiC FEATURE representation and keep lifecycle changes reviewable."""

import json
from copy import deepcopy

import pytest

from lab.sonic import feature_schema
from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate


def native(fields, name="labext"):
    return json.dumps({"FEATURE": {name: fields}})


@pytest.mark.parametrize("name,data", list(feature_schema.cases().items()))
def test_feature_examples_and_independent_controls(name, data):
    raw = json.dumps(data)
    if name.startswith("control-") and not name.startswith("control-string-"):
        with pytest.raises(ConfigError):
            parse("sonic", raw)
        return
    expected = [
        {"name": service, **{k.replace("_", "-"): v for k, v in values.items()}}
        for service, values in data["FEATURE"].items()
    ]
    model = parse("sonic", raw)
    assert model == {ROOT: {"sonic-feature": expected}}
    assert json.dumps(json.loads(translate("sonic", model)), sort_keys=True) == json.dumps(
        data, sort_keys=True
    )
    checked = check_device("sonic", raw, readback=raw)
    assert checked.candidate.round_trip and not checked.passed_offline_checks
    assert "sonic-feature-package-and-runtime-review-required" in checked.candidate.issues
    for field, reason in [
        ("set-owner", "orchestrator-ownership"),
        ("has-global-scope", "instance-scope"),
        ("state", "startup-and-dependency"),
    ]:
        if any(field in item for item in expected):
            assert "sonic-feature-" + reason + "-review-required" in checked.candidate.issues


@pytest.mark.parametrize("name", ["", "-x", "../x", "a|b", "a b", "lab@", "b\n", "x" * 33])
def test_invalid_identifiers(name):
    with pytest.raises(ConfigError):
        parse("sonic", native({"state": "enabled"}, name))


@pytest.mark.parametrize(
    "bad",
    [
        {},
        {"state": []},
        {"set_owner": "remote"},
        {"set_owner": None},
        {"state": "enable"},
        {"state": True},
        {"has_global_scope": 1},
        {"has_per_dpu_scope": True},
        {"has_per_asic_scope": "yes"},
        {"delayed": "FALSE"},
        {"check_up_status": "enabled"},
        {"auto_restart": "always_disabled"},
        {"high_mem_alert": "always_enabled"},
        {"support_syslog_rate_limit": 0},
        {"state": "enabled", "image": "example.invalid"},
        {"state": "disabled", "command": "start"},
        {"service": "bgp"},
    ],
)
def test_invalid_native_and_model(bad):
    with pytest.raises(ConfigError):
        parse("sonic", native(bad))
    row = {"name": "labext", **{k.replace("_", "-"): v for k, v in bad.items()}}
    with pytest.raises(ConfigError):
        translate("sonic", {ROOT: {"sonic-feature": [row]}})


def test_repeated_service_and_duplicate_native_fields_are_rejected():
    with pytest.raises(ConfigError):
        parse("sonic", '{"FEATURE":{"labext":{"state":"enabled","state":"disabled"}}}')
    with pytest.raises(ConfigError):
        parse("sonic", '{"FEATURE":{"labext":{"state":"enabled"},"labext":{"delayed":"true"}}}')
    candidate = parse("sonic", native({"state": "enabled"}))
    rows = candidate[ROOT]["sonic-feature"]
    rows.append(deepcopy(rows[0]))
    with pytest.raises(ConfigError):
        validate(candidate)


def test_type_changes_are_not_equivalent():
    original = native({"has_global_scope": True})
    for value in ("true", "True", False):
        changed = native({"has_global_scope": value})
        result = check_device("sonic", original, readback=changed)
        assert result.candidate.round_trip
        assert "sonic-feature-global-scope-readback-type-review-required" in result.candidate.issues
        assert result.comparison not in {"identical", "equivalent-model"}


def test_feature_changes_need_review_and_cannot_leak_across_platforms():
    before = parse("sonic", native({"state": "disabled"}))
    after = parse("sonic", native({"state": "enabled"}))
    assert merge(before, before) == before
    with pytest.raises(ConfigError):
        merge(after, before)
    with pytest.raises(ConfigError):
        translate("eos", after)
    mixed = {
        "FEATURE": {"labext": {"set_owner": "local"}},
        "AUTO_TECHSUPPORT_FEATURE": {"bgp": {"state": "enabled"}},
    }
    assert json.loads(translate("sonic", parse("sonic", json.dumps(mixed)))) == mixed
