"""Offline conversion between each source and destination profile."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, parse, translate
from opennv_rosetta.openconfig import INSTANCES, from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("source", PLATFORMS)
def test_bgp_fixture_round_trips_without_implied_activation(source):
    rows = json.loads((BASE / f"fixtures/typed/{source}.json").read_text())
    native = next(row for row in rows if row["id"] == "bgp-0")["native"]
    data = to_openconfig(parse(source, native), platform=source)
    (instance,) = data[INSTANCES]["network-instance"]
    (protocol,) = instance["protocols"]["protocol"]
    bgp = protocol["bgp"]
    assert bgp["global"]["config"] == {"as": 64512, "router-id": "192.0.2.10"}
    (neighbor,) = bgp["neighbors"]["neighbor"]
    assert neighbor == {
        "neighbor-address": "192.0.2.2",
        "config": {"neighbor-address": "192.0.2.2", "peer-as": 64513},
    }
    for target in PLATFORMS:
        rendered = translate(target, from_openconfig(data, platform=target))
        assert "activate" not in rendered.split(), (source, target)
        assert to_openconfig(parse(target, rendered), platform=target) == data, (source, target)
