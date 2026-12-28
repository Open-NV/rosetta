"""Real, sanitized cEOS and VyOS observations are separate from reference examples."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.eos.campaign.run import filter_readback, get_case_set
from lab.eos.campaign.validate_report import validate_report
from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate
from opennv_rosetta.vyos_paths import require_valid

ROOT_DIR = Path(__file__).parents[2]
CAPTURES = ROOT_DIR / "fixtures/captures"
EOS = CAPTURES / "eos/ospfv3"
VYOS = CAPTURES / "vyos/v3links"


@pytest.mark.parametrize("number", [1, 2, 3, 4])
def test_eos_scoped_capture_and_historical_mismatches(number):
    path = EOS / f"trial-{number}.json"
    rows = validate_report(path)
    assert len(rows) == 8
    record = json.loads(path.read_text())
    assert record["network_mode"] == "none" and not record["raw_cli_output_retained"]
    version = 2 if number == 4 else 1
    assert record["case_set_id"] == f"eos-ospfv3-v{version}"
    _, cases, _ = get_case_set(record["case_set_id"])
    for result, plan in zip(record["cases"], cases, strict=True):
        assert result["id"] == plan["id"]
        expected = "passed"
        if number <= 2 and plan["id"] == "process":
            expected = "prompt_mismatch"
            assert result["failed_command"] == "ipv6 router ospf 71"
        if number <= 3 and plan["id"] in {
            "broadcast-priority",
            "hello-dead",
            "transmit-delay",
            "point-to-point",
        }:
            expected = "readback_mismatch"
            assert result["cli_status"] == "accepted"
            assert result["readback"] == ["interface Ethernet1"]
        assert result["status"] == expected
        if expected == "passed":
            assert result["readback"] == plan["expected"]
    assert (record["overall_status"] == "passed") == (number == 4)


def test_eos_independent_snapshots_do_not_imply_a_single_final_state():
    report = json.loads((EOS / "trial-4.json").read_text())
    # Verify the ability to combine the individual snapshots offline.
    assembled = None
    for result in report["cases"]:
        snippet = "\n".join(result["readback"]) + "\n"
        doc = parse("eos", snippet)
        assert parse("eos", translate("eos", doc)) == doc
        assembled = doc if assembled is None else merge(doc, assembled)
        if "interface Ethernet1" in snippet:
            assert (
                filter_readback(snippet.replace("Ethernet1", "Ethernet2"), result["readback"])[0]
                == []
            )
    cfg = assembled[ROOT]["interfaces"]["interface"][0]["config"]["ospfv3"]
    assert cfg == {
        "profile": "eos",
        "process": "71",
        "area": 0,
        "retransmit-interval": 7,
        "eos-ipv6-ospf": {
            "priority": 0,
            "cost": 71,
            "network-type": "point-to-point",
            "hello-interval": 3,
            "dead-interval": 19,
            "transmit-delay": 2,
        },
    }
    text = translate("eos", assembled)
    assert "ipv6 ospf priority 0" in text and "ospfv3 ipv6 retransmit-interval 7" in text
    assert parse("eos", text) == assembled


@pytest.mark.parametrize(
    "bad",
    [
        "ipv6 ospf cost 71\n ospfv3 cost 71",
        "ospfv3 priority 0\n ipv6 ospf priority 255",
        "ipv6 ospf retransmit-interval 6",
        "ipv6 ospf network broadcast",
    ],
)
def test_eos_alias_cannot_hide_duplicate_or_unsupported_form(bad):
    with pytest.raises(ConfigError):
        parse("eos", "interface Ethernet1\n " + bad + "\n")


def test_vyos_publication_matches_commit_and_bounded_frr_probe():
    src = (VYOS / "candidate.set").read_text()
    actual = (VYOS / "running-readback.set").read_text()
    assert src == (ROOT_DIR / "lab/vyos/v3links/candidate.set").read_text()
    report = json.loads((VYOS / "provenance.json").read_text())
    assert hashlib.sha256(src.encode()).hexdigest() == report["candidate_sha256"]
    assert report["prerequisites"] == ["eth0", "lo"]
    assert report["guest_version"] == "VyOS 2026.12.24-0014-rolling"
    assert report["minisign_verified"] and report["commit_readback_confirmed"]
    assert report["iso_sha256"] == (VYOS / "vyos-iso.sha256").read_text().split()[0]
    assert "verification succeeded" in (VYOS / "vyos-iso-verification.txt").read_text()
    assert report["container_limits"] == {"cpus": 1, "network": "none", "memory_gib": 3}
    assert not report["neighbor_adjacency_asserted"] and not report["ipv6_forwarding_asserted"]
    assert (
        report["readback_statement_count"]
        == len(require_valid(actual).commands)
        == len(require_valid(src).commands)
        == 16
    )
    data = parse("vyos", src)
    assert parse("vyos", actual) == parse("vyos", translate("vyos", data)) == data
    assert check_device("vyos", src, readback=actual).passed_offline_checks
    proc = data[ROOT]["routing"]["ospfv3-process"][0]
    eth, lo = proc["ospfv3-link"]
    assert eth["name"] == "eth0" and eth["area"] == 0 and eth["priority"] == 0
    assert lo == {"name": "lo", "area": 0, "passive": True}
    probe = report["frr_matched_statements"]
    assert probe["interface lo"] == ["ipv6 ospf6 passive"]
    assert probe["router ospf6"] == ["ospf6 router-id " + proc["router-id"]]
    assert set(probe["interface eth0"]) == {
        f"ipv6 ospf6 {key.removesuffix('-type')} {value}"
        for key, value in eth.items()
        if key not in {"name", "area"}
    }
    assert len(probe["interface eth0"]) == 9
