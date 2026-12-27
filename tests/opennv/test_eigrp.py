"""Independent EIGRP assertions, hierarchy boundaries and profile guards."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, merge, parse, translate
from opennv_rosetta.model import ROOT
from opennv_rosetta.render import normalized

CASES = [
    (p.stem, r)
    for p in (Path(__file__).parents[2] / "fixtures/research").glob("*.json")
    for r in json.loads(p.read_text())
    if "eigrp" in r["id"]
]


def roundtrip(profile, text):
    model = parse(profile, text)
    rendered = translate(profile, model)
    assert normalized(parse(profile, rendered)) == normalized(model)
    return model


@pytest.mark.parametrize("profile,case", [pytest.param(p, r, id=r["id"]) for p, r in CASES])
def test_research_configs_keep_eigrp_mode_and_settings(profile, case):
    data = roundtrip(profile, case["native"])
    with pytest.raises(ConfigError):
        translate("iosxr" if profile != "iosxr" else "nxos", data)


def process(model):
    (item,) = model[ROOT]["routing"]["eigrp-process"]
    return item


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_classic_defaults_zero_wildcard_and_explicit_omission(platform):
    source = """router eigrp 64512
 network 192.0.2.15 0.0.0.0
 network 198.51.100.0
 passive-interface default
 no passive-interface GigabitEthernet0/1
 eigrp router-id 192.0.2.17
 eigrp stub connected summary
 no auto-summary
 variance 3
 maximum-paths 4
"""
    model = roundtrip(platform, source)
    assert process(model) == {
        "id": "64512",
        "profile": platform,
        "syntax": "classic",
        "config": {
            "eigrp-network": [
                {"address": "192.0.2.15", "wildcard": "0.0.0.0"},
                {"address": "198.51.100.0", "wildcard": "implicit"},
            ],
            "passive-default": True,
            "eigrp-passive": [{"name": "GigabitEthernet0/1", "passive": False}],
            "router-id": "192.0.2.17",
            "stub": {"advertise": ["connected", "summary"]},
            "auto-summary": False,
            "variance": 3,
            "maximum-paths": 4,
        },
    }
    updated = merge(parse(platform, "router eigrp 64512\n variance 4\n"), model)
    assert process(updated)["config"]["variance"] == 4
    assert len(process(updated)["config"]["eigrp-network"]) == 2


@pytest.mark.parametrize("qualifier", ["ipv4 vrf 10", "ipv4 vrf 10 unicast", "ipv4 unicast vrf 10"])
def test_managed_service_vpn_omp_and_nested_submodes(qualifier):
    text = f"""router eigrp BRANCH
 address-family {qualifier} autonomous-system 65010
  network 198.51.100.0 0.0.0.255
  af-interface GigabitEthernet1
   hello-interval 10
   hold-time 40
   no split-horizon
  exit-af-interface
  topology base
   redistribute omp metric 1000000 100 255 1 1500
   redistribute static
  exit-af-topology
 exit-address-family
"""
    model = roundtrip("iosxe_sdwan", text)
    (af,) = process(model)["eigrp-family"]
    assert af["vrf"] == "10"
    assert af["config"]["autonomous-system"] == 65010
    assert af["base-topology"] == {
        "redistribute-static": True,
        "redistribute-omp": {
            "bandwidth": 1000000,
            "delay": 100,
            "reliability": 255,
            "load": 1,
            "mtu": 1500,
        },
    }
    assert af["eigrp-interface"] == [
        {
            "name": "GigabitEthernet1",
            "config": {"hello-interval": 10, "hold-time": 40, "split-horizon": False},
        }
    ]
    assert "address-family " + qualifier + " autonomous-system 65010" in translate(
        "iosxe_sdwan", model
    )


def test_named_process_keeps_ipv4_and_ipv6_in_the_same_vrf():
    source = """router eigrp CAMPUS
 address-family ipv4 unicast vrf RED autonomous-system 200
  network 192.0.2.0 0.0.0.255
  topology base
   maximum-paths 8
   variance 2
  exit-af-topology
 exit-address-family
 address-family ipv6 unicast vrf RED autonomous-system 200
  af-interface default
   passive-interface
  exit-af-interface
 exit-address-family
