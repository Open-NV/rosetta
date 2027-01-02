"""Keep a successful profile readback distinct from the two failed isolation checks."""

import hashlib
import json
from pathlib import Path

import pytest

from lab import batch
from lab.eos.macsec import attachment as lab
from opennv_rosetta import parse

BASE = Path(__file__).resolve().parents[2]
CAPTURE = BASE / "fixtures/captures/eos/macsec-attachment"
PIN = "2faab12b4db23720d77569d3874b8540f4b540fe24eda255c8851667d8d8cc00"


def observations():
    return json.loads((CAPTURE / "observations.json").read_bytes())


def test_unchanged_frames_are_recorded_as_two_failures(tmp_path):
    metadata = (CAPTURE / "provenance.json").read_bytes()
    assert hashlib.sha256(metadata).hexdigest() == PIN
    provenance = json.loads(metadata)
    assert provenance["removed"] and provenance["network"] == "none"
    assert provenance["archive_sha512"] in (BASE / "lab/eos/run.sh").read_text()
    data = (CAPTURE / "observations.json").read_bytes()
    assert hashlib.sha256(data).hexdigest() == provenance["capture_sha256"]
    folder = tmp_path / "captures/macsec-attachment"
    folder.mkdir(parents=True)
    (folder / "observations.json").write_bytes(data)
    jobs, _ = batch.arguments(["--eos", "macsec-attachment", "--plan"])
    counts = batch.case_counts(jobs[0], tmp_path)
    assert counts == {"passed": 16, "failed": 2}
    assert counts.items() <= provenance["trial"].items()
    for name, row in observations()["observations"].items():
        before, after = row["reads"]
        assert before == after
        assert before["status"]["Active Profiles"] == before["status"]["Secured Interfaces"] == "0"
        assert (lab.BIND in before["configuration"]) == (name in lab.ATTACHED)
        assert row["received"] == [4, 4, 0]


def test_both_cisco_examples_match_the_exact_commands_and_openconfig():
    examples = BASE / "examples"
    expected = json.loads((examples / "openconfig-macsec-port.json").read_bytes())
    metadata = json.loads((CAPTURE / "provenance.json").read_bytes())
    for key in metadata["source_fixture_ids"]:
        profile = "iosxe_sdwan" if key.startswith("iosxe-sdwan-") else "iosxe"
        cases = json.loads((BASE / f"fixtures/research/{profile}.json").read_bytes())
        native = next(case["native"] for case in cases if case["id"] == key)
        test = observations()["candidates"][profile]
        assert parse(profile, native) == parse(profile, test["source"])
        assert test["source"] == (examples / "iosxe-macsec-port.cfg").read_text()
        assert test["target"] == (examples / "eos-macsec-port.cfg").read_text()
        assert test["openconfig"] == expected


def test_each_of_the_three_comparisons_can_fail_independently():
    report = observations()
    row = report["observations"]["attached"]
    row["received"] = [0, 4, 0]
    assert lab.counts(report) == (17, 18)
    row["reads"][1]["configuration"] = lab.PROFILE
    assert lab.counts(report) == (16, 18)
    row["reads"][0]["status"]["Secured Interfaces"] = "1"
    assert lab.counts(report) == (15, 18)
    row["received"] = [0, 0, 0]
    assert lab.counts(report) == (14, 18)
    row["received"] = [False, 4, 0]
    with pytest.raises(ValueError):
        lab.counts(report)


@pytest.mark.parametrize(
    "bad",
    [
        "interface Ethernet3\n mac security profile LAB",
        "interface Ethernet2\n mac security profile OTHER",
        "interface Ethernet2\n mac security profile LAB\n mac security profile LAB",
        "interface Ethernet2\n switchport\n  mac security profile LAB",
        "interface Ethernet2\n mac security profile LAB\ninterface Ethernet2",
        "mac security\n profile LAB\n  unknown option\ninterface Ethernet2",
    ],
)
def test_capture_rejects_ambiguous_or_unapproved_configuration(bad):
    with pytest.raises(lab.probe.CampaignError):
        lab.select(bad + "\nend\n")
