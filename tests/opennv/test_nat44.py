"""NAT44 examples, classification, policy boundaries and failure conditions."""

import csv
import json
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, ROOT, ConfigError, merge, parse, translate
from opennv_rosetta.references import check_references
from opennv_rosetta.vyos_paths import require_valid

BASE = Path(__file__).parents[2]
with (BASE / "inventory/research-map.psv").open() as stream:
    IDS = {row[0] for row in csv.reader(stream, delimiter="|") if row[1] == "NAT44"}
CASES = [
    (p, case)
    for p in PLATFORMS
    for case in json.loads((BASE / f"fixtures/research/{p}.json").read_text())
    if case["id"] in IDS
]


@pytest.mark.parametrize("profile,case", CASES, ids=[c["id"] for _, c in CASES])
def test_nat44_roundtrip_keeps_the_profile(profile, case):
    native = case["native"]
    model = parse(profile, native)
    assert model == merge(model, model)
    rendered = translate(profile, model)
    assert parse(profile, rendered) == model
    if profile == "sonic":
        assert json.loads(rendered) == json.loads(native)
    if profile == "vyos":
        require_valid(rendered)
    for target in set(PLATFORMS) - {profile}:
        with pytest.raises(ConfigError):
            translate(target, model)


def test_nat44_has_cases_for_all_profiles():
    assert {p for p, _ in CASES} == set(PLATFORMS)
    assert len(IDS) == len(CASES)


@pytest.mark.parametrize("case_id", ["sonic-nat-lifetime", "sonic-nat-static-destination"])
def test_verified_database_replay(case_id):
    proof = json.loads(
        (BASE / f"fixtures/captures/sonic/campaigns/sonic-services-37/{case_id}.json").read_text()
    )
    assert proof["status"] == "passed"
    expected = parse("sonic", json.dumps(proof["expected_config"]))
    observed = parse("sonic", json.dumps(proof["sanitized_readback_config"]))
    assert observed == expected
    assert json.loads(translate("sonic", observed)) == proof["expected_config"]


@pytest.mark.parametrize(
    ("platform", "source"),
    [
        ("ios", "ip nat inside source static tcp 192.0.2.1 0 198.51.100.1 65535"),
        ("ios", "ip nat inside source static tcp 192.0.2.1 443 198.51.100.1 65536"),
        ("ios", "ip nat inside source static 192.0.2.1 2001:db8::1"),
        (
            "ios",
            "ip nat inside source static 192.0.2.1 198.51.100.1\nip nat inside source static 192.0.2.2 198.51.100.1",
        ),
        ("iosxe", "ip nat pool LAB 192.0.2.10 192.0.2.9 prefix-length 24"),
        ("iosxe", "ip nat pool LAB 192.0.2.10 192.0.2.99 prefix-length 27"),
        ("iosxe", "ip nat pool LAB 192.0.2.10 192.0.2.19 netmask 0.0.0.255"),
        ("iosxe", "ip nat inside source list LAB interface Loopback0"),
        ("iosxe_sdwan", "ip nat inside source list LAB pool POOL overload"),
        ("iosxe_sdwan", "ip nat inside source static 192.0.2.10 198.51.100.10"),
        ("nxos", "interface Ethernet1/1\n ip nat inside\n ip nat outside"),
        ("nxos", "ip nat inside source list LAB pool P overload"),
        ("nxos", "ip nat inside source static 192.0.2.10 198.51.100.10 extra"),
        ("iosxr", "service cgn LAB\n service-type nat44 NAT"),
        (
            "iosxr",
            "service cgn LAB\n service-type nat44 NAT\n  inside-vrf A\n   map outside-vrf B address-pool 198.51.100.100/24",
        ),
        ("eos", "ip nat profile LAB"),
        (
            "eos",
            "ip nat profile LAB\n ip nat source dynamic access-list A overload\n ip nat source dynamic access-list B overload",
        ),
        ("vyos", "set nat source rule 1 source address 192.0.2.0/24"),
        (
            "vyos",
            "set nat destination rule 1 inbound-interface name eth0\nset nat destination rule 1 translation address masquerade",
        ),
        (
            "vyos",
            "set nat source rule 1 outbound-interface name eth0\nset nat source rule 1 translation address 192.0.2.2-192.0.2.1",
        ),
        (
            "vyos",
            "set nat destination rule 1 inbound-interface name eth0\nset nat destination rule 1 translation address 192.0.2.9\nset nat destination rule 1 destination port 80",
        ),
        ("sonic", '{"NAT_GLOBAL":{"Values":{"nat_udp_timeout":"119"}}}'),
        ("sonic", '{"NAT_GLOBAL":{"Values":{"nat_tcp_timeout":"432001"}}}'),
        ("sonic", '{"NAT_GLOBAL":{"Values":{"nat_timeout":300}}}'),
        ("sonic", '{"STATIC_NAT":{"192.0.2.15":{"local_ip":"192.0.2.20","unknown":"x"}}}'),
        ("sonic", '{"STATIC_NAPT":{"198.51.100.15|TCP|80":{"local_ip":"192.0.2.15"}}}'),
        (
            "sonic",
            '{"STATIC_NAPT":{"198.51.100.15|ICMP|80":{"local_ip":"192.0.2.15","local_port":"80"}}}',
        ),
        ("sonic", '{"NAT_POOL":{"LAB":{"nat_ip":"192.0.2.1","nat_port":"6000-5999"}}}'),
        ("sonic", '{"NAT_BINDINGS":{"LAB":{"nat_pool":"A","twice_nat_id":"10000"}}}'),
    ],
)
def test_reject_partial_or_nonrepresentable_data(platform, source):
    with pytest.raises(ConfigError):
        parse(platform, source)


