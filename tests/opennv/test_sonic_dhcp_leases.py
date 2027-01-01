"""Offline verification of SONiC input, Kea relay exchanges and review findings."""

import json
import tarfile
from copy import deepcopy
from pathlib import Path

import pytest

from lab.sonic import dhcp_schema, feature_schema
from lab.sonic.export_campaign import canonical_input
from lab.sonic.leases import expectations, run
from opennv_rosetta import check_device

BASE = Path(__file__).parents[2] / "fixtures/captures/sonic"
LEASES = json.loads((BASE / "dhcp/leases.json").read_bytes())
SCHEMA = json.loads((BASE / "dhcp/lease-schema.json").read_bytes())
CONFIGS = run.candidates()
INPUTS = {
    row["id"]: json.loads(row["native"])
    for row in json.loads((BASE.parents[1] / "research/sonic.json").read_bytes())
    if row["id"].startswith(("sonic-dhcp4-yang-", "sonic-dhcp4-lease-"))
}
CAMPAIGNS = {}
for campaign in ("sonic-dhcp-yang-20", "sonic-dhcp-lease-16"):
    plan_file = dhcp_schema.PLAN.with_name(campaign.replace("sonic-", "campaign-") + ".json")
    plan = json.loads(plan_file.read_bytes())
    saved = json.loads((BASE / "campaigns" / campaign / "manifest.json").read_bytes())
    assert [r["case_id"] for r in saved["cases"]] == plan["source_fixture_ids"]
    for key in plan["source_fixture_ids"]:
        CAMPAIGNS[key.split("-", 3)[-1]] = (campaign, key)
WARNINGS = {
    "custom-port": {"option-unsupported"},
    "mask-conflict": {"interface-netmask-mismatch"},
    "dns-override": {"option-type-mismatch"},
    "dns-invalid": {"option-type-mismatch", "option-value-invalid"},
    "unsupported-domain": {"option-unsupported"},
    "default-router-option": {"option-unsupported"},
}


def test_all_sources_bound_to_rendered_inputs_and_package_hashes():
    data = run.payload()
    assert len(CONFIGS) == 36 and set(CONFIGS) == set(expectations.HOSTS)
    assert {
        k: v for k, v in LEASES.items() if k not in ("results", "version", "captured_utc")
    } == run.identity(data)
    assert LEASES["image_config_id"] == SCHEMA["image_config_id"] == feature_schema.IMAGE_PIN
    assert SCHEMA["cases_sha256"] == run.digest(data)
    assert SCHEMA["models_sha256"] == dhcp_schema.MODELS
    assert SCHEMA["worker_sha256"] == run.digest(feature_schema.WORKER.read_bytes())
    assert SCHEMA["guest_sha256"] == dhcp_schema.digest(dhcp_schema.GUEST)
    assert SCHEMA["results"] == dict.fromkeys(CONFIGS, "accepted")
    assert not expectations.mismatches(LEASES)
    assert sum(r["counts"]["offer-sent"] for r in LEASES["results"].values()) == 45
    assert sum(r["counts"]["ack-sent"] for r in LEASES["results"].values()) == 90


@pytest.mark.parametrize("name", expectations.HOSTS)
def test_review_even_when_storage_and_kea_both_succeed(name):
    cfg = CONFIGS[name]
    plan, case_id = CAMPAIGNS[name]
    directory = BASE / "campaigns" / plan
    record = json.loads((directory / (case_id + ".json")).read_bytes())
    assert record["status"] == "passed" and not record["issues"]
    assert record["expected_config"] == record["sanitized_readback_config"] == cfg
    # The database runner hashed the original key order. The lease runner
    # separately hashes Rosetta's rendered output and verifies equal values.
    assert INPUTS[case_id] == cfg
    assert record["input_sha256"] == run.digest(canonical_input(INPUTS[case_id]))
    raw = json.dumps(cfg)
    report = check_device("sonic", raw, readback=raw)
    assert not report.passed_offline_checks
    assert {
        code.removeprefix("sonic-dhcp-")
        for code in report.candidate.issues
        if code.startswith("sonic-dhcp-")
    } == WARNINGS.get(name, set())


@pytest.mark.parametrize(
    "name,field",
    [
        ("dns", "6"),
        ("time-server", "42"),
        ("mask-conflict", "mask"),
        ("other-router", "3"),
        ("short-lease", "lifetime"),
        ("custom-requested", "147"),
        ("two-vlans", "relay"),
        ("fallback", "address"),
    ],
)
def test_missing_rebind_option_disagrees_even_if_the_initial_offer_matched(name, field):
    changed = deepcopy(LEASES)
    del changed["results"][name]["clients"][0]["rebind"][field]
    assert expectations.mismatches(changed) == [name]


def test_reject_lost_probes_stale_leases_and_missing_release():
    changed = deepcopy(LEASES)
    rows = changed["results"]
    rows["port-disabled"]["counts"]["discover-received"] = 0
    rows["custom-port"]["changed_client"] = False
    rows["two-access-ports"]["last_lifetimes"].pop()
    assert set(expectations.mismatches(changed)) == {
        "port-disabled",
        "custom-port",
        "two-access-ports",
    }
    del rows["port-disabled"]
    with pytest.raises(ValueError):
        expectations.mismatches(changed)


def test_reject_unverified_package_before_starting_a_guest(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "SOURCE", {})
    with tarfile.open(tmp_path / "pkgs.tar", "w") as package:
        package.addfile(tarfile.TarInfo(next(iter(run.PACKAGES))))
    with pytest.raises(ValueError):
        run.archive(tmp_path, b"{}")
