from copy import deepcopy

import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate
from opennv_rosetta.device_check import check_device
from opennv_rosetta.render import normalized

PROFILE = "vyos"
NAT64 = """set nat64 source rule 120 source prefix 64:ff9b::/96
set nat64 source rule 120 translation pool 10 address 198.51.100.10
set nat64 source rule 120 translation pool 10 port 8192-16383
set nat64 source rule 120 translation pool 10 protocol tcp
set nat64 source rule 120 translation pool 10 protocol udp
"""
CGNAT = """set nat cgnat pool internal LAB-USERS range 100.64.12.0/24
set nat cgnat pool external LAB-PUBLIC range 203.0.113.32/28 seq 10
set nat cgnat pool external LAB-PUBLIC per-user-limit port 1024
set nat cgnat rule 42 source pool LAB-USERS
set nat cgnat rule 42 translation pool LAB-PUBLIC
set nat cgnat log-allocation
"""
ORIGINAL_INVALID = """set nat64 source rule 120 source prefix 2001:db8:120::/64
set nat64 source rule 120 translation pool LAB-V4 address 198.51.100.10
set nat64 source rule 120 translation pool LAB-V4 protocol tcp
set nat64 source rule 120 translation pool LAB-V4 protocol udp
"""
NAT44 = """set nat source rule 100 outbound-interface name eth0
set nat source rule 100 source address 192.0.2.0/24
set nat source rule 100 translation address masquerade
"""


def roundtrip(native):
    model = parse(PROFILE, native)
    rendered = translate(PROFILE, model)
    assert normalized(parse(PROFILE, rendered)) == normalized(model)
    return model, rendered


def test_corrected_nat64_projection_and_original_invalid_fragment():
    model, rendered = roundtrip(NAT64)
    assert model[ROOT]["vyos-nat"] == {
        "profile": PROFILE,
        "nat64": {
            "nat64-rule": [
                {
                    "number": 120,
                    "source-prefix": "64:ff9b::/96",
                    "nat64-pool": [
                        {
                            "number": 10,
                            "address": "198.51.100.10",
                            "port-range": "8192-16383",
                            "protocol": ["tcp", "udp"],
                        }
                    ],
                }
            ]
        },
    }
    assert rendered == NAT64
    with pytest.raises(ConfigError):
        parse(PROFILE, ORIGINAL_INVALID)


def test_cgnat_explicit_allocations_and_sequence():
    model, rendered = roundtrip(CGNAT)
    data = model[ROOT]["vyos-nat"]["cgnat"]
    assert data == {
        "internal-pool": [{"name": "LAB-USERS", "internal-range": ["100.64.12.0/24"]}],
        "external-pool": [
            {
                "name": "LAB-PUBLIC",
                "external-range": [{"range": "203.0.113.32/28", "sequence": 10}],
                "per-user-port-limit": 1024,
            }
        ],
        "cgnat-rule": [
            {"number": 42, "source-pool": "LAB-USERS", "translation-pool": "LAB-PUBLIC"}
        ],
        "log-allocation": True,
    }
    assert "range 203.0.113.32/28 seq 10" in rendered
    assert "external-port-range" not in rendered
    # Omitted defaults affect capacity validation but are not inserted.
    roundtrip(
        CGNAT.replace(" seq 10", "")
        + "set nat cgnat pool external LAB-PUBLIC external-port-range 1024-65535\n"
    )


def test_nat64_prefix_pools_protocol_mark_and_metadata():
    native = (
        NAT64
        + """set nat64 source rule 120 description 'Lab NAT64'
set nat64 source rule 120 match mark 2147483647
set nat64 source rule 120 translation pool 20 address 198.51.100.10/32
set nat64 source rule 120 translation pool 20 port 8192-16383
set nat64 source rule 120 translation pool 20 protocol icmp
set nat64 source rule 120 translation pool 20 description 'ICMP pool'
set nat64 source rule 120 translation pool 30 address 198.51.100.0/28
set nat64 source rule 120 translation pool 30 port 1
set nat64 source rule 120 translation pool 30 disable
set nat64 source rule 120 disable
"""
    )
    model, rendered = roundtrip(native)
    rule = model[ROOT]["vyos-nat"]["nat64"]["nat64-rule"][0]
    assert rule["disabled"] is True
    assert rule["description"] == "Lab NAT64"
    assert rule["mark"] == 2147483647
    assert rule["nat64-pool"][1]["protocol"] == ["icmp"]
    assert rule["nat64-pool"][2]["disabled"] is True
    assert " port 1\n" in rendered


