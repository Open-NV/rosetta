"""Convert the saved default-table BGP session examples to every destination offline."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, parse, translate
from opennv_rosetta.openconfig import INSTANCES, from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2]
SESSIONS = {
    "bgp-0": (64512, "192.0.2.2", 64513),
    "bgp-1": (4200000000, "2001:db8::2", 4200000001),
    "bgp-2": (64512, "203.0.113.99", 64512),
}
ADDITIONAL = {
    "eos": {"eos-bgp-ipv6-family", "eos-bgp-peer-timers"},
    "ios": {"ios-bgp-neighbor", "ios-bgp-address-family"},
    "nxos": {"nxos-bgp-address-family"},
    "sonic": {"sonic-bgp-timed-neighbor"},
    "vyos": {"vyos-bgp-neighbor-timers"},
}


def examples(source, folder, ids):
    rows = json.loads((BASE / f"fixtures/{folder}/{source}.json").read_text())
    selected = {row["id"]: row["native"] for row in rows if row["id"] in ids}
    assert selected.keys() == set(ids)
    return selected


@pytest.mark.parametrize("source", PLATFORMS)
def test_bgp_sessions_round_trip_for_every_destination(source):
    inputs = examples(source, "typed", SESSIONS)
    if source in ADDITIONAL:
        inputs.update(examples(source, "research", ADDITIONAL[source]))
    for case, raw in inputs.items():
        model = parse(source, raw)
        data = to_openconfig(model, platform=source)
        assert from_openconfig(data, platform=source) == model, case
        if case in SESSIONS:
            local, address, remote = SESSIONS[case]
            (instance,) = data[INSTANCES]["network-instance"]
            (protocol,) = instance["protocols"]["protocol"]
            bgp = protocol["bgp"]
            assert bgp["global"]["config"] == {"as": local, "router-id": "192.0.2.10"}
            (neighbor,) = bgp["neighbors"]["neighbor"]
            assert neighbor == {
                "neighbor-address": address,
                "config": {"neighbor-address": address, "peer-as": remote},
            }
        for target in PLATFORMS:
            rendered = translate(target, from_openconfig(data, platform=target))
            if case in SESSIONS:
                assert "activate" not in rendered.split(), (case, source, target)
            actual = to_openconfig(parse(target, rendered), platform=target)
            assert actual == data, (case, source, target)
