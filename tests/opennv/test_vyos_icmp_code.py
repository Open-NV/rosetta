import pytest

from opennv_rosetta.filter_native import FilterNative, render
from opennv_rosetta.model import ConfigError


def _vyos(*selectors):
    native = FilterNative()
    commands = [
        "set firewall ipv6 name ICMP6 rule 10 protocol icmpv6",
        *[f"set firewall ipv6 name ICMP6 rule 10 {selector}" for selector in selectors],
        "set firewall ipv6 name ICMP6 rule 10 action accept",
    ]
    return native, commands


def test_vyos_numeric_type_and_code_parse_render_round_trip():
    native, commands = _vyos("icmpv6 type 1", "icmpv6 code 4")
    for command in commands:
        assert native.vyos(command), command
    filters = native.data()
    matches = {
        item["kind"]: item["value"] for item in filters["access-list"][0]["rule"][0]["match"]
    }
    assert matches == {"protocol": "icmpv6", "icmpv6-type": "1", "icmpv6-code": "4"}
    rendered = render("vyos", filters)
    assert "set firewall ipv6 name ICMP6 rule 10 icmpv6 type 1" in rendered
    assert "set firewall ipv6 name ICMP6 rule 10 icmpv6 code 4" in rendered
    assert _vyos_from_render(rendered) == filters


def _vyos_from_render(lines):
    native = FilterNative()
    for line in lines:
        assert native.vyos(line), line
    return native.data()


@pytest.mark.parametrize(
    "selectors",
    [
        ("icmpv6 code 4",),
        ("icmpv6 type-name destination-unreachable", "icmpv6 code 4"),
    ],
    ids=("code-only", "named-type-with-code"),
)
def test_vyos_rejects_code_without_one_numeric_type(selectors):
    native, commands = _vyos(*selectors)
    for command in commands:
        assert native.vyos(command), command
    with pytest.raises(ConfigError):
        native.data()


def test_vyos_rejects_duplicate_code_selector():
    native, commands = _vyos("icmpv6 type 1", "icmpv6 code 4", "icmpv6 code 4")
    assert all(native.vyos(command) for command in commands[:3])
    assert not native.vyos(commands[3])


@pytest.mark.parametrize("code", ("-1", "256", "01", "x"))
def test_vyos_rejects_invalid_code_values(code):
    native, commands = _vyos("icmpv6 type 1", f"icmpv6 code {code}")
    for command in commands[:-1]:
        assert native.vyos(command) is ("icmpv6 code" not in command), command


def test_vyos_rejects_ipv4_icmpv6_code():
    native = FilterNative()
    assert not native.vyos("set firewall ipv4 name ICMP4 rule 10 icmpv6 code 4")


def test_sonic_builtin_icmpv6_code_remains_supported():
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
            "NEXT_HEADER": "58",
            "ICMPV6_TYPE": "1",
            "ICMPV6_CODE": "4",
        },
    )
    assert native.data()["access-list"][0]["rule"][0]["match"][-1] == {
        "kind": "icmpv6-code",
        "value": "4",
    }


@pytest.mark.parametrize(
    "before,after",
    [
        ("type 2", "type-name packet-too-big"),
        ("code 0", "type-name packet-too-big"),
        ("code 0", "code 256"),
        ("code 0", "code 00"),
        ("code 0", "code -1"),
    ],
)
def test_public_parse_never_silently_discards_ambiguous_messages(before, after):
    from lab.vyos.commit_review.sanitize import inputs
    from opennv_rosetta import parse
    from opennv_rosetta.openconfig import to_openconfig

    candidate = "\n".join(inputs("icmp_review")) + "\n"
    with pytest.raises(ConfigError):
        to_openconfig(parse("vyos", candidate.replace(before, after)), platform="vyos")