def test_cgnat_disjoint_port_sharing_and_ordered_ranges():
    native = """set nat cgnat pool internal A range 100.64.0.0/31
set nat cgnat pool internal A range 100.64.0.3-100.64.0.4
set nat cgnat pool external X range 192.0.2.1/32 seq 20
set nat cgnat pool external X range 192.0.2.4-192.0.2.5 seq 10
set nat cgnat pool external X external-port-range 1024-2047
set nat cgnat pool external X per-user-limit port 256
set nat cgnat rule 1 source pool A
set nat cgnat rule 1 translation pool X
set nat cgnat pool internal B range 100.64.1.0/30
set nat cgnat pool external Y range 192.0.2.1/32
set nat cgnat pool external Y external-port-range 2048-3071
set nat cgnat pool external Y per-user-limit port 256
set nat cgnat rule 2 source pool B
set nat cgnat rule 2 translation pool Y
"""
    model, _ = roundtrip(native)
    pools = model[ROOT]["vyos-nat"]["cgnat"]["external-pool"]
    assert pools[0]["external-range"] == [
        {"range": "192.0.2.1/32", "sequence": 20},
        {"range": "192.0.2.4-192.0.2.5", "sequence": 10},
    ]
    with pytest.raises(ConfigError):
        parse(PROFILE, native.replace("2048-3071", "2047-3071"))
    with pytest.raises(ConfigError):
        parse(PROFILE, native.replace("100.64.1.0/30", "100.64.0.0/30"))


def test_nat44_coexists_and_device_checks_review_translation_behavior():
    model, rendered = roundtrip(NAT64 + CGNAT + NAT44)
    assert model[ROOT].keys() == {"nat44", "vyos-nat"}
    assert model == merge(model, model)
    observed = check_device(PROFILE, NAT64 + CGNAT + NAT44, readback=rendered)
    assert observed.candidate.round_trip
    assert observed.comparison == "equivalent-model"
    assert set(observed.candidate.issues) >= {
        "vyos-nat64-prefix-routing-and-kernel-port-review-required",
        "vyos-cgnat-subscriber-allocation-and-logging-review-required",
        "vyos-nat-policy-interaction-review-required",
    }
    assert not observed.passed_offline_checks
    for target in ("iosxe", "iosxe_sdwan", "sonic", "eos"):
        with pytest.raises(ConfigError):
            translate(target, model)


