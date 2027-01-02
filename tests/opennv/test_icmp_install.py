"""Compare exact ICMPv6 matches against isolated lab snapshots."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.sonic.acl_portable import icmp, icmp_guest
from lab.vyos.icmp_review import preflight
from opennv_rosetta import ConfigError
from opennv_rosetta.acl_flow_check import check_acl_flows
from opennv_rosetta.sonic_acl_check import check_sonic_acl

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT / "fixtures/captures/sonic/acl-icmp/trial.json"
CONFIG = icmp.PLAN.read_text()


def test_numeric_vyos_candidate_predicts_code_zero_and_unreachable():
    preflight.verify()
    raw = (ROOT / "lab/vyos/icmp_review/candidate.set").read_text()
    report = check_acl_flows("vyos", raw, icmp.PLAN.with_name("flows.json").read_text())
    assert report["passed_known_checks"] and not report["binding_checked"]
    assert [r["sequence"] for r in report["results"]] == [70, 90, 30, 60, 90, 40, 50, 90, 90]


def test_exact_sonic_icmp_bytes_and_masks_survive_reinstallation():
    record = json.loads(SNAPSHOT.read_text())
    assert record["network"] == "none" and record["tap"] and record["removed"]
    assert record["image_config_id"] == icmp.IMAGE
    assert not record["forwarding_tested"]
    assert record["inputs_sha256"] == {str(p.relative_to(ROOT)): icmp.digest(p) for p in icmp.PATHS}
    native = icmp.inputs()
    raw = json.dumps(native, sort_keys=True, separators=(",", ":")).encode()
    assert hashlib.sha256(raw).hexdigest() == icmp_guest.EXPECTED
    sample = record["observation"]
    assert sample["repeat_matched"] and sample["port_description_matched"]
    assert sample["asic_counts"]["ACL_ENTRY"] == sample["asic_counts"]["ACL_COUNTER"] == 7
    assert sample["header_matches"]["6"]["ICMPV6_CODE"] == "0&mask:0xff"
    assert sample["header_matches"]["3"]["ICMPV6_CODE"] == "4&mask:0xff"
    assert "ICMPV6_CODE" not in sample["header_matches"]["5"]
    report = check_sonic_acl(CONFIG, SNAPSHOT.read_text())
    assert report["passed_known_checks"] and not report["forwarding_verified"]
    assert report["ipv6_headers"] == {"expected": 7, "changed": 0, "missing": 0, "unexpected": 0}


@pytest.mark.parametrize(
    "mutation,category",
    [
        (lambda h: h.pop("6"), "missing"),
        (lambda h: h.update({"9": {}}), "unexpected"),
        (lambda h: h["6"].pop("ICMPV6_CODE"), "changed"),
        (lambda h: h["3"].update({"ICMPV6_CODE": "4&mask:0xf0"}), "changed"),
        (lambda h: h["3"].update({"ICMPV6_TYPE": "2&mask:0xff"}), "changed"),
        (lambda h: h["4"].update({"ICMPV6_CODE": "0&mask:0xff"}), "changed"),
        (lambda h: h["5"].update({"IPV6_NEXT_HEADER": "17&mask:0xff"}), "changed"),
    ],
)
def test_active_rules_cannot_conceal_different_programmed_headers(mutation, category):
    sample = json.loads(SNAPSHOT.read_text())["observation"]
    mutation(sample["header_matches"])
    result = check_sonic_acl(CONFIG, json.dumps(sample))
    assert result["rules"]["not_active"] == 0
    assert result["ipv6_headers"][category] == 1
    assert not result["passed_known_checks"] and not result["forwarding_verified"]


def test_reject_ambiguous_or_malformed_header_snapshot():
    record = json.loads(SNAPSHOT.read_text())
    record["header_matches"] = {}
    with pytest.raises(ConfigError):
        check_sonic_acl(CONFIG, json.dumps(record))
    sample = record["observation"]
    sample["header_matches"]["3"]["private"] = "private"
    with pytest.raises(ConfigError) as err:
        check_sonic_acl(CONFIG, json.dumps(sample))
    assert "private" not in str(err.value)


def test_vyos_committed_rule_fields_preserved_on_both_reads():
    from lab.vyos.commit_review.sanitize import INPUTS
    from opennv_rosetta import parse
    from opennv_rosetta.openconfig import to_openconfig

    path = ROOT / "fixtures/captures/vyos/icmp-review/observations.json"
    record = json.loads(path.read_text())
    assert record["candidate_sha256"] == INPUTS["icmp_review"]
    assert record["baseline"] == {"selected": [], "unknown": 0}
    phase = record["phases"]["ipv6"]
    assert phase["set"] == ["prompt"] * 23 and phase["commit"] == "prompt"
    assert phase["immediate"] == phase["repeat"]
    expected = preflight.definition()
    for reading in ("immediate", "repeat"):
        sample = phase[reading]
        assert sample["unknown"] == 0 and len(sample["selected"]) == 23
        raw = "\n".join(sample["selected"]) + "\n"
        assert to_openconfig(parse("vyos", raw), platform="vyos") == expected