"""
    v4, v6 = process(roundtrip("iosxe", source))["eigrp-family"]
    assert v4["base-topology"] == {"maximum-paths": 8, "variance": 2}
    assert "base-topology" not in v6
    assert v6["eigrp-interface"][0]["config"] == {"passive": True}


def test_iosxr_process_and_vrf_have_separate_interfaces():
    source = """router eigrp 65100
 address-family ipv4
  router-id 192.0.2.1
  interface GigabitEthernet 0/0/0/0
   bandwidth-percent 50
 vrf BLUE
  address-family ipv4
   autonomous-system 65101
   router-id 192.0.2.2
   interface GigabitEthernet 0/0/0/1
"""
    global_af, vrf = process(roundtrip("iosxr", source))["eigrp-family"]
    assert global_af["vrf"] == "default"
    assert global_af["eigrp-interface"] == [
        {"name": "GigabitEthernet0/0/0/0", "config": {"bandwidth-percent": 50}}
    ]
    assert vrf["config"] == {"autonomous-system": 65101, "router-id": "192.0.2.2"}
    assert vrf["eigrp-interface"] == [{"name": "GigabitEthernet0/0/0/1"}]


def test_nxos_interface_binding_is_independent_of_process_attributes():
    source = """feature eigrp
interface ethernet 1/26
 ip router eigrp LAB
 ip passive-interface eigrp LAB
 ipv6 router eigrp LAB6
router eigrp LAB
 autonomous-system 65010
 address-family ipv4 unicast
  maximum-paths 4
  redistribute static route-map LAB-STATIC
