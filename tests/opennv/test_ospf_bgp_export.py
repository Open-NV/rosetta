"""OSPF-to-BGP export uses a route map on autonomous XE and a policy on XR."""

from copy import deepcopy

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.references import check_references

POLICY = (
    "ip prefix-list LAB-REDIST seq 10 permit 192.0.2.0/24\n"
    "route-map LAB-REDIST permit 10\n"
    " match ip address prefix-list LAB-REDIST\n"
)
OSPF = "router ospf 120\n router-id 192.0.2.120\n"
BGP = "router bgp 64512\n address-family ipv4 unicast\n"


def native(*, source="redistribute ospf 120 route-map LAB-REDIST", family="ipv4 unicast"):
    return POLICY + OSPF + f"router bgp 64512\n address-family {family}\n  {source}\n"


def test_filtered_ospf_bgp_redistribution_roundtrips_as_typed_af_source():
    text = native()
    model = parse("iosxe", text)
    family = model[ROOT]["routing"]["bgp"]["afi-safi"][0]
    assert family == {
        "name": "ipv4-unicast",
        "profile": "iosxe",
        "redistribute-ospf": [{"process-id": 120, "route-map": "LAB-REDIST"}],
    }
    assert not check_references(model)
    rendered = translate("iosxe", model)
    assert "redistribute ospf 120 route-map LAB-REDIST" in rendered
    assert parse("iosxe", rendered) == model
    check = check_device("iosxe", text)
    assert "redistribution-route-export-review-required" in check.candidate.issues
    assert "unfiltered-redistribution-review-required" not in check.candidate.issues
    assert not check.passed_offline_checks


def test_unfiltered_export_is_typed_but_keeps_both_review_gates():
    text = native(source="redistribute ospf 120")
    model = parse("iosxe", text)
    assert model[ROOT]["routing"]["bgp"]["afi-safi"][0]["redistribute-ospf"] == [
        {"process-id": 120}
    ]
    check = check_device("iosxe", text)
    assert {
        "redistribution-route-export-review-required",
        "unfiltered-redistribution-review-required",
    } <= set(check.candidate.issues)
    assert parse("iosxe", translate("iosxe", model)) == model


def test_vrf_ospf_cannot_feed_the_global_bgp_table():
    text = "vrf definition PARTNER\n rd 64512:120\n" + native().replace(
        "router ospf 120\n", "router ospf 120 vrf PARTNER\n"
    )
    model = parse("iosxe", text)
    assert [item.code for item in check_references(model)] == ["bgp-ospf-redistribution-process"]
    assert not check_device("iosxe", text).passed_offline_checks


def test_source_and_route_map_references_are_checked_independently():
    missing_parent = parse("iosxe", native().replace(OSPF, ""))
    assert [item.code for item in check_references(missing_parent)] == [
        "bgp-ospf-redistribution-process"
    ]
    missing_map = parse("iosxe", native().replace(POLICY, ""))
    assert [item.code for item in check_references(missing_map)] == ["bgp-route-map"]
    both_missing = parse("iosxe", native().replace(POLICY, "").replace(OSPF, ""))
    assert {item.code for item in check_references(both_missing)} == {
        "bgp-ospf-redistribution-process",
        "bgp-route-map",
    }


def test_ipv4_header_forms_are_canonicalized_and_duplicate_sources_rejected():
    explicit = parse("iosxe", native(family="ipv4"))
    canonical = parse("iosxe", native(family="ipv4 unicast"))
    assert explicit == canonical
    line = "  redistribute ospf 120 route-map LAB-REDIST\n"
    with pytest.raises(ConfigError, match="Duplicate OSPF BGP redistribution source"):
        parse("iosxe", native() + line)
    with pytest.raises(ConfigError, match="Duplicate OSPF BGP redistribution source"):
        parse(
            "iosxe",
            POLICY
            + OSPF
            + BGP
            + "  redistribute ospf 120\n  redistribute ospf 120 route-map LAB-REDIST\n",
        )


