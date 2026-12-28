"""Replay only allowlisted local policy captures without guest images."""

import json
from pathlib import Path

import pytest

from lab.eos.campaign.validate_report import InvalidReport, validate_report
from opennv_rosetta import parse, translate
from opennv_rosetta.render import normalized
from opennv_rosetta.vyos_paths import require_valid

REPO = Path(__file__).parents[2]
CAPTURES = REPO / "fixtures/captures"


def test_vyos_pbr_commit_and_readback_preserve_both_families():
    folder = CAPTURES / "vyos/pbr"
    source = (folder / "candidate.set").read_text()
    assert source == (REPO / "lab/vyos/pbr/candidate.set").read_text()
    readback = (folder / "running-readback.set").read_text()
    assert len(readback.splitlines()) == len(source.splitlines()) == 12
    assert "hw-id" not in readback
    require_valid(readback)
    actual = parse("vyos", readback)
    assert (
        normalized(actual)
        == normalized(parse("vyos", source))
        == normalized(parse("vyos", translate("vyos", actual)))
    )
    record = json.loads((folder / "provenance.json").read_text())
    assert record["phase"] == "pbr" and record["prerequisites"] == ["eth0"]
    assert record["minisign_verified"] and record["commit_readback_confirmed"]
    assert record["bare_ethernet_parent_replaced_by_addresses"]
    assert record["readback_statement_count"] == 12
    assert record["iso_sha256"] == (folder / "vyos-iso.sha256").read_text().split()[0]
    assert record["iso_sha256"] == (folder.parent / "access/vyos-iso.sha256").read_text().split()[0]
    assert not any(
        record[key]
        for key in (
            "pbr_forwarding_asserted",
            "next_hop_reachability_asserted",
            "traffic_generated",
            "routing_tables_created",
        )
    )


@pytest.mark.parametrize(
    "trial,expected_status",
    [
        (
            1,
            [
                ("icmp-redirect-disable", "passed"),
                ("ipv4-pbr-routed", "prompt_mismatch"),
                ("ipv6-pbr-routed", "prompt_mismatch"),
            ],
        ),
        (
            2,
            [
                ("icmp-redirect-disable", "passed"),
                ("ipv4-pbr-routed", "readback_mismatch"),
                ("ipv6-pbr-routed", "readback_mismatch"),
            ],
        ),
        (
            3,
            [
                ("icmp-redirect-disable", "passed"),
                ("ipv4-pbr-routed", "readback_mismatch"),
                ("ipv6-pbr-routed", "readback_mismatch"),
            ],
        ),
        (
            4,
            [
                ("icmp-redirect-disable", "passed"),
                ("ipv4-pbr-routed", "passed"),
                ("ipv6-pbr-routed", "passed"),
            ],
        ),
        (
            5,
            [
                ("icmp-redirect-disable", "passed"),
                ("ipv4-pbr-routed", "passed"),
                ("ipv6-pbr-routed", "passed"),
            ],
        ),
    ],
)
def test_eos_report_preserves_scope_and_rejects_altered_inputs(tmp_path, trial, expected_status):
    source = CAPTURES / f"eos/pbr/trial-{trial}.json"
    summary = validate_report(source)
    assert [(case, outcome) for case, outcome, *_ in summary] == expected_status
    report = json.loads(source.read_text())
    assert report["network_mode"] == "none" and not report["raw_cli_output_retained"]
    for case in report["cases"]:
        if case["status"] == "passed":
            expected = parse("eos", "\n".join(case["expected_readback"]))
            observed = parse("eos", "\n".join(case["readback"]))
            assert normalized(expected) == normalized(observed)
    report["cases"][0]["commands"][1]["command"] = "no ip routing"
    altered = tmp_path / "altered.json"
    altered.write_text(json.dumps(report))
    with pytest.raises(InvalidReport):
        validate_report(altered)


@pytest.mark.parametrize("trial,kind", [(4, "auto"), (5, "explicit")])
@pytest.mark.parametrize("family", ["ipv4", "ipv6"])
def test_eos_numbered_actions_match_independent_expected_vectors(trial, kind, family):
    report = json.loads((CAPTURES / f"eos/pbr/trial-{trial}.json").read_text())
    case = next(r for r in report["cases"] if r["id"] == f"{family}-pbr-routed")
    assert all(step["status"] == "accepted" for step in case["commands"])
    assert len(case["readback"]) == 12 and not case["missing"]
    oracle = {
        v["id"]: v["expected"] for v in json.loads((REPO / "fixtures/typed/eos.json").read_text())
    }
    observed = parse("eos", "\n".join(case["readback"]))
    assert observed == oracle[f"pbr-{family}-{kind}"]
    assert parse("eos", translate("eos", observed)) == observed
    initial = oracle[f"pbr-{family}-input"]
    assert observed != initial
    assert "sequence" not in initial["opennv-rosetta:device"]["pbr-policy"]["class-map"][0]


@pytest.mark.parametrize("trial", [2, 3])
def test_earlier_readback_mismatch_keeps_incomplete_policy(trial):
    report = json.loads((CAPTURES / f"eos/pbr/trial-{trial}.json").read_text())
    for case in report["cases"][1:]:
        assert case["cli_status"] == "accepted"
        assert case["missing"] == [case["expected_readback"][i] for i in (4, 6, 7)]
        assert len(case["readback"]) == 9