"""
    data = roundtrip("nxos", source)
    assert data[ROOT]["system"]["config"]["nxos-feature"] == ["eigrp"]
    cfg = data[ROOT]["interfaces"]["interface"][0]["config"]
    assert cfg["nxos-eigrp"] == [
        {"family": "ipv4", "process": "LAB", "participate": True, "passive": True},
        {"family": "ipv6", "process": "LAB6", "participate": True},
    ]
    assert process(data)["eigrp-family"][0]["config"] == {
        "maximum-paths": 4,
        "redistribute-static-map": "LAB-STATIC",
    }


@pytest.mark.parametrize(
    "metric",
    [
        "0 1 1 1 1500",
        "4294967296 1 1 1 1500",
        "1 4294967296 1 1 1500",
        "1 1 256 1 1500",
        "1 1 1 0 1500",
        "1 1 1 256 1500",
        "1 1 1 1 0",
        "1 1 1 1 65536",
        "1 1 1 1500",
        "1 1 1 1 1500 50",
        "1 1 1 1 -1",
    ],
)
def test_omp_metric_arity_and_bounds(metric):
    with pytest.raises(ConfigError):
        parse(
            "iosxe_sdwan",
            "router eigrp LAB\n address-family ipv4 vrf 10 autonomous-system 1\n  topology base\n   redistribute omp metric "
            + metric,
        )


@pytest.mark.parametrize(
    "profile,body",
    [
        ("ios", "router eigrp 0"),
        ("iosxe", "router eigrp 65536"),
        ("ios", "router eigrp 31\n variance 129"),
        ("ios", "router eigrp 31\n maximum-paths 0"),
        ("ios", "router eigrp 31\n eigrp stub connected receive-only"),
        ("ios", "router eigrp 31\n network 192.0.2.0 0.0.256.1"),
        ("ios", "router eigrp 31\n network 192.0.2.0 implicit"),
        ("iosxe", "router eigrp 31\n eigrp router-id 192.0.2.1\n eigrp router-id 192.0.2.2"),
        (
            "iosxe",
            "router eigrp CAMPUS\n address-family ipv4 autonomous-system 4\n  exit-af-interface",
        ),
        (
            "iosxe",
            "router eigrp CAMPUS\n address-family ipv4 autonomous-system 4\n  topology base\n   redistribute omp metric 1 2 3 4 5",
        ),
        ("iosxe_sdwan", "router eigrp 10"),
        ("iosxe_sdwan", "router eigrp SITE\n address-family ipv4 autonomous-system 4"),
        ("iosxe_sdwan", "router eigrp SITE\n address-family ipv4 vrf 512 autonomous-system 4"),
        ("iosxe_sdwan", "router eigrp SITE\n address-family ipv4 vrf 0 autonomous-system 4"),
        (
            "iosxe_sdwan",
            "router eigrp SITE\n address-family ipv4 vrf 10 autonomous-system 4\n  eigrp router-id 192.0.2.5",
        ),
        (
            "iosxe_sdwan",
            "router eigrp SITE\n address-family ipv4 vrf 10 autonomous-system 4\n  redistribute omp metric 1 2 3 4 5",
        ),
        ("nxos", "router eigrp LAB\n passive-interface ethernet 1/26"),
        ("nxos", "interface Ethernet1/1\n ip router eigrp RED\n ip passive-interface eigrp BLUE"),
        ("nxos", "router eigrp LAB\n address-family ipv4 unicast\n  redistribute static"),
        ("iosxr", "router eigrp 10\n vrf EMPTY"),
        ("iosxr", "router eigrp 10\n address-family ipv4\n  network 192.0.2.0 0.0.0.255"),
        ("eos", "router eigrp 10\n network 192.0.2.0"),
    ],
)
def test_out_of_scope_or_ambiguous_eigrp_is_rejected(profile, body):
    with pytest.raises(ConfigError):
        parse(profile, body)


def test_dual_stack_managed_eigrp_preserves_bare_redistribution_and_table_filter():
    text = """router eigrp WAN
 address-family ipv4 unicast vrf 7 autonomous-system 100
  topology base
   table-map LAB4 filter
   redistribute omp
  exit-af-topology
 exit-address-family
 address-family ipv6 unicast vrf 7 autonomous-system 200
  topology base
   table-map LAB6
   redistribute omp
  exit-af-topology
 exit-address-family
"""
    af4, af6 = process(roundtrip("iosxe_sdwan", text))["eigrp-family"]
    assert af4["base-topology"] == {
        "eigrp-table-map": {"name": "LAB4", "filter": True},
        "redistribute-omp": {},
    }
    assert af6["base-topology"] == {
        "eigrp-table-map": {"name": "LAB6", "filter": False},
        "redistribute-omp": {},
    }
    af6["base-topology"]["redistribute-omp"]["load"] = 1
    with pytest.raises(ConfigError):
        translate(
            "iosxe_sdwan",
            {
                ROOT: {
                    "routing": {
                        "eigrp-process": [
                            {
                                "id": "WAN",
                                "profile": "iosxe_sdwan",
                                "syntax": "named",
                                "eigrp-family": [af6],
                            }
                        ]
                    }
                }
            },
        )


def test_nxos_named_ipv6_instance_retains_family_as():
    model = roundtrip(
        "nxos",
        "feature eigrp\nrouter eigrp CAMPUS6\n address-family ipv6 unicast\n  autonomous-system 65016\n",
    )
    (family,) = process(model)["eigrp-family"]
    assert family["family"] == "ipv6" and family["config"] == {"autonomous-system": 65016}


@pytest.mark.parametrize(
    "profile,id",
    [("nxos", "ONE-TWO"), ("nxos", "A" * 21), ("iosxr", "LAB"), ("iosxr", "0"), ("iosxr", "65536")],
)
def test_instance_identifiers_match_their_dialect(profile, id):
    with pytest.raises(ConfigError):
        parse(profile, f"router eigrp {id}\n address-family ipv4 unicast\n")
