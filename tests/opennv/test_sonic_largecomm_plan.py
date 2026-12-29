"""Offline checks for the fixed SONiC neighbor large-community campaign."""

import json
import re
from pathlib import Path

from lab.sonic.export_campaign import safe_fixture
from opennv_rosetta import parse, translate
from opennv_rosetta.sonic_paths import validate

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = json.loads((ROOT / "lab/sonic/campaign-large-communities-6.json").read_text())
FIXTURES = {
    row["id"]: row for row in json.loads((ROOT / "fixtures/research/sonic.json").read_text())
}
SOURCE = (
    "https://github.com/sonic-net/sonic-buildimage/blob/"
    "cbd805516d447590cbfaa934ee0a444a66673b2f/"
    "src/sonic-yang-models/yang-models/sonic-bgp-common.yang"
)
EXPECTED = {
    "sonic-bgp-large-community-ipv4-large": ("198.51.100.210", "ipv4_unicast", "large"),
    "sonic-bgp-large-community-ipv4-all": ("198.51.100.211", "ipv4_unicast", "all"),
    "sonic-bgp-large-community-ipv4-standard": (
        "198.51.100.212",
        "ipv4_unicast",
        "standard",
    ),
    "sonic-bgp-large-community-ipv6-large": (
        "2001:db8:feed:1::10",
        "ipv6_unicast",
        "large",
    ),
    "sonic-bgp-large-community-ipv6-all": (
        "2001:db8:feed:1::11",
        "ipv6_unicast",
        "all",
    ),
    "sonic-bgp-large-community-ipv6-standard": (
        "2001:db8:feed:1::12",
        "ipv6_unicast",
        "standard",
    ),
}


def payload(case_id):
    return json.loads(FIXTURES[case_id]["native"])


def test_campaign_is_fixed_and_uses_the_pinned_isolated_image():
    assert CAMPAIGN["campaign_id"] == "sonic-large-communities-6"
    assert CAMPAIGN["source_fixture_ids"] == list(EXPECTED)
    assert len(CAMPAIGN["source_fixture_ids"]) == len(set(CAMPAIGN["source_fixture_ids"])) == 6
    assert CAMPAIGN["artifact_sha256"] == (
        "70edc08645b119c226d217b0be2265e79af7dd9c52c23e5317e5d214f29b7f15"
    )
    assert CAMPAIGN["image_config_id"] == (
        "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934"
    )
    assert CAMPAIGN["limits"] == {
        "container_name": "opennv-rosetta-lab",
        "network": "none",
        "cpus": 1,
        "memory_bytes": 3221225472,
        "host_mounts": False,
        "privileged": False,
    }


def test_campaign_inputs_pass_the_runner_preflight():
    frozen_ids = {
        row["case_id"]
        for row in json.loads((ROOT / "fixtures/captures/sonic/manifest.json").read_text())["cases"]
    }
    for case_id in CAMPAIGN["source_fixture_ids"]:
        assert re.fullmatch(r"sonic-[a-z0-9-]+", case_id)
        assert case_id not in frozen_ids
        assert safe_fixture(FIXTURES[case_id])


def test_send_community_values_are_family_scoped_and_schema_backed():
    for case_id, (peer, family, value) in EXPECTED.items():
        row = FIXTURES[case_id]
        native = payload(case_id)
        assert row["feature"] == "bgp-large-community-send"
        assert row["source"] == SOURCE
        assert "no BGP session" in row["assumption"]
        assert native["BGP_GLOBALS"]["default"] == {
            "local_asn": "64520",
            "router_id": "192.0.2.210",
        }
        assert native["BGP_NEIGHBOR"] == {f"default|{peer}": {"asn": "64521"}}
        assert native["BGP_NEIGHBOR_AF"] == {
            f"default|{peer}|{family}": {"admin_status": "up", "send_community": value}
        }
        result = validate(row["native"])
        assert result.unverified_tables == result.unverified_fields == result.invalid_fields == 0


def test_each_input_roundtrips_through_the_sonic_typed_model():
    for case_id in EXPECTED:
        model = parse("sonic", FIXTURES[case_id]["native"])
        rendered = translate("sonic", model)
        assert parse("sonic", rendered) == model


def test_research_map_assigns_all_six_cases_to_the_inventory_feature():
    rows = (ROOT / "inventory/research-map.psv").read_text().splitlines()
    mappings = [line for line in rows if line.split("|", 1)[0] in EXPECTED]
    assert mappings == [f"{case_id}|BGP large communities" for case_id in EXPECTED]