def test_multiple_ospf_processes_keep_their_distinct_route_maps_and_order():
    text = (
        POLICY
        + OSPF
        + "router ospf 121\n router-id 192.0.2.121\n"
        + BGP
        + "  redistribute ospf 121\n  redistribute ospf 120 route-map LAB-REDIST\n"
    )
    model = parse("iosxe", text)
    family = model[ROOT]["routing"]["bgp"]["afi-safi"][0]
    assert family["redistribute-ospf"] == [
        {"process-id": 121},
        {"process-id": 120, "route-map": "LAB-REDIST"},
    ]
    assert not check_references(model)
    assert parse("iosxe", translate("iosxe", model)) == model


@pytest.mark.parametrize(
    "source",
    [
        "redistribute ospf 0",
        "redistribute ospf 65536",
        "redistribute ospf 0120",
        "redistribute ospf 120 metric 20",
        "redistribute ospf 120 route-map",
        "redistribute ospf 120 route-map LAB route-map OTHER",
        "redistribute ospf 120 route-map LAB-REDIST subnets",
    ],
)
def test_unsupported_or_invalid_ospf_redistribution_forms_remain_errors(source):
    with pytest.raises(ConfigError):
        parse("iosxe", native(source=source))


def test_ipv6_and_non_autonomous_profiles_are_rejected():
    with pytest.raises(ConfigError):
        parse("iosxe", native(family="ipv6 unicast"))
    for profile in ("ios", "iosxe_sdwan", "nxos", "iosxr", "eos", "vyos"):
        with pytest.raises(ConfigError):
            parse(profile, native())


def test_injected_wrong_profile_family_or_duplicate_model_cannot_be_rendered():
    valid = parse("iosxe", native())
    mutations = (
        lambda family: family.update(profile="iosxe_sdwan"),
        lambda family: family.update(name="ipv6-unicast"),
        lambda family: family["redistribute-ospf"].append(
            {"process-id": 120, "route-map": "LAB-REDIST"}
        ),
        lambda family: family["redistribute-ospf"][0].update(process_id=120),
        lambda family: family["redistribute-ospf"][0].update(**{"process-id": True}),
        lambda family: family["redistribute-ospf"][0].update(**{"route-map": "bad name"}),
        lambda family: family["redistribute-ospf"][0].update(**{"route-map": None}),
    )
    for mutate in mutations:
        candidate = deepcopy(valid)
        mutate(candidate[ROOT]["routing"]["bgp"]["afi-safi"][0])
        with pytest.raises(ConfigError):
            translate("iosxe", candidate)
        with pytest.raises(ConfigError):
            translate("ios", candidate)


XR_POLICY = (
    "prefix-set LAB-XR-OSPF-PFX\n"
    " 198.51.100.0/24 le 32\n"
    "end-set\n"
    "route-policy LAB-XR-OSPF-OUT\n"
    " if destination in LAB-XR-OSPF-PFX then\n"
    "  pass\n"
    " else\n"
    "  drop\n"
    " endif\n"
    "end-policy\n"
)
XR_OSPF = "router ospf 12\n"
XR_BGP = "router bgp 64512\n bgp router-id 192.0.2.1\n address-family ipv4 unicast\n"


def iosxr_native(*, source="redistribute ospf 12 route-policy LAB-XR-OSPF-OUT"):
    return XR_POLICY + XR_OSPF + XR_BGP + "  " + source + "\n"


