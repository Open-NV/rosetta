"""Check what survives translation, storage and static OSPF rendering independently."""

import json
import sys
from pathlib import Path

import pytest

from lab.sonic.ospf_templates import SPEC, compare_scope
from opennv_rosetta import ConfigError, check_device, merge, parse, translate
from opennv_rosetta.audit import audit
from opennv_rosetta.cli import main
from opennv_rosetta.sonic_frr import check_ospf_template

ROOT = Path(__file__).parents[2]
CASES = {
    r["id"]: r["native"] for r in json.loads((ROOT / "fixtures/research/sonic.json").read_text())
}
PLAN = json.loads((ROOT / "lab/sonic/campaign-ospf-scope-8.json").read_text())
CAPTURE = json.loads((ROOT / "fixtures/captures/sonic/templates/ospf-scope.json").read_text())


@pytest.mark.parametrize("kind", ["area", "cost", "vrf", "bfd"])
def test_one_independent_variable_per_pair(kind):
    keys = tuple(SPEC["scope_pairs"][kind])
    left, right = (json.loads(CASES[k]) for k in keys)
    a, b = (doc.pop("OSPFV2_INTERFACE") for doc in (left, right))
    assert left == right
    assert len(a) == len(b) == 1
    if kind == "vrf":
        assert list(a) == list(b) == ["Ethernet8|0.0.0.0"]
        assert [d["Ethernet8|0.0.0.0"].pop("vrf_name") for d in (a, b)] == ["default", "VrfBlue"]
        assert a == b
    else:
        assert list(a) == ["Ethernet8|192.0.2.1"]
        assert list(b) == ["Ethernet8|192.0.2.2"]
        assert list(a.values()) == list(b.values())


def test_replay_scope_pairs_and_reject_private_or_unavailable_output(tmp_path):
    assert CAPTURE["revision"] == SPEC["revision"] == PLAN["source_revision"]
    ids = [key for pair in SPEC["scope_pairs"].values() for key in pair]
    assert ids == PLAN["source_fixture_ids"]
    for pair in CAPTURE["pairs"].values():
        for key, row in pair["cases"].items():
            lines = [line for block in row["routers"] for line in block] + row["interface"]
            (tmp_path / (key + ".ospf")).write_text("\n".join(lines))
    assert compare_scope(tmp_path) == CAPTURE
    assert {k: p["status"] for k, p in CAPTURE["pairs"].items()} == {
        "cost": "distinct",
        "area": "distinct",
        "vrf": "indistinguishable",
        "bfd": "indistinguishable",
    }
    (tmp_path / "sonic-ospf-scope-cost-1.ospf").write_text("private-canary")
    (tmp_path / "sonic-ospf-scope-area-2.ospf").unlink()
    (tmp_path / "sonic-ospf-scope-bfd-2.error").touch()
    report = compare_scope(tmp_path)
    assert "private-canary" not in repr(report)
    assert all(report["pairs"][k]["status"] == "unverified" for k in ("cost", "area", "bfd"))


@pytest.mark.parametrize(
    "key",
    PLAN["source_fixture_ids"]
    + ["sonic-frr-passive-false", "sonic-frr-vrf-isolation", "sonic-frr-throttle"],
)
def test_storage_roundtrip_does_not_override_template_issues(key):
    text = CASES[key]
    assert json.loads(translate("sonic", parse("sonic", text))) == json.loads(text)
    issue = {
        "sonic-frr-passive-false": "false-passive-rendered-enabled",
        "sonic-frr-vrf-isolation": "child-repeated-across-vrfs",
        "sonic-frr-throttle": "spf-argument-order-needs-review",
    }.get(key)
    if "scope-bfd-" in key:
        issue = "interface-bfd-address-not-in-template"
    if "scope-vrf-" in key:
        issue = "interface-vrf-not-in-template"
    result = audit("sonic", text)
    check = check_device("sonic", text, readback=text)
    assert check.comparison == "identical"
    assert not check.passed_offline_checks
    assert "sonic-unverified-path" in check.candidate.issues
    assert result.input_round_tripped
    assert not check_ospf_template(text)["effective_behavior_verified"]
    if issue:
        assert issue in check.candidate.issues and issue in check.readback.issues
        assert result.issues == (issue,)
        assert not result.accepted and result.input_status == "review-required"
    else:
        assert result.accepted and not result.issues


def test_two_individually_clean_inputs_are_rechecked_together_on_merge():
    combined = json.loads(CASES["sonic-frr-vrf-isolation"])

    def scoped(vrf):
        rows = {
            table: {k: v for k, v in data.items() if k.split("|")[0] == vrf}
            for table, data in combined.items()
        }
        text = json.dumps(rows)
        assert check_ospf_template(text)["passed_known_checks"]
        return parse("sonic", text)

    red, blue = scoped("VrfRed"), scoped("VrfBlue")
    for before, after in [(red, blue), (blue, red)]:
        with pytest.raises(ConfigError, match="OSPF template"):
            merge(after, before)
        assert merge(before, before) == before


def test_implicit_default_interface_requires_matching_ospf_router():
    doc = json.loads(CASES["sonic-ospf-scope-area-1"])
    doc["OSPFV2_ROUTER"]["VrfGreen"] = doc["OSPFV2_ROUTER"].pop("default")
    assert audit("sonic", json.dumps(doc)).issues == ("unresolved-interface-router",)


def test_audit_cli_is_redacted_and_requires_review_on_observed_hazard(
    tmp_path, capsys, monkeypatch
):
    path = tmp_path / "private.json"
    path.write_text(CASES["sonic-ospf-scope-vrf-2"])
    monkeypatch.setattr(sys, "argv", ["rosetta", "audit", "sonic", str(path)])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 1
    out = capsys.readouterr()
    assert not out.err and all(
        k not in out.out for k in ("Ethernet8", "192.0.2.", "VrfBlue", "private")
    )
    assert json.loads(out.out)["issues"] == ["interface-vrf-not-in-template"]
