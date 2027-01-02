"""Replay saved guest output without a running lab."""

import hashlib
import json
from copy import deepcopy
from pathlib import Path

import pytest

from lab import batch
from lab.eos.dns_order import ALLOWED, EXPECTED, PHASES, CampaignError, counts, select
from opennv_rosetta import ROOT, check_device, parse, translate

FIXTURES = Path(__file__).parents[2] / "fixtures"
EOS = FIXTURES / "captures/eos/dns-order"
CAPTURE = EOS / "observations.json"
SEEN = json.loads(CAPTURE.read_bytes())


def test_saved_phases_distinguish_suffix_order_from_host_address_changes():
    record = json.loads((EOS / "provenance.json").read_bytes())
    assert record["capture_sha256"] == hashlib.sha256(CAPTURE.read_bytes()).hexdigest()
    assert counts(SEEN) == (2, 5)
    original = next(
        c["native"]
        for c in json.loads((FIXTURES / "research/eos.json").read_bytes())
        if c["id"] == record["source_fixture_id"]
    )
    assert original.splitlines() == list(PHASES["ordered"] + PHASES["selected"])
    for stage, row in SEEN["phases"].items():
        assert row["commands"] == ["accepted"] * len(PHASES[stage])
        assert row["first"] == row["repeat"]
        read = row["first"]
        assert read["unknown"] == 0
        if stage == "clear":
            assert read["selected"] == []
            continue
        native = "\n".join(read["selected"]) + "\n"
        intended = "\n".join(EXPECTED[stage]) + "\n"
        model = parse("eos", native)
        assert parse("eos", translate("eos", model)) == model
        checked = check_device("eos", intended, readback=native)
        if stage == "ordered":
            assert checked.passed_offline_checks
        else:
            assert checked.comparison == "different"
            assert checked.changed_fields == ("dns/static-host",)
            assert [s["address"] for s in model[ROOT]["dns"]["static-host"]] == [
                ["192.0.2.51", "192.0.2.52"],
                ["2001:db8::51", "2001:db8::52"],
            ]
    labels = SEEN["phases"]["append-first"]["repeat"]["selected"]
    assert [line for line in labels if line.startswith("ip domain-list")] == list(
        reversed(PHASES["ordered"])
    )


def test_guest_projection_excludes_unapproved_values_banners_and_nested_settings():
    suffix = next(iter(ALLOWED))
    assert select(
        f"banner login\n{suffix}\nEOF\n   {suffix}\nip host private.invalid 192.0.2.7\nend\n"
    ) == {"selected": [], "unknown": 1}
    for raw in (suffix, "end\noutside", f"{suffix}\n{suffix}\nend", "banner login\nend"):
        with pytest.raises(CampaignError):
            select(raw)
    changed = deepcopy(SEEN)
    changed["phases"]["ordered"]["repeat"]["selected"].reverse()
    assert counts(changed) == (1, 5)
    changed["phases"]["ordered"]["first"]["selected"].append("unapproved")
    with pytest.raises(ValueError):
        counts(changed)


def test_dns_campaign_is_schedulable_with_sonic_and_reports_mismatches(tmp_path):
    jobs, _ = batch.arguments(
        ["--sonic", "campaign-dns-order-5.json", "--eos", "dns-order", "--plan"]
    )
    assert len(batch.waves(jobs, 6, 2)) == 1
    folder = tmp_path / "captures/dns-order"
    folder.mkdir(parents=True)
    (folder / CAPTURE.name).write_bytes(CAPTURE.read_bytes())
    assert batch.case_counts(next(j for j in jobs if j.profile == "eos"), tmp_path) == {
        "passed": 2,
        "failed": 3,
    }


def test_public_dns_inputs_match_the_trial_and_cannot_hide_host_order():
    root = FIXTURES / "devices/dns-order"
    original = (root / "eos-input.cfg").read_text()
    observed = (root / "eos-returned.cfg").read_text()
    assert original.splitlines() == EXPECTED["selected"]
    assert observed.splitlines() == SEEN["phases"]["selected"]["repeat"]["selected"]
    assert check_device("eos", original, readback=observed).changed_fields == ("dns/static-host",)


def test_public_search_examples_match_the_openconfig_file():
    from opennv_rosetta.openconfig import from_openconfig, to_openconfig

    root = FIXTURES / "devices/dns-order"
    expected = json.loads((root / "openconfig.json").read_bytes())
    for profile in ("ios", "iosxe", "nxos", "iosxr", "eos", "vyos", "sonic"):
        suffix = ".json" if profile == "sonic" else ".cfg"
        raw = (root / (profile + suffix)).read_text()
        assert to_openconfig(parse(profile, raw), platform=profile) == expected
        assert translate(profile, from_openconfig(expected, platform=profile)) == raw
