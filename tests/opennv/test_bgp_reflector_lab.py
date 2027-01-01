"""Replay the IOS XE input, actual cEOS exchange and SONiC database results."""

import hashlib
import json
from copy import deepcopy
from pathlib import Path

import pytest

from lab import batch
from lab.eos.peer.reflect_session import CampaignError, candidate, counts, select, worker_source
from lab.sonic.export_campaign import canonical_input
from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.openconfig import _ordered, from_openconfig, to_openconfig

ROOT = Path(__file__).resolve().parents[2]
CAPTURES = ROOT / "fixtures/captures"
EOS = CAPTURES / "eos/bgp-reflector"
SONIC = CAPTURES / "sonic/campaigns/sonic-reflector-6"
BATCH = CAPTURES / "batch/bgp-reflector.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_runner_and_capture_are_bound_to_the_same_inputs():
    info = json.loads((EOS / "provenance.json").read_bytes())
    assert info["runner_revision"] == "0d91633b6189dbe7de3dfde6f59beb29dc3f7e00"
    assert info["release"] == "4.35.8M" and info["cleanup_checked"]
    assert info["archive_sha512"] in (ROOT / "lab/eos/run.sh").read_text()
    assert not info["traffic_forwarding_tested"] and not info["persistence_tested"]
    assert info["resources"] == {"network": "none", "cpus": 1, "memory_bytes": 3 * 1024**3}
    assert info["artifacts"] == {
        p.name: digest(p) for p in EOS.iterdir() if p.name != "provenance.json"
    }
    assert info["batch_sha256"] == digest(BATCH)
    assert info["sonic_manifest_sha256"] == digest(SONIC / "manifest.json")
    for f in ("examples/iosxe-bgp-reflector.cfg", "examples/iosxe-bgp-reflector.json"):
        assert info["conversion_sha256"][f] == digest(ROOT / f)
    # Compile the exact concatenation. A second future import would fail on the guest.
    compile(worker_source(), "<isolated-reflector>", "exec")


def test_parallel_runner_replays_both_withdrawals(tmp_path):
    jobs, opts = batch.arguments(
        ["--eos", "bgp-reflector", "--sonic", "campaign-reflector-6.json", "--plan"]
    )
    assert opts.plan and len(batch.waves(jobs, 6, 2)) == 1
    report = json.loads(BATCH.read_bytes())
    assert report["observed_overlaps"] == [["eos", "sonic"]]
    assert report["simultaneously_running"] == ["eos", "sonic"]
    assert all(row["exit_code"] == 0 and row["failed"] == 0 for row in report["results"].values())
    assert report["results"]["sonic"]["passed"] == 6 and report["results"]["eos"]["passed"] == 2
    directory = tmp_path / "captures/bgp-reflector"
    directory.mkdir(parents=True)
    (directory / "observations.json").write_bytes((EOS / "observations.json").read_bytes())
    job = next(j for j in jobs if j.profile == "eos")
    assert batch.case_counts(job, tmp_path) == {"passed": 2, "failed": 0}
    readings = json.loads((EOS / "observations.json").read_bytes())
    for field in (
        "withdrawal",
        "from",
        "to",
        "prefix",
        "originator_id",
        "next_hop",
        "cluster_list",
        "local_pref",
    ):
        bad = deepcopy(readings)
        del bad["reflections"][1][field]
        with pytest.raises(ValueError):
            counts(bad)


def test_live_neighbor_reordering_preserves_both_roles_across_all_supported_destinations():
    model, commands = candidate()
    assert commands == (EOS / "translated.cfg").read_text()
    observed = (EOS / "observed.cfg").read_text()
    assert observed != commands and select(observed, model) == observed
    actual = to_openconfig(parse("eos", observed), platform="eos")
    assert _ordered(actual) == _ordered(model)
    for p in ("ios", "iosxe", "iosxr", "nxos", "eos", "vyos", "sonic"):
        native = translate(p, from_openconfig(actual, platform=p))
        assert _ordered(to_openconfig(parse(p, native), platform=p)) == _ordered(actual)
    for bad in (
        observed.replace("   neighbor 192.0.2.99 route-reflector-client\n", ""),
        observed.replace("remote-as 64512", "remote-as 64517"),
        observed.replace(" activate", " shutdown"),
    ):
        with pytest.raises((ConfigError, CampaignError)):
            select(bad, model)


def test_six_database_reads_match_the_native_inputs_including_explicit_false():
    spec = json.loads((ROOT / "lab/sonic/campaign-reflector-6.json").read_bytes())
    manifest = json.loads((SONIC / "manifest.json").read_bytes())
    cases = {
        c["id"]: c["native"]
        for c in json.loads((ROOT / "fixtures/research/sonic.json").read_bytes())
    }
    assert manifest["passed"] == 6 and not manifest["failed"]
    assert [r["case_id"] for r in manifest["cases"]] == spec["source_fixture_ids"]
    for case in manifest["cases"]:
        name = case["case_id"]
        capture = json.loads((SONIC / f"{name}.json").read_bytes())
        expected = json.loads(cases[name])
        assert case["status"] == capture["status"] == "passed"
        assert (
            case["input_sha256"]
            == capture["input_sha256"]
            == hashlib.sha256(canonical_input(expected)).hexdigest()
        )
        assert capture["artifact"]["sha256"] == spec["artifact_sha256"]
        assert capture["sanitized_readback_config"] == capture["expected_config"] == expected
        model = to_openconfig(parse("sonic", cases[name]), platform="sonic")
        rendered = translate("sonic", from_openconfig(model, platform="sonic"))
        assert json.loads(rendered) == expected
    disabled = json.loads(cases["sonic-rr-interchange-disabled"])["BGP_NEIGHBOR_AF"]
    assert disabled["default|192.0.2.99|ipv4_unicast"]["rrclient"] == "false"