def test_nat_pool_and_acl_dependencies():
    source = "ip nat inside source list LAB pool EDGE overload\n"
    model = parse("iosxe", source)
    assert {issue.code for issue in check_references(model)} == {
        "nat-access-list",
        "nat-address-pool",
    }
    full = parse(
        "iosxe",
        "ip access-list standard LAB\n permit 192.0.2.0 0.0.0.255\n!\nip nat pool EDGE 198.51.100.1 198.51.100.10 prefix-length 24\n"
        + source,
    )
    assert not check_references(full)


def test_cannot_edit_or_retarget_stored_cgn_and_nat_rules():
    base = "ip nat inside source static 192.0.2.5 198.51.100.5"
    model = parse("iosxe", base)
    with pytest.raises(ConfigError):
        merge(parse("iosxe", base.replace("100.5", "100.6")), model)
    model[ROOT]["nat44"]["static-mapping"][0]["direction"] = "dnat"
    with pytest.raises(ConfigError):
        translate("iosxe", model)


def test_mixed_sonic_tables_do_not_clobber_nat_or_aaa():
    obj = {
        "DEVICE_METADATA": {"localhost": {"hostname": "lab"}},
        "RADIUS_SERVER": {"192.0.2.2": {"auth_port": "1812"}},
        "NAT_GLOBAL": {"Values": {"admin_mode": "disabled"}},
    }
    model = parse("sonic", json.dumps(obj))
    assert json.loads(translate("sonic", model)) == obj


@pytest.mark.parametrize("reverse", [False, True])
def test_sonic_rejects_whole_address_and_port_overlap_in_both_orders(reverse):
    pairs = [
        ("STATIC_NAT", {"198.51.100.25": {"local_ip": "192.0.2.25"}}),
        (
            "STATIC_NAPT",
            {"198.51.100.25|TCP|8443": {"local_ip": "192.0.2.26", "local_port": "443"}},
        ),
    ]
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(dict(pairs[::-1] if reverse else pairs)))


@pytest.mark.parametrize(
    "directions",
    [("snat",), ("dnat",), ("snat", "snat"), ("dnat", "dnat"), ("snat", "dnat", "snat")],
)
def test_sonic_incomplete_or_conflicting_twice_nat_groups(directions):
    rows = {
        f"198.51.100.{i}": {"local_ip": f"192.0.2.{i}", "twice_nat_id": "8", "nat_type": d}
        for i, d in enumerate(directions, 1)
    }
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"STATIC_NAT": rows}))


@pytest.mark.parametrize(
    "port,conflict",
    [("999", False), ("1000", True), ("1500", True), ("2000", True), ("2001", False), (None, True)],
)
def test_sonic_pool_overlap_uses_inclusive_address_and_port_bounds(port, conflict):
    tables = {"NAT_POOL": {"LAB": {"nat_ip": "198.51.100.4-198.51.100.8", "nat_port": "1000-2000"}}}
    if port:
        tables["STATIC_NAPT"] = {
            f"198.51.100.8|UDP|{port}": {"local_ip": "192.0.2.9", "local_port": "53"}
        }
    else:
        tables["STATIC_NAT"] = {"198.51.100.4": {"local_ip": "192.0.2.1"}}
    if conflict:
        with pytest.raises(ConfigError):
            parse("sonic", json.dumps(tables))
    else:
        assert json.loads(translate("sonic", parse("sonic", json.dumps(tables)))) == tables


@pytest.mark.parametrize(
    "options", [{"nat_type": "dnat"}, {"twice_nat_id": "11"}, {"access_list": "SELECT"}]
)
def test_sonic_unqualified_binding_variants_are_refused(options):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"NAT_BINDINGS": {"GUEST": {"nat_pool": "TEST", **options}}}))


def test_sonic_static_pair_allows_omitted_default_without_inventing_it():
    tables = {
        "STATIC_NAPT": {
            "198.51.100.2|TCP|4443": {
                "local_ip": "192.0.2.2",
                "local_port": "443",
                "twice_nat_id": "5",
            },
            "198.51.100.3|TCP|4444": {
                "local_ip": "192.0.2.3",
                "local_port": "444",
                "nat_type": "snat",
                "twice_nat_id": "5",
            },
        }
    }
    data = parse("sonic", json.dumps(tables))
    assert json.loads(translate("sonic", data)) == tables
    data[ROOT]["nat44"]["static-mapping"][1]["protocol"] = "udp"
    with pytest.raises(ConfigError):
        translate("sonic", data)
