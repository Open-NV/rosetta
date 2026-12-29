"""Keep the 30-case SONiC fabric export tied to its research inputs and evidence."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLAN_PATH = ROOT / "lab/sonic/campaign-fabric-30.json"
RESEARCH_PATH = ROOT / "fixtures/research/sonic.json"
CAPTURES = ROOT / "fixtures/captures/sonic/campaigns/sonic-fabric-30"
PLAN = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
RESEARCH = {row["id"]: row for row in json.loads(RESEARCH_PATH.read_text(encoding="utf-8"))}
EXPECTED_IDS = {
    "sonic-fabric-tc-pg-global",
    "sonic-fabric-tc-pg-ethernet0",
    "sonic-fabric-pfc-queue-global",
    "sonic-fabric-pfc-queue-ethernet0",
    "sonic-fabric-pfc-pg-global",
    "sonic-fabric-pfc-pg-ethernet0",
    "sonic-fabric-dscp-fc-sparse",
    "sonic-fabric-dscp-fc-dense",
    "sonic-fabric-mpls-tc-sparse",
    "sonic-fabric-mpls-tc-dense",
    "sonic-fabric-flow-omitted",
    "sonic-fabric-flow-paused",
    "sonic-fabric-flow-watchdog",
    "sonic-fabric-flow-clear",
    "sonic-fabric-flow-two-ports",
    "sonic-fabric-flow-override",
    "sonic-fabric-physical-queue-global",
    "sonic-fabric-physical-queue-ethernet0",
    "sonic-fabric-schedule-byte-rate",
    "sonic-fabric-schedule-packet-rate",
    "sonic-fabric-peer-dual-ipv4-maps",
    "sonic-fabric-peer-dual-ipv6-maps",
    "sonic-fabric-peer-dual-family-maps",
    "sonic-fabric-peer-nvo-selects-second",
    "sonic-fabric-peer-vni-low-boundary",
    "sonic-fabric-peer-vni-high-boundary",
    "sonic-fabric-peer-l3-vni-association",
    "sonic-fabric-peer-l3-vni-ipv6-underlay-addresses",
    "sonic-fabric-peer-numeric-vlan-map-values",
    "sonic-fabric-peer-standalone-dynamic-map-name",
}


def test_campaign_pairs_all_research_originals_and_states_platform_limitations():
    assert PLAN["schema"] == "opennv-rosetta-sonic-campaign/v1"
    assert PLAN["campaign_id"] == "sonic-fabric-30"
    assert (
        PLAN["artifact_sha256"]
        == "70edc08645b119c226d217b0be2265e79af7dd9c52c23e5317e5d214f29b7f15"
    )
    assert PLAN["source_revision"] == "cbd805516d447590cbfaa934ee0a444a66673b2f"
    assert len(PLAN["source_fixture_ids"]) == len(set(PLAN["source_fixture_ids"])) == 30
    assert set(PLAN["source_fixture_ids"]) == EXPECTED_IDS
    assert EXPECTED_IDS <= RESEARCH.keys()
    assert PLAN["excluded"] == ["MACsec fixtures"]
    assert PLAN["limits"] == {
        "container_name": "opennv-rosetta-lab",
        "network": "none",
        "cpus": 1,
        "memory_bytes": 3221225472,
        "host_mounts": False,
        "privileged": False,
    }
    for fixture_id in PLAN["source_fixture_ids"]:
        row = RESEARCH[fixture_id]
        assert row["feature"] and row["source"] and row["assumption"]
        assert "macsec" not in row["native"].lower()


def test_readbacks_record_the_same_isolation_limits_as_the_plan():
    manifest = json.loads((CAPTURES / "manifest.json").read_text())
    assert manifest["schema"] == "opennv-rosetta-sonic-campaign-manifest/v1"
    limits = {k: PLAN["limits"][k] for k in ("network", "cpus", "memory_bytes")}
    for fixture_id in EXPECTED_IDS:
        capture = json.loads((CAPTURES / f"{fixture_id}.json").read_text())
        assert capture["schema"] == "opennv-rosetta-sonic-configdb-capture/v1"
        provenance = capture["provenance"]
        assert provenance["campaign_id"] == PLAN["campaign_id"]
        assert provenance["isolated_container"] == limits