def test_iosxr_ospf_bgp_redistribution_roundtrips_with_scoped_route_policy():
    native = iosxr_native()
    model = parse("iosxr", native)
    family = model[ROOT]["routing"]["bgp"]["afi-safi"][0]
    assert family == {
        "name": "ipv4-unicast",
        "profile": "iosxr",
        "redistribute-ospf": [{"process-id": "12", "route-policy": "LAB-XR-OSPF-OUT"}],
    }
    assert not check_references(model)
    rendered = translate("iosxr", model)
    assert "redistribute ospf 12 route-policy LAB-XR-OSPF-OUT" in rendered
    assert parse("iosxr", rendered) == model
    check = check_device("iosxr", native)
    assert "redistribution-route-export-review-required" in check.candidate.issues
    assert "unfiltered-redistribution-review-required" not in check.candidate.issues
    assert not check.passed_offline_checks


def test_iosxr_unfiltered_bgp_ospf_export_keeps_both_review_gates():
    native = iosxr_native(source="redistribute ospf 12")
    model = parse("iosxr", native)
    assert model[ROOT]["routing"]["bgp"]["afi-safi"][0]["redistribute-ospf"] == [
        {"process-id": "12"}
    ]
    assert {
        "redistribution-route-export-review-required",
        "unfiltered-redistribution-review-required",
    } <= set(check_device("iosxr", native).candidate.issues)
    assert parse("iosxr", translate("iosxr", model)) == model


def test_iosxr_ospf_and_route_policy_references_are_checked_independently():
    missing_process = parse("iosxr", iosxr_native().replace(XR_OSPF, ""))
    assert [item.code for item in check_references(missing_process)] == [
        "bgp-ospf-redistribution-process"
    ]
    missing_policy = parse("iosxr", iosxr_native().replace(XR_POLICY, ""))
    assert [item.code for item in check_references(missing_policy)] == ["bgp-route-policy"]
    both_missing = parse("iosxr", iosxr_native().replace(XR_OSPF, "").replace(XR_POLICY, ""))
    assert {item.code for item in check_references(both_missing)} == {
        "bgp-ospf-redistribution-process",
        "bgp-route-policy",
    }


def test_iosxr_osfp_export_rejects_wrong_policy_type_family_duplicates_and_cross_platform():
    for source in (
        "redistribute ospf LAB-OSPF route-map LAB-XR-OSPF-OUT",
        "redistribute ospf 12 route-policy",
        "redistribute ospf 12 route-policy LAB-XR-OSPF-OUT route-policy OTHER",
    ):
        with pytest.raises(ConfigError):
            parse("iosxr", iosxr_native(source=source))
    duplicate = iosxr_native() + "  redistribute ospf 12\n"
    with pytest.raises(ConfigError, match="Duplicate OSPF BGP redistribution source"):
        parse("iosxr", duplicate)
    with pytest.raises(ConfigError):
        parse(
            "iosxr",
            iosxr_native().replace("address-family ipv4 unicast", "address-family ipv6 unicast"),
        )
    for profile in ("ios", "iosxe", "iosxe_sdwan", "nxos", "eos", "vyos"):
        with pytest.raises(ConfigError):
            parse(profile, iosxr_native())


def test_iosxr_and_iosxe_ospf_sources_cannot_be_cross_rendered_or_mixed():
    xr = parse("iosxr", iosxr_native())
    with pytest.raises(ConfigError):
        translate("iosxe", xr)
    mixed = parse("iosxe", native())
    mixed[ROOT]["routing"]["bgp"]["afi-safi"].extend(xr[ROOT]["routing"]["bgp"]["afi-safi"])
    with pytest.raises(ConfigError):
        translate("iosxe", mixed)


def test_xr_ospf_name_is_not_coerced_to_a_numeric_xe_id():
    native = iosxr_native().replace("ospf 12", "ospf PARTNER-A")
    model = parse("iosxr", native)
    assert not check_references(model)
    assert parse("iosxr", translate("iosxr", model)) == model
    crossed = native.replace("redistribute ospf PARTNER-A", "redistribute ospf PARTNER-B")
    assert [r.code for r in check_references(parse("iosxr", crossed))] == [
        "bgp-ospf-redistribution-process"
    ]
    assert check_device("iosxr", native, readback=crossed).comparison == "different"
