"""Cross-platform OpenConfig conversion for the small typed BGP fixture."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

ROOT = Path(__file__).resolve().parents[2]


def _bgp_protocol(data):
    instances = data["openconfig-network-instance:network-instances"]["network-instance"]
    default = next(row for row in instances if row["name"] == "default")
    return next(
        row
        for row in default["protocols"]["protocol"]
        if row["config"]["identifier"].endswith(":BGP")
    )


def _bgp_values(data):
    bgp = _bgp_protocol(data)["bgp"]
    global_config = bgp["global"]["config"]
    neighbors = bgp.get("neighbors", {}).get("neighbor", [])
    return (
        global_config["as"],
        global_config["router-id"],
        tuple(
            sorted(
                (row["config"]["neighbor-address"], row["config"]["peer-as"]) for row in neighbors
            )
        ),
    )


def _typed_bgp(platform):
    path = ROOT / "fixtures" / "typed" / f"{platform}.json"
    rows = json.loads(path.read_text(encoding="utf-8"))
    return next(row for row in rows if row["id"] == "bgp-0")["native"]


@pytest.mark.parametrize("source", PLATFORMS)
def test_bgp_fixture_round_trips_through_openconfig_for_every_platform(source):
    source_native = _typed_bgp(source)
    source_openconfig = to_openconfig(parse(source, source_native), platform=source)
    expected = (64512, "192.0.2.10", (("192.0.2.2", 64513),))
    assert _bgp_values(source_openconfig) == expected

    for target in PLATFORMS:
        candidate = from_openconfig(source_openconfig, platform=target)
        rendered = translate(target, candidate)
        restored_openconfig = to_openconfig(parse(target, rendered), platform=target)
        assert _bgp_values(restored_openconfig) == expected, (source, target)
        assert restored_openconfig == source_openconfig, (source, target)
        for neighbor in (
            _bgp_protocol(restored_openconfig)["bgp"].get("neighbors", {}).get("neighbor", [])
        ):
            assert "afi-safis" not in neighbor, (source, target)
        assert "activate" not in rendered.split(), (source, target)
