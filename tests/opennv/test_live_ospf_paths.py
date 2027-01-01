"""Check actual route counts independently from command acceptance."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from lab.batch import Job, case_counts
from lab.eos.ospf import paths
from lab.sonic.split.ospf import run
from lab.vyos.ospfpaths import report as vyos
from opennv_rosetta import ROOT as DEVICE
from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.device_check import check_device
from opennv_rosetta.openconfig import to_openconfig
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).resolve().parents[2]
CAP = ROOT / "fixtures/captures/ospf-paths"


def read(name):
    return json.loads((CAP / f"{name}.json").read_bytes())


def test_separate_running_config_and_routing_labs_retain_provenance():
    provenance = read("provenance")
    trials = {v["file"].removesuffix(".json"): v for v in provenance["trials"]}
    assert len(trials) == len(provenance["trials"])
    assert set(trials) == {file.stem for file in CAP.glob("*.json") if file.stem != "provenance"}
    for key, item in trials.items():
        assert hashlib.sha256((CAP / item["file"]).read_bytes()).hexdigest() == item["sha256"]
        assert len(item["runner_revision"]) == 40 and item["runner_sha256"]
        assert datetime.fromisoformat(item["started_utc"]) < datetime.fromisoformat(
            item["finished_utc"]
        )
        assert item["exit_status"] == 0 or not (
            read(key).get("complete") or read(key).get("phase") == "complete"
        )
    assert provenance["sonic"]["image_config_id"] == run.frr_lab.IMAGE
    assert provenance["eos"]["image_archive_sha512"] in (ROOT / "lab/eos/run.sh").read_text()
    assert (
        trials["eos-3"]["started_utc"]
        < trials["sonic-1"]["started_utc"]
        < trials["eos-3"]["finished_utc"]
    )


def test_eos_matches_two_scoped_reads_and_cleans_up_both_processes(tmp_path):
    for attempt in ("eos-1", "eos-2"):
        with pytest.raises(ValueError):
            paths.counts(read(attempt))
    data = read("eos-3")
    assert paths.counts(data) == (21, 21)
    folder = tmp_path / "captures/ospf-paths"
    folder.mkdir(parents=True)
    (folder / "observations.json").write_text(json.dumps(data))
    assert case_counts(Job("eos", ("ospf-paths",)), tmp_path) == {"passed": 21, "failed": 0}
    cases = {
        c["id"]: c["native"] for c in json.loads((ROOT / "fixtures/research/eos.json").read_bytes())
    }
    for index, scope in enumerate(paths.PROCESSES):
        for number in paths.LIMITS:
            block = data["observations"][f"{index}-{number}"]["first"][scope]
            native = scope + "\n" + "".join(" " + line + "\n" for line in block)
            key = "eos-ospf-paths-" + ("vrf-" if index else "") + str(number)
            assert native == cases[key]
            config = parse("eos", native)
            assert parse("eos", translate("eos", config)) == config
    data["observations"]["1-4"]["repeat"] = {}
    assert paths.counts(data) == (20, 21)


def test_selector_never_confuses_process_scopes_or_other_protocols():
    raw = "router bgp 64512\n   maximum-paths 7\nrouter ospf 27\n   max-lsa 12000\n   maximum-paths 2\n   router-id 192.0.2.27\n!"
    assert paths.selected(raw) == {paths.PROCESSES[0]: ["router-id 192.0.2.27", "maximum-paths 2"]}
    with pytest.raises(ValueError):
        paths.selected(raw + "\nrouter ospf 77\n")
    with pytest.raises(ValueError):
        paths.selected(raw.replace("maximum-paths 2", "maximum-paths unexpected"))


def test_frr_never_treats_a_reachable_prefix_as_proof_of_the_right_path():
    first = read("sonic-1")
    assert run.issues(first, initial=True) == []
    assert run.arguments()[:2] == ["-I", "-c"]
    for sample in ("sonic-2", "sonic-3"):
        with pytest.raises(ValueError):
            run.issues(read(sample))
    row = first["observations"]["one"]["red"]
    assert row["replies"] == 3
    row["kernel"] = ["Ethernet0", "Ethernet4"]
    assert run.issues(first, initial=True) == ["one-red"]


def test_frr_cost_overrides_a_higher_path_limit_until_the_costs_match():
    data = read("sonic-4")
    assert data == read("sonic-5")
    assert run.issues(data) == []
    assert data["interface_cli"]["higher-cost"] == {"exit_status": 0, "response": "no-change-note"}
    assert (
        sum(row["replies"] for pair in data["observations"].values() for row in pair.values()) == 30
    )
    rows = data["observations"]
    assert rows["one"]["red"]["rib"] == ["Ethernet0"]
    assert rows["raised-limit"]["red"]["rib"] == ["Ethernet4"]
    assert rows["restored"]["red"]["rib"] == ["Ethernet0", "Ethernet4"]
    for table in ("rib", "kernel"):
        rows["raised-limit"]["red"][table] = ["Ethernet0"]
    assert run.issues(data) == ["raised-limit-stale-port"]


@pytest.mark.parametrize("field", ["command", "response", "readback"])
def test_frr_accepts_the_known_note_only_with_a_successful_command_and_correct_readback(field):
    data = read("sonic-4")
    if field == "command":
        data["interface_cli"]["restored"]["exit_status"] = 1
    elif field == "response":
        data["interface_cli"]["higher-cost"]["response"] = "diagnostic"
    else:
        data["cost_changes"]["higher-cost"]["cost"] = 10
    with pytest.raises(ValueError):
        run.issues(data)


def test_vyos_checks_both_layers_then_flags_the_extra_parent_at_cleanup(tmp_path):
    data = read("vyos-1")
    assert vyos.counts(data) == (5, 6)
    folder = tmp_path / "captures"
    folder.mkdir()
    (folder / "trial.json").write_text(json.dumps(data))
    assert case_counts(Job("vyos", ("ospfpaths",)), tmp_path) == {"passed": 5, "failed": 1}
    for stage, row in data["stages"].items():
        if stage == "restored":
            assert row == {"configuration": "empty-parent", "frr": "not-queried"}
            continue
        assert row["configuration"] == row["frr"] == ("absent" if stage == "implicit" else stage)
        native = (ROOT / "lab/vyos/ospfpaths" / f"{stage}.set").read_text()
        model = parse("vyos", native)
        assert parse("vyos", translate("vyos", model)) == model
    data["stages"]["64"]["frr"] = "4"
    assert vyos.counts(data) == (4, 6)


def test_vyos_empty_protocols_is_a_distinct_reviewable_configuration():
    native = (ROOT / "lab/vyos/ospfpaths/observed-cleanup.set").read_text()
    require_valid(native)
    model = parse("vyos", native)
    assert model == {DEVICE: {"vyos-empty-protocols": True}}
    assert translate("vyos", model) == native
    assert "vyos-empty-protocols-review-required" in check_device("vyos", native).candidate.issues
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="vyos")
    with pytest.raises(ConfigError):
        translate("ios", model)
    with pytest.raises(ConfigError):
        translate("vyos", {DEVICE: {"vyos-empty-protocols": False}})
    host = "set system host-name edge-lab\n"
    assert parse("vyos", translate("vyos", parse("vyos", host + native))) == parse(
        "vyos", host + native
    )
    for extra in (
        native,
        "set protocols ospf maximum-paths 4\n",
        "set protocols static route 192.0.2.0/24 next-hop 198.51.100.2\n",
    ):
        for config in (extra + native, native + extra):
            with pytest.raises(ConfigError):
                parse("vyos", config)
    model[DEVICE].update(parse("vyos", "set protocols ospf maximum-paths 4\n")[DEVICE])
    with pytest.raises(ConfigError):
        translate("vyos", model)
