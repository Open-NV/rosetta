import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate


@pytest.mark.parametrize(
    "rd",
    [
        "1:4294967296",
        "65536:65536",
        "192.0.2.1:65536",
        "4294967296:0",
        "a:1",
        "1:2:3",
        "192.0.2.300:1",
        "1:-2",
        "1:01",
    ],
)
def test_route_distinguisher_width(rd):
    with pytest.raises(ConfigError):
        parse("iosxe", "vrf definition Blue\n rd " + rd)


def test_instances_do_not_collide_on_matching_route_keys():
    command = "ip route vrf {} 198.51.100.0 255.255.255.0 Null0"
    left = parse("iosxe", command.format("Red"))
    right = parse("iosxe", command.format("Blue"))
    result = merge(right, left)
    assert len(result[ROOT]["routing"]["vrf-static-route"]) == 2
    assert parse("iosxe", translate("iosxe", result)) == result
    with pytest.raises(ConfigError):
        translate("eos", result)


def test_iosxe_vrf_route_global_next_hop_lookup_round_trip():
    native = """vrf definition BLUE
 address-family ipv4
 exit-address-family
vrf definition GREEN
 address-family ipv4
 exit-address-family
ip route vrf BLUE 198.51.100.10 255.255.255.255 198.51.100.10 global
ip route vrf BLUE 0.0.0.0 0.0.0.0 198.51.100.10 global
ip route vrf GREEN 198.51.100.10 255.255.255.255 198.51.100.10 global
ip route vrf GREEN 0.0.0.0 0.0.0.0 198.51.100.10 global
"""
    doc = parse("iosxe", native)
    routes = doc[ROOT]["routing"]["vrf-static-route"]
    assert len(routes) == 4 and all(r["global"] is True and r["profile"] == "iosxe" for r in routes)
    assert parse("iosxe", translate("iosxe", doc)) == doc
    with pytest.raises(ConfigError):
        translate("ios", doc)


def test_declaration_scope():
    doc = parse("nxos", "vrf context Lab\n rd 64512:99")
    assert translate("iosxe", doc) == "vrf definition Lab\n rd 64512:99\n!\n"
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", doc)
    with pytest.raises(ConfigError):
        parse("vyos", "set vrf name blue table 1001\nset vrf name red table 1001")


@pytest.mark.parametrize(
    "command",
    [
        "vrf definition BLUE\n exit-address-family",
        "vrf definition BLUE\n address-family ipv4\n address-family ipv4",
        "ip route vrf LAB 192.0.2.1 255.255.255.0 Null0",
        "ip route vrf LAB 192.0.2.0 255.255.255.0 2001:db8::1",
        "ipv6 route vrf LAB 2001:db8::/64 192.0.2.1",
    ],
)
def test_invalid_scoped_commands(command):
    with pytest.raises(ConfigError):
        parse("iosxe", command)


@pytest.mark.parametrize("action", ["reject", "blackhole"])
def test_vyos_discard_routing_is_never_inferred_from_null0(action):
    vyos = parse("vyos", f"set protocols static route 192.0.2.0/24 {action}")
    cli = parse("eos", "ip route 192.0.2.0/24 null0")
    assert cli[ROOT]["routing"]["static-route"][0]["next-hop"] == "Null0"
    for target, doc in (
        ("sonic", cli),
        ("vyos", cli),
        ("eos", vyos),
        ("iosxe", vyos),
        ("sonic", vyos),
    ):
        with pytest.raises(ConfigError):
            translate(target, doc)
    assert translate("iosxe", cli).strip() == "ip route 192.0.2.0 255.255.255.0 Null0"


@pytest.mark.parametrize(
    "platform,native",
    [
        ("vyos", "set protocols static route 192.0.2.0/24 next-hop Null0"),
        ("vyos", "set protocols static route6 192.0.2.0/24 reject"),
        ("sonic", '{"STATIC_ROUTE":{"192.0.2.0/24":{"nexthop":"Null0"}}}'),
        ("ios", "ip route 192.0.2.0 255.255.255.0 discard"),
        ("ios", "ip route 192.0.2.0 255.255.255.0 Null1"),
        ("eos", "ip route 192.0.2.0/24 blackhole"),
    ],
)
def test_reject_ambiguous_discard_spelling(platform, native):
    with pytest.raises(ConfigError):
        parse(platform, native)


@pytest.mark.parametrize(
    "command, field",
    [("ip routing", "ipv4-routing"), ("ipv6 unicast-routing", "ipv6-unicast-routing")],
)
def test_eos_routing_forwards_independently_per_instance(command, field):
    native = f"""vrf instance RED
{command} vrf BLUE
no {command} vrf RED
vrf instance BLUE
{command}
"""
    model = parse("eos", native)
    device = model[ROOT]
    assert device["system"]["config"][field] is True
    rows = device["network-instances"]["network-instance"]
    assert {row["name"]: row["config"][field] for row in rows} == {"BLUE": True, "RED": False}
    assert parse("eos", translate("eos", model)) == model
    for platform in ("sonic", "ios", "iosxe", "nxos", "vyos", "iosxr", "iosxe_sdwan"):
        with pytest.raises(ConfigError):
            translate(platform, model)
    for bad in (f"{command} vrf ABSENT", native + f"{command} vrf RED"):
        with pytest.raises(ConfigError):
            parse("eos", bad)
