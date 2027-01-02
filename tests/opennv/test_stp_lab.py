"""Reproduce translation checks from selected cEOS and SONiC readbacks."""

import hashlib
import json
from copy import deepcopy
from pathlib import Path

import pytest

from lab import batch
from lab.eos import stp_guard
from lab.eos.campaign.run import CampaignError
from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig
from opennv_rosetta.openconfig_stp import ROOT

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
CAPTURES = FIXTURES / "captures"
READS = {
    "access_edge_bpdu_on": "protected-host",
    "bpdu_guard_disable": "host-override",
    "root_guard": "protected-downstream",
    "loop_guard": "loop-guard-access",
    "filter_on": "filter-enable",
    "filter_off": "filter-disable",
    "guard_none": "guard-none",
}


def _saved(mode):
    return json.loads((CAPTURES / "eos" / mode / "observations.json").read_bytes())


@pytest.mark.parametrize("mode", stp_guard.PLANS)
def test_ethernet1_readback_after_each_change(mode, tmp_path):
    raw = (CAPTURES / "eos" / mode / "observations.json").read_bytes()
    info = json.loads((CAPTURES / "eos" / mode / "provenance.json").read_bytes())
    assert hashlib.sha256(raw).hexdigest() == info["capture_sha256"]
    assert info["network"] == "none" and info["removed"] is True
    assert stp_guard.DIGESTS[mode] == info["plan_sha256"]
    observed = _saved(mode)
    count = len(stp_guard.PLANS[mode])
    assert stp_guard.counts(observed, mode) == (count, count)
    jobs, _ = batch.arguments(["--sonic", "campaign-stp-5.json", "--eos", mode, "--plan"])
    assert len(batch.waves(jobs, 6, 2)) == 1
    directory = tmp_path / "captures" / mode
    directory.mkdir(parents=True)
    (directory / "observations.json").write_bytes(raw)
    assert batch.case_counts(next(job for job in jobs if job.profile == "eos"), tmp_path) == {
        "passed": count,
        "failed": 0,
    }
    expected = {
        r["id"]: r["native"] for r in json.loads((FIXTURES / "research/eos.json").read_bytes())
    }
    for phase, row in observed["phases"].items():
        assert row["first"] == row["repeat"]
        snap = row["first"]
        assert snap["unknown"] == 0
        config = "\n".join(snap["lines"]) + "\n"
        assert "switchport mode access" not in config
        selected = parse("eos", config)
        assert parse("eos", translate("eos", selected)) == selected
        data = to_openconfig(
            selected,
            platform="eos",
            eos_switchports={"show interfaces Ethernet1 switchport": snap["switchport"]},
        )
        if phase not in READS:
            assert ROOT not in data
            continue
        planned = expected["eos-stp-" + READS[phase]]
        assert to_openconfig(parse("eos", planned), platform="eos") == data
        target = from_openconfig(data, platform="nxos", interface_map={"Ethernet1": "Ethernet1/1"})
        nxos = translate("nxos", target)
        assert to_openconfig(parse("nxos", nxos), platform="nxos") == json.loads(
            json.dumps(data).replace("Ethernet1", "Ethernet1/1")
        )


def test_explicit_filter_override_differs_from_restoring_defaults():
    rows = _saved("stp-filter")["phases"]
    disabled = rows["filter_off"]["repeat"]["lines"]
    inherited = rows["filter_inherit"]["repeat"]["lines"]
    assert set(disabled) - set(inherited) == {"   spanning-tree bpdufilter disable"}
    assert set(rows["guard_none"]["repeat"]["lines"]) - set(inherited) == {
        "   spanning-tree guard none"
    }
    assert rows["guard_inherit"]["repeat"]["lines"] == inherited


def test_incomplete_or_conflicting_snapshots_do_not_pass():
    report = _saved("stp-guard")
    altered = deepcopy(report)
    altered["phases"]["bpdu_guard_disable"]["repeat"]["lines"].remove(
        "   spanning-tree bpduguard disable"
    )
    assert stp_guard.counts(altered) == (6, 7)
    changed = deepcopy(report)
    changed["phases"]["root_guard"]["first"]["switchport"]["Operational Mode"] = "trunk"
    assert stp_guard.counts(changed) == (6, 7)
    changed["phases"]["loop_guard"]["first"]["lines"].append("unapproved")
    with pytest.raises(ValueError):
        stp_guard.counts(changed)
    report["phases"]["root_guard"]["commands"][0] = "rejected"
    assert stp_guard.counts(report) == (6, 7)


def test_limit_capture_to_ethernet1_without_banner_content():
    body = "interface Ethernet1\n   spanning-tree guard root\n"
    with_banner = "banner login\n" + body + "EOF\n"
    selected = stp_guard.select(
        with_banner
        + body
        + "   spanning-tree unknown\ninterface Ethernet11\n   spanning-tree guard loop\nend"
    )
    assert selected == {"lines": body.splitlines(), "unknown": 1}
    for malformed in (body, body + body + "end", body + "end\nextra", with_banner + "end"):
        with pytest.raises(CampaignError):
            stp_guard.select(malformed)
    with pytest.raises(CampaignError):
        stp_guard.status("Administrative Mode: access\nAdministrative Mode: trunk\n")


def test_sonic_port_state_stays_explicit():
    folder = CAPTURES / "sonic/campaigns/sonic-stp-5"
    for case in ("mst-edge-link", "mst-root-guard", "mst-shared", "pvst-protected"):
        row = json.loads((folder / ("sonic-stp-" + case + ".json")).read_bytes())
        cfg = row["sanitized_readback_config"]
        assert json.loads(translate("sonic", parse("sonic", json.dumps(cfg)))) == cfg
        options = cfg["STP_PORT"]["Ethernet8"]
        assert options["enabled"] == "true"
        if case == "pvst-protected":
            assert options["bpdu_guard_do_disable"] == "true" and options["portfast"] == "true"
        else:
            assert cfg["STP"]["GLOBAL"]["mode"] == "mst"
            assert options["link_type"] in {"shared", "point-to-point"}
