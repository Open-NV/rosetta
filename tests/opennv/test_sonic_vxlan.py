"""Offline validation of SONiC VXLAN CONFIG_DB translation."""

import json

import pytest

from opennv_rosetta.model import ROOT, ConfigError
from opennv_rosetta.parsers import parse as parse_candidate
from opennv_rosetta.render import translate
from opennv_rosetta.sonic_paths import validate as validate_paths
from opennv_rosetta.sonic_vxlan import (
    EvpnNvo,
    SonicVxlanConfig,
    VlanVniMap,
    VlanVrf,
    VrfVni,
    VxlanTunnel,
    parse,
    render,
    validate,
)


def native_config(*, vlan="100", vni="10100", vrf=None):
    data = {
        "VLAN": {"Vlan100": {"vlanid": "100"}},
        "VXLAN_TUNNEL": {
            "vtep1": {"src_ip": "192.0.2.1", "dst_ip": "192.0.2.2", "ttl_mode": "pipe"}
        },
        "VXLAN_TUNNEL_MAP": {"vtep1|map_10100_Vlan100": {"vlan": vlan, "vni": vni}},
        "VXLAN_EVPN_NVO": {"nvo1": {"source_vtep": "vtep1"}},
    }
    if vrf is not None:
        data["VRF"] = {vrf: {"vni": vni}}
        data["VLAN_INTERFACE"] = {"Vlan100": {"vrf_name": vrf}}
    return json.dumps(data)


def test_round_trip_l2_and_current_documented_vrf_vlan_shape():
    native = native_config(vrf="VrfBlue")
    parsed = parse(native)
    assert parsed.tunnels == (VxlanTunnel("vtep1", "192.0.2.1", "192.0.2.2", "pipe"),)
    assert parsed.vlan_vni == (VlanVniMap("vtep1", "map_10100_Vlan100", "100", 10100),)
    assert parsed.nvos == (EvpnNvo("nvo1", "vtep1"),)
    assert parsed.vrf_vni == (VrfVni("VrfBlue", 10100),)
    assert parsed.vlan_vrf == (VlanVrf("Vlan100", "VrfBlue"),)
    assert parse(json.dumps(render(parsed))) == parsed


def test_pinned_model_vlan_name_variant_and_dual_tunnel_rendering():
    data = {
        "VXLAN_TUNNEL": {
            "vtep1": {"src_ip": "192.0.2.1"},
            "vtep2": {"src_ip": "2001:db8::1", "dst_ip": "2001:db8::2", "ttl_mode": "uniform"},
        },
        "VXLAN_TUNNEL_MAP": {
            "vtep1|map_10100_Vlan100": {"vlan": "Vlan100", "vni": "10100"},
            "vtep2|map_10200_Vlan200": {"vlan": "Vlan200", "vni": "10200"},
        },
        "VXLAN_EVPN_NVO": {"nvo1": {"source_vtep": "vtep1"}},
        "VLAN": {"Vlan100": {"vlanid": "100"}, "Vlan200": {"vlanid": "200"}},
    }
    parsed = parse(json.dumps(data))
    result = render(parsed)
    assert result["VXLAN_TUNNEL_MAP"]["vtep1|map_10100_Vlan100"]["vlan"] == "Vlan100"
    assert result["VXLAN_TUNNEL"]["vtep2"]["src_ip"] == "2001:db8::1"
    assert len(parsed.tunnels) == 2


def test_render_merge_preserves_unrelated_rows_and_fields():
    parsed = parse(native_config(vrf="VrfBlue"))
    existing = {
        "VXLAN_TUNNEL": {"other": {"src_ip": "198.51.100.1"}},
        "VRF": {"VrfBlue": {"fallback": "true"}, "VrfRed": {"vni": "20000"}},
        "VLAN_INTERFACE": {"Vlan100": {"ip_prefix": "10.0.0.1/24"}},
        "UNRELATED": {"keep": {"field": "value"}},
    }
    result = render(parsed, existing)
    assert result["VXLAN_TUNNEL"]["other"]["src_ip"] == "198.51.100.1"
    assert result["VRF"]["VrfBlue"] == {"fallback": "true", "vni": "10100"}
    assert result["VRF"]["VrfRed"]["vni"] == "20000"
    assert result["VLAN_INTERFACE"]["Vlan100"] == {
        "ip_prefix": "10.0.0.1/24",
        "vrf_name": "VrfBlue",
    }
    assert result["UNRELATED"] == existing["UNRELATED"]


