"""Bind the saved WAN policy and packet result to the same Cisco boot."""

import hashlib
import json

from lab.c8000v import vrf_mixed_peer as peer
from lab.c8000v.replay_vrf_filter import SOURCE, verify
from opennv_rosetta import check_nat_flows


def test_three_stage_wan_filter_capture_matches_configured_selection():
    base = SOURCE.parents[2]
    folder = base / "fixtures/captures/iosxe/c8000v-vrf-filter/trial-1"
    meta = json.loads((folder / "provenance.json").read_text())
    capture = (folder / "filtered.txt").read_bytes()
    raw = (folder / "vrf-filter.json").read_bytes()
    assert meta["mode"] == "vrf-filter" and meta["result"] == "matched"
    assert meta["removed"] and meta["runner_exit"] == 0 and meta["lan_ctrl_vlan"] == "off"
    assert meta["selected_lines"] == 35
    assert (
        hashlib.sha256(SOURCE.read_bytes()).hexdigest() == meta["runner_sha256"][meta["candidate"]]
    )
    assert hashlib.sha256(capture).hexdigest() == meta["filtered_sha256"]
    assert hashlib.sha256(raw).hexdigest() == meta["observations_sha256"]
    saved = verify(capture, raw)
    assert saved == (folder / "running-readback.cfg").read_text()
    phases = peer.replay_filter(raw, capture)["phases"]
    assert [p["phase"] for p in phases] == ["before", "removed", "restored"]
    assert [len(p["packets"]["observed"]) for p in phases] == [12, 14, 12]
    assert [p["packets"]["controls"] for p in phases] == [
        ["silent"] * 2,
        ["untranslated"] * 2,
        ["silent"] * 2,
    ]
    flows = (base / "examples/iosxe-nat-vrf-filter-flows.json").read_text()
    report = check_nat_flows("iosxe", saved, flows)
    assert report == check_nat_flows("iosxe", SOURCE.read_text(), flows)
    assert report["passed_known_checks"]
    assert len(report["results"]) == 8
    without = saved.replace("ip access-group WAN-EGRESS out", "")
    unbound = check_nat_flows("iosxe", without, flows)
    assert sum(not r["matched"] for r in unbound["results"]) == 6
    for attached, removed in zip(report["results"], unbound["results"], strict=True):
        assert attached["mapping"] == removed["mapping"]
        assert attached["actual"] == removed["actual"]
        if "egress-acl" in attached:
            assert removed["egress-acl"]["action"] == "unbound"
