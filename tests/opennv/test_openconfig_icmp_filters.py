import pytest

from opennv_rosetta.filter_native import FilterNative, render
from opennv_rosetta.model import ConfigError
from opennv_rosetta.openconfig_packet_filters import pack, unpack


def _group(platform, **entry_fields):
    entry = {
        "sequence": 10,
        "protocol": "icmpv6",
        "action": "permit",
        "source": {"any": True},
        "destination": {"any": True},
        "icmp-type-number": 2,
    }
    entry.update(entry_fields)
    return [
        {
            "family": "ipv6",
            "name": "ICMP6",
            "type": "extended",
            "platform": platform,
            "access-entry": [entry],
        }
    ]


def _sonic_readback(filters):
    db = {}
    render("sonic", filters, db)
    native = FilterNative()
    for table, rows in db.items():
        for key, fields in rows.items():
            assert native.sonic(table, key, fields)
    return native.data()


def _vyos_readback(filters):
    native = FilterNative()
    for line in render("vyos", filters):
        assert native.vyos(line)
    return native.data()


@pytest.mark.parametrize("code", (None, 0, 7))
def test_sonic_icmpv6_type_and_optional_code_round_trip(code):
    fields = {} if code is None else {"icmp-code": code}
    links = {"Ethernet0": [{"name": "ICMP6", "family": "ipv6", "direction": "in"}]}
    filters = pack(_group("sonic", **fields), links, "sonic")
    rule = _sonic_readback(filters)["access-list"][0]["rule"][0]
    native = {item["kind"]: item["value"] for item in rule["match"]}
    assert native["next-header"] == "58"
    assert native["icmpv6-type"] == "2"
    assert native.get("icmpv6-code") == (None if code is None else str(code))
    groups, _ = unpack(_sonic_readback(filters), "sonic")
    result = groups[0]["access-entry"][0]
    assert result["protocol"] == "icmpv6"
    assert result["icmp-type-number"] == 2
    assert result.get("icmp-code") == code


@pytest.mark.parametrize(
    "type_number,code",
    ((2, None), (1, 0), (1, 7)),
    ids=("omitted-code", "explicit-zero", "explicit-nonzero"),
)
def test_vyos_numeric_icmpv6_type_and_code_round_trip(type_number, code):
    fields = {"icmp-type-number": type_number}
    if code is not None:
        fields["icmp-code"] = code
    filters = pack(_group("vyos", **fields), {}, "vyos")
    native = _vyos_readback(filters)
    lines = render("vyos", filters)
    assert "set firewall ipv6 name ICMP6 rule 10 protocol icmpv6" in lines
    assert f"set firewall ipv6 name ICMP6 rule 10 icmpv6 type {type_number}" in lines
    if code is not None:
        assert f"set firewall ipv6 name ICMP6 rule 10 icmpv6 code {code}" in lines
    groups, links = unpack(native, "vyos")
    assert links == {}
    assert groups[0]["access-entry"][0]["icmp-type-number"] == type_number
    assert groups[0]["access-entry"][0].get("icmp-code") == code


@pytest.mark.parametrize(
    "platform,fields",
    [
        ("vyos", {"icmp-code": -1}),
        ("vyos", {"icmp-code": 256}),
        ("vyos", {"icmp-code": True}),
        ("sonic", {"icmp-type-number": 256}),
        ("sonic", {"icmp-code": -1}),
        ("sonic", {"icmp-type-number": True}),
        ("sonic", {"protocol": "tcp", "icmp-type-number": 2}),
    ],
)
def test_rejects_unrepresentable_icmpv6_selectors(platform, fields):
    links = (
        {"Ethernet0": [{"name": "ICMP6", "family": "ipv6", "direction": "in"}]}
        if platform == "sonic"
        else {}
    )
    with pytest.raises(ConfigError):
        pack(_group(platform, **fields), links, platform)


def test_rejects_native_icmpv6_type_with_non_icmp_next_header():
    native = FilterNative()
    assert native.sonic(
        "ACL_TABLE", "ICMP6", {"type": "L3V6", "stage": "INGRESS", "ports": ["Ethernet0"]}
    )
    assert native.sonic(
        "ACL_RULE",
        "ICMP6|RULE_10",
        {
            "priority": "1",
            "PACKET_ACTION": "FORWARD",
            "NEXT_HEADER": "6",
            "ICMPV6_TYPE": "2",
        },
    )
    with pytest.raises(ConfigError):
        unpack(native.data(), "sonic")


def test_vyos_rejects_existing_acl_bindings():
    links = {"eth0": [{"name": "ICMP6", "family": "ipv6", "direction": "in"}]}
    with pytest.raises(ConfigError):
        pack(_group("vyos", **{"icmp-code": 0}), links, "vyos")
