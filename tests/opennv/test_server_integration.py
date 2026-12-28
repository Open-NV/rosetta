"""Check typed server settings inside larger configurations and CLI add-ons."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import (
    ROOT,
    ConfigError,
    check_device,
    merge,
    parse,
    parse_cli_addon,
    render_cli_addon,
    translate,
)
from opennv_rosetta.model import validate
from opennv_rosetta.references import check_references

FIXTURES = Path(__file__).parents[2] / "fixtures"
GATE = "rpki-cache-reachability-and-origin-policy-review-required"
EDGE = "iosxe_sdwan"


def vector(platform, family):
    rows = json.loads((FIXTURES / "typed" / (platform + ".json")).read_text())
    return next(row for row in rows if row["id"].startswith(family + "-"))


@pytest.mark.parametrize("os", ["iosxe", "iosxr", "nxos", "eos", "vyos"])
def test_rpki_roundtrip_profile_and_review_are_independent(os):
    example = vector(os, "rpki")
    model = parse(os, example["native"])
    assert model == example["expected"]
    check = check_device(os, example["native"], readback=translate(os, model))
    assert check.comparison in {"identical", "equivalent-model"}
    assert GATE in check.candidate.issues and not check.passed_offline_checks
    with pytest.raises(ConfigError):
        translate("ios", model)
    edited = deepcopy(model)
    row = edited[ROOT]["rpki"]["cache"][0]
    row["address"] = "198.51.100.220"
    if os != "eos":
        row["id"] = row["address"]
    with pytest.raises(ConfigError, match="Review changes to rpki"):
        merge(edited, model)
    if os != "vyos":
        del edited[ROOT]["routing"]
        with pytest.raises(ConfigError):
            validate(edited)


def test_existing_bgp_peer_and_evpn_family_share_one_process_with_cache():
    native = (Path(__file__).parents[2] / "lab/c8000v/fabric.cfg").read_text()
    line = " bgp rpki server tcp 192.0.2.90 port 323 refresh 600"
    native = native.replace(" address-family l2vpn evpn", line + "\n address-family l2vpn evpn")
    model = parse("iosxe", native)
    rendered = translate("iosxe", model)
    assert rendered.count("router bgp ") == 1 and rendered.count(line) == 1
    assert parse("iosxe", rendered) == model
    assert {"fabric-underlay-and-forwarding-review-required", GATE} <= set(
        check_device("iosxe", native).candidate.issues
    )
    with pytest.raises(ConfigError):
        parse("iosxe", native.replace(line, " " + line + " extra"))


def test_cache_interface_references_and_ethernet_boundary():
    raw = "router bgp 64512\n rpki server 192.0.2.50\n  transport tcp port 3323\n  bind-source interface Loopback103\n"
    assert [r.code for r in check_references(parse("iosxr", raw))] == ["rpki-source-interface"]
    complete = "interface Loopback103\n ipv4 address 198.51.100.103 255.255.255.255\n!\n" + raw
    assert not check_references(parse("iosxr", complete))
    with pytest.raises(ConfigError):
        parse("iosxr", raw.replace("Loopback103", "Serial0/1"))


def test_cache_management_vrf_is_distinct_from_undeclared_vrf():
    raw = "router bgp 64512\n rpki cache 192.0.2.8\n  vrf PARTNER\n"
    model = parse("nxos", raw)
    assert [r.code for r in check_references(model)] == ["rpki-cache-vrf"]
    assert not check_references(model, implicit_vrfs=("PARTNER",))
    assert not check_references(parse("nxos", raw.replace("PARTNER", "management")))


@pytest.mark.parametrize("os", ["ios", "iosxe", "iosxr", "iosxe_sdwan", "eos", "vyos"])
def test_server_is_distinct_from_relay_and_requires_address_review(os):
    example = vector(os, "dhcpserver")
    model = parse(os, example["native"])
    data = model[ROOT]
    assert ("cisco-dhcp" in data) != ("dhcp-scopes" in data)
    assert "dhcp-relay" not in data
    check = check_device(os, example["native"], readback=translate(os, model))
    assert "dhcp-server-allocation-and-binding-review-required" in check.candidate.issues
    assert not check.passed_offline_checks
    assert check.comparison in {"identical", "equivalent-model"}
    with pytest.raises(ConfigError):
        translate("nxos", model)


def test_two_manager_service_pools_keep_separate_mode_boundaries_and_references():
    first = "ip dhcp pool SERVICE-A\n vrf 25\n network 192.0.2.0 255.255.255.0\n default-router 192.0.2.1\nexit\n"
    second = "ip dhcp pool SERVICE-B\n vrf 26\n network 198.51.100.0 255.255.255.0\nexit\n"
    model = parse_cli_addon(first + second)
    assert render_cli_addon(model) == first + second
    assert [(r.code, r.item) for r in check_references(model)] == [
        ("dhcp-server-vrf", 1),
        ("dhcp-server-vrf", 2),
    ]
    assert not check_references(model, implicit_vrfs=("25", "26"))
    for bad in [
        first.removesuffix("exit\n"),
        first.replace("25\n", "512\n"),
        first.replace("exit\n", "") + second,
    ]:
        with pytest.raises(ConfigError):
            parse_cli_addon(bad)


def test_router_and_server_same_named_vrf_can_be_resolved():
    raw = (
        "vrf definition 25\n address-family ipv4\n exit-address-family\n!\n"
        + vector(EDGE, "dhcpserver")["native"]
    )
    model = parse(EDGE, raw)
    assert not check_references(model)
    assert "dhcp-manager-delivery-review-required" in check_device(EDGE, raw).candidate.issues


def test_research_helper_classification_is_relay_only():
    rows = json.loads((FIXTURES / "research/iosxe.json").read_text())
    raw = next(item for item in rows if item["id"] == "iosxe-dhcp-relay-alternate")
    assert raw["feature"] == "dhcp-relay"
    assert "cisco-dhcp" not in parse("iosxe", raw["native"])[ROOT]


ORIGIN_MAP = "route-map ORIGIN-IN deny 10\n match rpki invalid\nroute-map ORIGIN-IN permit 20\n"


@pytest.mark.parametrize(("neighbor", "afi"), [("192.0.2.2", "ipv4"), ("2001:db8::2", "ipv6")])
def test_nxos_rpki_deny_then_permit_is_inbound_only(neighbor, afi):
    raw = (
        f"router bgp 64512\n neighbor {neighbor}\n  remote-as 64513\n"
        f"  address-family {afi} unicast\n   route-map ORIGIN-IN in\n"
    ) + ORIGIN_MAP
    model = parse("nxos", raw)
    assert model[ROOT]["routing-policy"]["route-map"][0]["statement"] == [
        {"action": "deny", "sequence": 10, "nxos-match-rpki": "invalid"},
        {"action": "permit", "sequence": 20},
    ]
    assert parse("nxos", translate("nxos", model)) == model
    assert not check_references(model)
    assert GATE in check_device("nxos", raw).candidate.issues
    for bad in (
        raw.replace("ORIGIN-IN in\n", "ORIGIN-IN out\n"),
        raw.replace("rpki invalid", "rpki unknown"),
        raw.replace("rpki invalid", "rpki invalid\n match rpki valid"),
        raw.replace(afi + " unicast", "l2vpn evpn"),
    ):
        with pytest.raises(ConfigError):
            parse("nxos", bad)


def test_origin_policy_cannot_be_repurposed_or_silently_changed():
    model = parse("nxos", ORIGIN_MAP)
    for os in ("ios", "iosxe", "iosxe_sdwan", "iosxr", "eos", "vyos", "sonic"):
        with pytest.raises(ConfigError):
            translate(os, model)
    with pytest.raises(ConfigError):
        merge(parse("nxos", ORIGIN_MAP.replace("invalid", "not-found")), model)
    with pytest.raises(ConfigError):
        parse("nxos", ORIGIN_MAP + "interface Ethernet1/1\n ip policy route-map ORIGIN-IN\n")


@pytest.mark.parametrize("start,stop", [("0", "90"), ("100", "255"), ("1", "10")])
def test_eos_pool_cannot_offer_network_broadcast_or_router(start, stop):
    raw = (
        "dhcp server\n   subnet 192.0.2.0/24\n"
        f"      range 192.0.2.{start} 192.0.2.{stop}\n"
        "      default-gateway 192.0.2.1\n"
    )
    with pytest.raises(ConfigError):
        parse("eos", raw)


@pytest.mark.parametrize(
    "suffix",
    [
        "   subnet 192.0.2.0/24\n      name DUPLICATE",
        "      lease time ipv4 1 days 24 hours 0 minutes",
        "      lease time ipv4 1 days 0 hours 60 minutes",
        "      lease time ipv4 0 days 0 hours 0 minutes",
    ],
)
def test_subnet_header_and_lease_cannot_be_normalized_into_other_values(suffix):
    with pytest.raises(ConfigError):
        parse("eos", vector("eos", "dhcpserver")["native"] + suffix + "\n")


def test_vyos_dhcp_preserves_option_order_and_unsigned_lease_bounds():
    model = deepcopy(vector("vyos", "dhcpserver")["expected"])
    subnet = model[ROOT]["dhcp-scopes"]["shared-network"][0]["subnet"][0]
    for lease in (0, 1, 59, 3600, 2**32 - 1):
        subnet["lease"] = lease
        assert parse("vyos", translate("vyos", model)) == model
    for invalid in (-1, True, 2**32):
        subnet["lease"] = invalid
        with pytest.raises(ConfigError):
            translate("vyos", model)
    del subnet["lease"]
    subnet["option"][0]["position"] = 7
    with pytest.raises(ConfigError):
        translate("vyos", model)


def test_dhcp_service_vpns_can_reuse_prefixes_only_in_isolated_contexts():
    native = "".join(
        f"ip dhcp pool EDGE-{vpn}\n vrf {vpn}\n network 192.0.2.0 255.255.255.0\n default-router 192.0.2.1\nexit\n"
        for vpn in ("25", "26")
    )
    model = parse_cli_addon(native)
    assert render_cli_addon(model) == native
    with pytest.raises(ConfigError):
        parse_cli_addon(native.replace("vrf 26", "vrf 25"))


def test_xr_overlapping_ranges_require_distinct_vrfs_and_unambiguous_references():
    raw = (
        "pool vrf RED ipv4 RED-POOL\n network 192.0.2.0/24 default-router 192.0.2.1\n!\n"
        "pool vrf BLUE ipv4 BLUE-POOL\n network 192.0.2.0/24 default-router 192.0.2.1\n!\n"
        "dhcp ipv4\n profile RED-SERVICE server\n  pool RED-POOL\n !\n"
        " profile BLUE-SERVICE server\n  pool BLUE-POOL\n"
    )
    model = parse("iosxr", raw)
    assert parse("iosxr", translate("iosxr", model)) == model
    for changed in (
        raw.replace("vrf BLUE", "vrf RED"),
        raw.replace("BLUE-POOL", "RED-POOL"),
        raw.replace("default-router 192.0.2.1", "default-router 192.0.3.1"),
    ):
        with pytest.raises(ConfigError):
            parse("iosxr", changed)


@pytest.mark.parametrize("os", ["ios", "iosxe", "iosxe_sdwan", "iosxr", "eos", "vyos"])
def test_pool_router_must_be_a_client_subnet_host(os):
    if os == "eos":
        body = "dhcp server\n   subnet 192.0.2.0/24\n      range 192.0.2.55 192.0.2.75\n      default-gateway ROUTER\n"
    elif os == "vyos":
        root = "set service dhcp-server shared-network-name LAB subnet 192.0.2.0/24 "
        body = "".join(
            root + line + "\n"
            for line in [
                "subnet-id 31",
                "range 0 start 192.0.2.55",
                "range 0 stop 192.0.2.75",
                "option default-router ROUTER",
            ]
        )
    elif os == "iosxr":
        body = "pool vrf default ipv4 POOL\n network 192.0.2.0/24\n!\ndhcp ipv4\n profile SERVE server\n  default-router ROUTER\n  pool POOL\n"
    else:
        vrf = " vrf 25\n" if os == EDGE else ""
        body = (
            "ip dhcp pool SCOPE\n"
            + vrf
            + " network 192.0.2.0 255.255.255.0\n default-router ROUTER\n"
        )
    assert parse(os, body.replace("ROUTER", "192.0.2.1"))
    for address in ["192.0.2.0", "192.0.2.255", "203.0.113.1"]:
        with pytest.raises(ConfigError):
            parse(os, body.replace("ROUTER", address))


@pytest.mark.parametrize("os", ["ios", "iosxe", "iosxe_sdwan", "iosxr"])
def test_overlong_dhcp_numeric_fields_are_config_errors(os):
    value = "9" * 5000
    if os == "iosxr":
        raw = (
            "pool vrf default ipv4 RED\n network 192.0.2.0/24\n!\ndhcp ipv4\n profile SC server\n  pool RED\n  lease "
            + value
            + " 0 0\n"
        )
    else:
        field = "redundancy " + value if os == EDGE else "lease " + value + " 0"
        raw = (
            "ip dhcp pool A\n"
            + (" vrf 25\n" if os == EDGE else "")
            + " network 192.0.2.0/24\n "
            + field
            + "\n"
        )
    with pytest.raises(ConfigError):
        parse(os, raw)


@pytest.mark.parametrize("os", ["iosxe", "iosxr", "nxos", "eos", "vyos"])
def test_rpki_cache_cannot_be_a_limited_broadcast(os):
    raw = vector(os, "rpki")["native"]
    address = vector(os, "rpki")["expected"][ROOT]["rpki"]["cache"][0]["address"]
    with pytest.raises(ConfigError):
        parse(os, raw.replace(address, "255.255.255.255"))


def test_missing_vyos_subnet_id_preserves_legacy_input_for_explicit_review():
    native = (Path(__file__).parents[2] / "lab/vyos/dhcp-rpki/candidate.set").read_text()
    old = "\n".join(line for line in native.splitlines() if "subnet-id" not in line)
    issue = "dhcp-subnet-id-review-required"
    assert issue in check_device("vyos", old).candidate.issues
    assert issue not in check_device("vyos", native).candidate.issues


@pytest.mark.parametrize("process", ["rip", "eigrp"])
def test_nxos_origin_validation_map_cannot_select_static_redistribution(process):
    raw = (
        f"router {process} LAB\n address-family ipv4 unicast\n"
        "  redistribute static route-map ORIGIN-IN\n"
    )
    parse("nxos", raw)
    with pytest.raises(ConfigError, match="inbound NX-OS unicast"):
        parse("nxos", ORIGIN_MAP + raw)


@pytest.mark.parametrize(
    "line, expected",
    [
        ("", "dhcp-serving-interface"),
        ("set interfaces ethernet eth0 address 192.0.2.1/25", "dhcp-serving-interface"),
        ("set interfaces ethernet eth0 address 192.0.2.1/24", None),
        ("set interfaces ethernet eth0 address 192.0.2.150/24", "dhcp-interface-address-conflict"),
        ("set interfaces ethernet eth0 address 192.0.2.100/24", "dhcp-interface-address-conflict"),
        (
            "set interfaces bridge br192 address 192.0.2.1/24\nset interfaces bridge br192 member interface eth0",
            None,
        ),
        ("set interfaces ethernet eth0 address 2001:db8::1/64", "dhcp-serving-interface"),
    ],
)
def test_vyos_scope_checks_usable_local_binding_and_pool_conflict(line, expected):
    candidate = (Path(__file__).parents[2] / "lab/vyos/dhcp-rpki/candidate.set").read_text()
    native = line + "\n" + candidate.split("\n", 1)[1]
    codes = {r.code for r in check_references(parse("vyos", native)) if r.code.startswith("dhcp-")}
    assert codes == ({expected} if expected else set())
    if expected == "dhcp-interface-address-conflict":
        address = line.split()[-1].split("/")[0]
        native += f"set service dhcp-server shared-network-name LAB-DHCP subnet 192.0.2.0/24 exclude {address}\n"
        assert not check_references(parse("vyos", native))