@pytest.mark.parametrize("vni", ["1", "16777215"])
def test_24_bit_vni_boundaries_are_valid(vni):
    assert parse(native_config(vni=vni)).vlan_vni[0].vni == int(vni)


@pytest.mark.parametrize("vni", ["0", "16777216", "-1", "1.0", "true", 1.5])
def test_vni_outside_or_outside_integer_domain_is_rejected(vni):
    data = json.loads(native_config())
    data["VXLAN_TUNNEL_MAP"]["vtep1|map_10100_Vlan100"]["vni"] = vni
    with pytest.raises(ConfigError):
        parse(json.dumps(data))


def test_duplicate_json_member_is_rejected():
    duplicate = '{"VXLAN_TUNNEL":{"vtep1":{"src_ip":"192.0.2.1"}},"VXLAN_TUNNEL":{"vtep2":{"src_ip":"192.0.2.2"}}}'
    with pytest.raises(ConfigError):
        parse(duplicate)


@pytest.mark.parametrize(
    "maps",
    [
        (VlanVniMap("vtep1", "map1", "100", 1000), VlanVniMap("vtep1", "map2", "100", 1001)),
        (VlanVniMap("vtep1", "map1", "100", 1000), VlanVniMap("vtep1", "map2", "101", 1000)),
        (VlanVniMap("vtep1", "map1", "100", 1000), VlanVniMap("vtep1", "map1", "101", 1001)),
    ],
)
def test_duplicate_vlan_vni_or_map_key_is_rejected(maps):
    config = SonicVxlanConfig(
        tunnels=(VxlanTunnel("vtep1", "192.0.2.1"),),
        vlan_vni=maps,
        vlan_names=("Vlan100", "Vlan101"),
    )
    with pytest.raises(ConfigError):
        validate(config)


@pytest.mark.parametrize(
    "config",
    [
        SonicVxlanConfig(vlan_vni=(VlanVniMap("missing", "map1", "100", 1000),)),
        SonicVxlanConfig(
            tunnels=(VxlanTunnel("vtep1", "192.0.2.1"),),
            nvos=(EvpnNvo("nvo1", "missing"),),
        ),
        SonicVxlanConfig(
            tunnels=(VxlanTunnel("vtep1", "192.0.2.1"), VxlanTunnel("vtep1", "192.0.2.2")),
        ),
        SonicVxlanConfig(
            tunnels=(VxlanTunnel("vtep1", "192.0.2.1"),),
            vlan_vni=(VlanVniMap("vtep1", "map1", "100", 1000),),
            nvos=(EvpnNvo("nvo1", "vtep1"),),
            vrf_vni=(VrfVni("VrfBlue", 2000),),
            vrf_names=("VrfBlue",),
            vlan_names=("Vlan100",),
        ),
    ],
)
def test_missing_tunnel_nvo_and_vrf_map_references_are_rejected(config):
    with pytest.raises(ConfigError):
        validate(config)


def test_l3_vni_requires_matching_vlan_and_vrf_interface():
    data = json.loads(native_config(vrf="VrfBlue"))
    data["VLAN_INTERFACE"]["Vlan100"]["vrf_name"] = "VrfRed"
    with pytest.raises(ConfigError):
        parse(json.dumps(data))


def test_map_requires_vlan_row_in_vlan_table():
    data = json.loads(native_config())
    data["VLAN"] = {}
    with pytest.raises(ConfigError):
        parse(json.dumps(data))


def test_typed_validation_rejects_invalid_collection_shape():
    with pytest.raises(ConfigError):
        validate(SonicVxlanConfig(vlan_names=["Vlan100"]))


def test_path_index_accepts_rendered_native_tables():
    result = validate_paths(native_config(vrf="VrfBlue"))
    assert result.unverified_tables == 0
    assert result.unverified_fields == 0