@pytest.mark.parametrize(
    "native",
    [
        NAT64.replace("64:ff9b::/96", "64:ff9b::/64"),
        NAT64.replace("64:ff9b::/96", "2001:db8:0:0:ff00::/96"),
        NAT64.replace("64:ff9b::/96", "192.0.2.0/24"),
        NAT64.replace("pool 10", "pool LAB-V4"),
        NAT64.replace("pool 10", "pool 1000000"),
        NAT64.replace("rule 120", "rule 0"),
        NAT64.replace("rule 120", "rule 1000000"),
        NAT64.replace("198.51.100.10", "2001:db8::10"),
        NAT64.replace("198.51.100.10", "198.51.100.10-198.51.100.11"),
        NAT64.replace("8192-16383", "16383-8192"),
        NAT64.replace("8192-16383", "0"),
        NAT64.replace("8192-16383", "65536"),
        NAT64.replace("set nat64 source rule 120 translation pool 10 port 8192-16383\n", ""),
        NAT64.replace("set nat64 source rule 120 translation pool 10 address 198.51.100.10\n", ""),
        NAT64.replace("protocol tcp", "protocol gre"),
        NAT64 + "set nat64 source rule 120 translation pool 10 protocol tcp\n",
        NAT64 + "set nat64 source rule 120 translation pool 10 address 198.51.100.11\n",
        NAT64 + "set nat64 source rule 120 match mark 0\n",
        NAT64 + NAT64.replace("rule 120", "rule 121"),
        NAT64
        + """set nat64 source rule 120 translation pool 11 address 198.51.100.10/32
set nat64 source rule 120 translation pool 11 port 16000-17000
set nat64 source rule 120 translation pool 11 protocol tcp
""",
        NAT64.replace("set nat64", "delete nat64", 1),
        CGNAT.replace("100.64.12.0/24", "100.64.12.1/24"),
        CGNAT.replace("100.64.12.0/24", "2001:db8::/64"),
        CGNAT.replace("203.0.113.32/28", "203.0.113.2-203.0.113.1"),
        CGNAT.replace("203.0.113.32/28", "203.0.113.32"),
        CGNAT.replace(" seq 10", " seq 0"),
        CGNAT.replace(" seq 10", " seq 1000000"),
        CGNAT.replace("port 1024", "port 0"),
        CGNAT.replace("port 1024", "port 65536"),
        CGNAT.replace("203.0.113.32/28", "203.0.113.32/32"),
        CGNAT.replace("translation pool LAB-PUBLIC", "translation pool UNDECLARED"),
        CGNAT + "set nat cgnat pool internal LAB-USERS range 100.64.12.0/25\n",
        CGNAT + "set nat cgnat pool external LAB-PUBLIC range 203.0.113.33/32\n",
        CGNAT + "set nat cgnat pool external LAB-PUBLIC external-port-range 65535-1024\n",
        CGNAT + "set nat cgnat pool external LAB-PUBLIC external-port-range 1024\n",
        CGNAT
        + "set nat cgnat rule 43 source pool LAB-USERS\nset nat cgnat rule 43 translation pool LAB-PUBLIC\n",
        CGNAT + "set nat cgnat log-allocation\n",
        CGNAT.replace("set nat cgnat", "delete nat cgnat", 1),
    ],
)
def test_invalid_or_unsupported_native_claims(native):
    with pytest.raises(ConfigError):
        parse(PROFILE, native)


@pytest.mark.parametrize("field,value", [("source-prefix", "64:ff9b::/64"), ("mark", 2147483648)])
def test_edited_nat64_rules_must_meet_constraints(field, value):
    model, _ = roundtrip(NAT64)
    update = deepcopy(model)
    update[ROOT]["vyos-nat"]["nat64"]["nat64-rule"][0][field] = value
    with pytest.raises(ConfigError):
        translate(PROFILE, update)


def test_edited_cgnat_pool_capacity_and_merge_are_validated():
    model, _ = roundtrip(CGNAT)
    update = deepcopy(model)
    pool = update[ROOT]["vyos-nat"]["cgnat"]["external-pool"][0]
    pool["per-user-port-limit"] = 2000
    roundtrip(translate(PROFILE, update))
    with pytest.raises(ConfigError):
        merge(update, model)
    pool["per-user-port-limit"] = 65535
    with pytest.raises(ConfigError):
        translate(PROFILE, update)


def test_address_port_sweep_matches_independent_pairwise_checks():
    from itertools import combinations
    from random import Random

    from opennv_rosetta.vyos_nat import _check_allocations

    random = Random(133)
    for _ in range(500):
        ranges = []
        for _ in range(random.randrange(1, 15)):
            address = random.randrange(40)
            port = random.randrange(1, 40)
            ranges.append(
                ((address, address + random.randrange(8)), (port, port + random.randrange(8)))
            )
        overlap = any(
            all(low <= end and start <= high for (low, high), (start, end) in zip(a, b))
            for a, b in combinations(ranges, 2)
        )
        if overlap:
            with pytest.raises(ConfigError):
                _check_allocations(ranges)
        else:
            _check_allocations(ranges)


def test_large_boundary_allocations_preserve_inclusive_address_and_port_ends():
    from opennv_rosetta.vyos_nat import _check_allocations

    # Many disjoint subscriber blocks share a single address. The next
    # address can reuse the entire port range after the first one expires.
    blocks = [((0, 0), (port, port)) for port in range(1, 10001)]
    blocks += [((0, 0), (10001, 65535)), ((1, 2**32 - 1), (1, 65535))]
    _check_allocations(reversed(blocks))
    for duplicate in [((0, 0), (65535, 65535)), ((2**32 - 1, 2**32 - 1), (1, 1))]:
        with pytest.raises(ConfigError):
            _check_allocations([*blocks, duplicate])
