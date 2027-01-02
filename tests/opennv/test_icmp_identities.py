"""Check ICMPv6 type/code identities through the public OpenConfig API."""

from copy import deepcopy

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

ACL = "openconfig-acl:acl"
TYPE = "openconfig-icmpv6-types:"


def _iosxe(*rules):
    body = "\n".join(f" permit icmp any any {rule} sequence {seq}" for seq, rule in rules)
    return f"ipv6 access-list ICMP6\n{body}\n deny ipv6 any any sequence 90\n"


def _entries(data, name="ICMP6"):
    (acl_set,) = (row for row in data[ACL]["acl-sets"]["acl-set"] if row["name"] == name)
    return acl_set["acl-entries"]["acl-entry"]


def _pair(entry):
    config = entry["ipv6"]["icmpv6"]["config"]
    return config["type"].removeprefix(TYPE), config.get("code", "<omitted>").removeprefix(TYPE)


def test_iosxe_numeric_and_common_named_spellings_project_exact_type_code_pairs():
    source = _iosxe(
        (10, "1 4"),
        (20, "nd-ns"),
        (30, "port-unreachable"),
        (40, "3 1"),
    )
    data = to_openconfig(parse("iosxe", source), platform="iosxe")
    entries = _entries(data)
    assert [entry["sequence-id"] for entry in entries[:-1]] == [10, 20, 30, 40]
    assert [entry["ipv6"]["config"]["protocol"] for entry in entries[:-1]] == [58] * 4
    assert [_pair(entry) for entry in entries[:-1]] == [
        ("DESTINATION_UNREACHABLE", "DST_UNREACHABLE_PORT"),
        ("NEIGHBOR_SOLICITATION", "<omitted>"),
        ("DESTINATION_UNREACHABLE", "DST_UNREACHABLE_PORT"),
        ("TIME_EXCEEDED", "TIME_EXCEEDED_FRAGMENT_REASSEMBLY"),
    ]


def test_named_eos_spellings_project_to_the_same_type_code_pairs():
    source = (
        "ipv6 access-list ICMP6\n"
        " 10 permit icmpv6 any any port-unreachable\n"
        " 20 permit icmpv6 any any neighbor-solicitation\n"
        " 90 deny ipv6 any any\n"
        "!\n"
    )
    entries = _entries(to_openconfig(parse("eos", source), platform="eos"))
    assert [_pair(entry) for entry in entries[:-1]] == [
        ("DESTINATION_UNREACHABLE", "DST_UNREACHABLE_PORT"),
        ("NEIGHBOR_SOLICITATION", "<omitted>"),
    ]


def test_iosxe_type_code_pair_round_trips_through_eos_openconfig():
    source_model = parse("iosxe", _iosxe((10, "1 4"), (20, "nd-ns"), (30, "3 1")))
    source = to_openconfig(source_model, platform="iosxe")
    eos = translate("eos", from_openconfig(source, platform="eos"))
    returned = to_openconfig(parse("eos", eos), platform="eos")
    assert returned == source


@pytest.mark.parametrize("rule", ("255", "1 9", "2 1"))
def test_unknown_type_and_invalid_code_combinations_are_rejected(rule):
    with pytest.raises(ConfigError):
        to_openconfig(parse("iosxe", _iosxe((10, rule))), platform="iosxe")


@pytest.mark.parametrize(
    "mutation",
    [
        lambda config: config.update({"type": TYPE + "NOT_A_TYPE"}),
        lambda config: config.update(
            {"type": TYPE + "NEIGHBOR_SOLICITATION", "code": TYPE + "DST_UNREACHABLE_PORT"}
        ),
        lambda config: config.update(
            {"type": TYPE + "TIME_EXCEEDED", "code": TYPE + "PARAM_PROBLEM_ERR_HDR_FIELD"}
        ),
    ],
    ids=("unknown-type", "code-for-wrong-type", "incompatible-type-code"),
)
def test_invalid_openconfig_type_code_pairs_are_rejected(mutation):
    source = to_openconfig(parse("iosxe", _iosxe((10, "1 4"))), platform="iosxe")
    changed = deepcopy(source)
    config = _entries(changed)[0]["ipv6"]["icmpv6"]["config"]
    mutation(config)
    with pytest.raises(ConfigError):
        from_openconfig(changed, platform="iosxe")


def test_managed_iosxe_sdwan_refuses_icmpv6_on_export_and_import():
    raw = _iosxe((10, "nd-ns"))
    source = parse("iosxe_sdwan", raw)
    with pytest.raises(ConfigError):
        to_openconfig(source, platform="iosxe_sdwan")

    data = to_openconfig(parse("iosxe", raw), platform="iosxe")
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="iosxe_sdwan")


def test_all_supported_numeric_selectors_fit_the_bundled_schema_and_return_unchanged():
    limits = {1: 8, 2: 0, 3: 1, 4: 10, **{n: 0 for n in range(128, 138)}, 143: -1}
    selectors = [str(n) for n in limits]
    selectors += [f"{n} {c}" for n, high in limits.items() for c in range(high + 1)]
    source = _iosxe(*enumerate(selectors, 1))
    data = to_openconfig(parse("iosxe", source), platform="iosxe")
    assert len(_entries(data)) == 49
    target = translate("eos", from_openconfig(data, platform="eos"))
    matches = [s.split(" any any ")[1] for s in target.splitlines() if "permit icmpv6 " in s]
    assert matches == selectors
    assert to_openconfig(parse("eos", target), platform="eos") == data