def test_candidate_translate_and_parse_round_trip_sonic_overlay():
    candidate = {
        ROOT: {
            "interfaces": {
                "interface": [{"name": "Vlan100", "config": {"name": "Vlan100", "vrf": "VrfBlue"}}]
            },
            "vlans": {"vlan": [{"vlan-id": 100, "config": {"vlan-id": 100}}]},
            "network-instances": {
                "network-instance": [
                    {"name": "VrfBlue", "config": {"name": "VrfBlue", "vni": 10100}}
                ]
            },
            "overlays": {
                "vxlan": {
                    "tunnel": [{"name": "vtep1", "source-ip": "192.0.2.1"}],
                    "vlan-vni": [
                        {
                            "tunnel": "vtep1",
                            "map-name": "map_10100_Vlan100",
                            "vlan": 100,
                            "vni": 10100,
                        }
                    ],
                    "nvo": [{"name": "nvo1", "source-vtep": "vtep1"}],
                }
            },
        }
    }
    native = translate("sonic", candidate)
    assert '"VXLAN_TUNNEL"' in native
    assert '"VXLAN_TUNNEL_MAP"' in native
    assert '"VXLAN_EVPN_NVO"' in native
    assert parse_candidate("sonic", native) == candidate


def test_vxlan_overlay_and_vrf_vni_fail_closed_on_other_platforms():
    candidate = {
        ROOT: {
            "network-instances": {
                "network-instance": [
                    {"name": "VrfBlue", "config": {"name": "VrfBlue", "vni": 10100}}
                ]
            }
        }
    }
    with pytest.raises(ConfigError):
        translate("eos", candidate)


def test_standalone_vrf_vni_remains_sonic_only():
    candidate = {
        ROOT: {
            "network-instances": {
                "network-instance": [
                    {"name": "VrfBlue", "config": {"name": "VrfBlue", "vni": 10100}}
                ]
            }
        }
    }
    native = translate("sonic", candidate)
    assert '"VRF"' in native and '"vni": "10100"' in native
    assert parse_candidate("sonic", native) == candidate


def test_unrelated_sonic_vlan_native_does_not_create_empty_overlay():
    candidate = parse_candidate("sonic", '{"VLAN":{"Vlan100":{"vlanid":"100"}}}')
    assert "overlays" not in candidate[ROOT]


@pytest.mark.parametrize("vrf", [None, "0"])
@pytest.mark.parametrize("use_map", [False, True])
@pytest.mark.parametrize("use_nvo", [False, True])
def test_shared_sonic_renderer_does_not_create_unrequested_tables(vrf, use_map, use_nvo):
    db = json.loads(native_config(vlan="Vlan100"))
    if not use_map:
        del db["VXLAN_TUNNEL_MAP"], db["VLAN"]
    if not use_nvo:
        del db["VXLAN_EVPN_NVO"]
    if vrf is not None:
        db["VRF"] = {"VrfGreen": {"vni": vrf}}
    candidate = parse_candidate("sonic", json.dumps(db))
    assert all(candidate[ROOT]["overlays"]["vxlan"].values())
    assert json.loads(translate("sonic", candidate)) == db
    with pytest.raises(ConfigError):
        translate("eos", candidate)


@pytest.mark.parametrize("vlan", ["100", "Vlan100"])
def test_candidate_retains_native_vlan_encoding_and_numeric_vlan_id(vlan):
    native = native_config(vlan=vlan)
    model = parse_candidate("sonic", native)
    row = model[ROOT]["overlays"]["vxlan"]["vlan-vni"][0]
    assert row["vlan"] == 100
    assert row.get("vlan-encoding") == ("numeric-string" if vlan == "100" else None)
    output = json.loads(translate("sonic", model))
    assert output == json.loads(native)


def test_map_encoding_is_local_to_each_mapping():
    db = json.loads(native_config(vlan="100"))
    db["VLAN"]["Vlan200"] = {"vlanid": "200"}
    db["VXLAN_TUNNEL_MAP"]["vtep1|map_10200_Vlan200"] = {"vni": "10200", "vlan": "Vlan200"}
    candidate = parse_candidate("sonic", json.dumps(db))
    rows = candidate[ROOT]["overlays"]["vxlan"]["vlan-vni"]
    assert {r["vlan"]: r.get("vlan-encoding") for r in rows} == {100: "numeric-string", 200: None}
    assert json.loads(translate("sonic", candidate)) == db


@pytest.mark.parametrize("encoding", [None, True, 100, {}, "numeric", "Vlan", ""])
def test_unknown_map_encodings_cannot_change_native_output(encoding):
    candidate = parse_candidate("sonic", native_config())
    candidate[ROOT]["overlays"]["vxlan"]["vlan-vni"][0]["vlan-encoding"] = encoding
    with pytest.raises(ConfigError):
        translate("sonic", candidate)
