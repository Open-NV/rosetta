"""Typed offline VyOS BGP AF policy bindings and session safety controls."""

import json
from pathlib import Path

import pytest

from opennv_rosetta.device_check import check_device
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.parsers import parse
from opennv_rosetta.references import check_references
from opennv_rosetta.render import translate
from opennv_rosetta.vyos_bgp_policy import Projection, render, validate
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]


def project(text):
    p = Projection("vyos")
    for statement in inspect("vyos", text).statements:
        p.consume(statement)
    return p.data()


def test_ipv4_ipv6_import_export_policy_roundtrip_and_full_parser_integration():
    source = (
        "set protocols bgp system-as 64512\n"
        "set protocols bgp neighbor 192.0.2.2 remote-as 64513\n"
        "set protocols bgp neighbor 192.0.2.2 address-family ipv4-unicast prefix-list import LAB4-IN\n"
        "set protocols bgp neighbor 192.0.2.2 address-family ipv6-unicast route-map export LAB6-OUT\n"
    )
    data = project(source)
    assert data["neighbor"][0]["vyos-af-policy"] == [
        {"family": "ipv4-unicast", "kind": "prefix-list", "direction": "import", "name": "LAB4-IN"},
        {"family": "ipv6-unicast", "kind": "route-map", "direction": "export", "name": "LAB6-OUT"},
    ]
    assert project("\n".join(render("vyos", data))) == data
    candidate = parse("vyos", source)
    assert "vyos-bgp-policy" in candidate["opennv-rosetta:device"]
    assert parse("vyos", translate("vyos", candidate)) == candidate
    assert (
        "vyos-bgp-policy-peer-policy-and-family-review-required"
        in check_device("vyos", source).candidate.issues
    )


@pytest.mark.parametrize(
    "tail",
    [
        "address-family ipv4-unicast prefix-list import BAD NAME",
        "address-family ipv4-unicast prefix-list bogus LAB",
        "address-family ipv4-multicast prefix-list import LAB",
        "ttl-security hops 0",
        "ttl-security hops 255",
        "graceful-restart disable",
    ],
)
def test_invalid_or_unsupported_neighbor_commands_fail_closed(tail):
    source = "set protocols bgp neighbor 192.0.2.2 " + tail
    with pytest.raises(ConfigError):
        project(source)


def test_ttl_security_and_graceful_restart_keep_values_typed_and_roundtrip():
    source = (
        "set protocols bgp neighbor 192.0.2.3 ttl-security hops 1\n"
        "set protocols bgp neighbor 2001:db8::3 graceful-restart enable\n"
    )
    data = project(source)
    assert data["neighbor"] == [
        {"address": "192.0.2.3", "vyos-af-policy": [], "ttl-security-hops": 1},
        {"address": "2001:db8::3", "vyos-af-policy": [], "graceful-restart": True},
    ]
    assert project("\n".join(render("vyos", data))) == data


def test_closed_world_validation_rejects_duplicate_scope_and_extra_keys():
    data = {
        "profile": "vyos",
        "neighbor": [
            {
                "address": "192.0.2.2",
                "vyos-af-policy": [
                    {
                        "family": "ipv4-unicast",
                        "kind": "route-map",
                        "direction": "import",
                        "name": "IN",
                    },
                    {
                        "family": "ipv4-unicast",
                        "kind": "route-map",
                        "direction": "import",
                        "name": "OUT",
                    },
                ],
            }
        ],
    }
    with pytest.raises(ConfigError):
        validate(data)
    with pytest.raises(ConfigError):
        validate({"profile": "vyos", "neighbor": [], "extra": True})


def test_distinct_policies_for_same_neighbor_family_and_direction_are_preserved():
    source = (
        "set protocols bgp system-as 64512\n"
        "set protocols bgp neighbor 192.0.2.58 remote-as 64528\n"
        "set protocols bgp neighbor 192.0.2.58 address-family ipv4-unicast prefix-list import LAB58-IN\n"
        "set protocols bgp neighbor 192.0.2.58 address-family ipv4-unicast route-map import LAB58-IN-MAP\n"
        "set protocols bgp neighbor 192.0.2.58 address-family ipv6-unicast prefix-list export LAB58-6-OUT\n"
    )
    data = project(source)
    policies = data["neighbor"][0]["vyos-af-policy"]
    assert {(p["family"], p["kind"], p["direction"], p["name"]) for p in policies} == {
        ("ipv4-unicast", "prefix-list", "import", "LAB58-IN"),
        ("ipv4-unicast", "route-map", "import", "LAB58-IN-MAP"),
        ("ipv6-unicast", "prefix-list", "export", "LAB58-6-OUT"),
    }
    assert project("\n".join(render("vyos", data))) == data


def test_duplicate_binding_for_same_kind_family_and_direction_is_rejected():
    source = (
        "set protocols bgp neighbor 192.0.2.58 address-family ipv4-unicast prefix-list import LAB58-IN\n"
        "set protocols bgp neighbor 192.0.2.58 address-family ipv4-unicast prefix-list import LAB58-OTHER\n"
    )
    with pytest.raises(ConfigError):
        project(source)


@pytest.mark.parametrize(
    "bad",
    [
        None,
        [],
        {"profile": "vyos", "neighbor": None},
        {"profile": "vyos", "neighbor": [{}]},
        {"profile": "vyos", "neighbor": [{"address": "", "vyos-af-policy": []}]},
        {"profile": "vyos", "neighbor": [{"address": "192.0.2.1", "vyos-af-policy": []}]},
        {"profile": "vyos", "neighbor": [{"address": "192.0.2.1", "vyos-af-policy": "bad"}]},
        {
            "profile": "vyos",
            "neighbor": [
                {
                    "address": "192.0.2.1",
                    "vyos-af-policy": [
                        {"family": [], "kind": "route-map", "direction": "import", "name": "IN"}
                    ],
                }
            ],
        },
        {
            "profile": "vyos",
            "neighbor": [
                {
                    "address": "192.0.2.1",
                    "vyos-af-policy": [
                        {"family": "ipv4-unicast", "kind": {}, "direction": "import", "name": "IN"}
                    ],
                }
            ],
        },
        {
            "profile": "vyos",
            "neighbor": [
                {
                    "address": "192.0.2.1",
                    "vyos-af-policy": [
                        {
                            "family": "ipv4-unicast",
                            "kind": "route-map",
                            "direction": "import",
                            "name": "",
                        }
                    ],
                }
            ],
        },
        {
            "profile": "vyos",
            "neighbor": [{"address": "192.0.2.1", "vyos-af-policy": [], "ttl-security-hops": True}],
        },
        {
            "profile": "vyos",
            "neighbor": [{"address": "192.0.2.1", "vyos-af-policy": [], "graceful-restart": False}],
        },
        {
            "profile": "eos",
            "neighbor": [{"address": "192.0.2.1", "vyos-af-policy": [], "ttl-security-hops": 1}],
        },
        {
            "profile": "vyos",
            "neighbor": [{"address": "192.0.2.1", "vyos-af-policy": [], "unsupported": True}],
        },
    ],
)
def test_adversarial_extension_shapes_raise_config_error(bad):
    with pytest.raises(ConfigError):
        validate(bad)


def test_ttl_security_conflicts_with_ebgp_multihop_and_missing_peer_is_unresolved():
    conflicting = (
        "set protocols bgp system-as 64512\n"
        "set protocols bgp neighbor 192.0.2.77 remote-as 64577\n"
        "set protocols bgp neighbor 192.0.2.77 ebgp-multihop 3\n"
        "set protocols bgp neighbor 192.0.2.77 ttl-security hops 1\n"
    )
    with pytest.raises(ConfigError):
        parse("vyos", conflicting)
    policy_only = "set protocols bgp neighbor 192.0.2.78 ttl-security hops 1\n"
    candidate = parse("vyos", policy_only)
    assert {issue.code for issue in check_references(candidate)} == {"vyos-bgp-policy-neighbor"}


def test_profile_bound_policy_fails_closed_when_rendered_for_another_platform():
    candidate = parse(
        "vyos",
        "set protocols bgp system-as 64512\n"
        "set protocols bgp neighbor 192.0.2.79 remote-as 64579\n"
        "set protocols bgp neighbor 192.0.2.79 address-family ipv4-unicast prefix-list import LAB-IN\n"
        "set policy prefix-list LAB-IN rule 10 action permit\n"
        "set policy prefix-list LAB-IN rule 10 prefix 198.51.100.0/24\n",
    )
    with pytest.raises(ConfigError):
        translate("eos", candidate)


def test_non_policy_bgp_neighbors_and_family_controls_do_not_create_phantom_extension_rows():
    source = (
        "set protocols bgp system-as 64512\n"
        "set protocols bgp neighbor 192.0.2.91 remote-as 64591\n"
        "set protocols bgp neighbor 192.0.2.91 address-family ipv4-unicast maximum-prefix 500\n"
        "set protocols bgp neighbor 192.0.2.90 remote-as 64590\n"
    )
    candidate = parse("vyos", source)
    assert "vyos-bgp-policy" not in candidate["opennv-rosetta:device"]
    rendered = translate("vyos", candidate)
    assert parse("vyos", rendered) == candidate
    assert "maximum-prefix 500" in rendered


def test_policy_output_order_is_stable_across_roundtrips():
    source = (
        "set protocols bgp system-as 64512\n"
        "set protocols bgp neighbor 192.0.2.92 remote-as 64592\n"
        "set protocols bgp neighbor 192.0.2.92 address-family ipv6-unicast route-map export Z6-OUT\n"
        "set protocols bgp neighbor 192.0.2.92 address-family ipv4-unicast prefix-list import A4-IN\n"
        "set protocols bgp neighbor 192.0.2.91 remote-as 64591\n"
        "set protocols bgp neighbor 192.0.2.91 address-family ipv4-unicast route-map import A4-MAP\n"
    )
    candidate = parse("vyos", source)
    first = translate("vyos", candidate)
    second = translate("vyos", parse("vyos", first))
    assert first == second
    assert parse("vyos", first) == candidate


def test_research_fixture_policy_and_restart_examples_remain_parseable():
    rows = json.loads((ROOT / "fixtures/research/vyos.json").read_text())
    for ident in (
        "vyos-bgp-prefix-policy-attachment",
        "vyos-bgp-ebgp-ttl-security",
        "vyos-bgp-graceful-restart-stale-path",
    ):
        case = next(row for row in rows if row["id"] == ident)
        require_valid(case["native"])
        assert project(case["native"])


def test_saved_policy_variants_resolve_their_local_definitions():
    rows = [
        r
        for r in json.loads((ROOT / "fixtures/research/vyos.json").read_text())
        if r["id"].startswith("vyos-bgp-policy-")
    ]
    assert len(rows) >= 8
    assert len({row["id"] for row in rows}) == len(rows)
    titles = {
        line.partition("|")[0]: line.partition("|")[2]
        for line in (ROOT / "inventory/research-map.psv").read_text().splitlines()
        if "|" in line
    }
    for row in rows:
        assert titles[row["id"]] in {
            "Policy attachment",
            "Session protection",
            "Timers and restart",
        }
        require_valid(row["native"])
        checked = check_device("vyos", row["native"])
        assert checked.candidate.round_trip
        assert not checked.candidate.unresolved
        assert "vyos-bgp-policy-peer-policy-and-family-review-required" in checked.candidate.issues
        assert not check_references(parse("vyos", row["native"]))


def test_isolated_guest_set_is_syntactically_valid_offline():
    source = (
        "\n".join(
            line
            for line in (ROOT / "lab/vyos/bgppolicy/candidate.set").read_text().splitlines()
            if not line.lstrip().startswith("#")
        )
        + "\n"
    )
    require_valid(source)
    candidate = parse("vyos", source)
    assert not check_references(candidate)
    missing = parse(
        "vyos",
        source.replace(
            "set policy prefix-list6 'LAB6-OUT'", "set policy prefix-list6 'OTHER6-OUT'"
        ),
    )
    assert {issue.code for issue in check_references(missing)} == {"route-map-prefix-list"}
    missing_binding = parse(
        "vyos", source.replace("prefix-list import 'LAB6-IN'", "prefix-list import 'OTHER6-IN'")
    )
    assert {issue.code for issue in check_references(missing_binding)} == {"vyos-bgp-prefix-list"}


def test_same_list_name_does_not_collapse_distinct_policy_bindings():
    from opennv_rosetta import ROOT as DEVICE
    from opennv_rosetta import merge
    from opennv_rosetta.render import normalized

    prefix = "set protocols bgp neighbor 192.0.2.2 address-family ipv4-unicast prefix-list "
    native = prefix + "import LAB\n" + prefix + "export LAB\n"
    running = parse("vyos", native)
    bindings = normalized(running)[DEVICE]["vyos-bgp-policy"]["neighbor"][("192.0.2.2",)][
        "vyos-af-policy"
    ]
    assert set(bindings) == {("ipv4-unicast", "prefix-list", d) for d in ("import", "export")}
    assert merge(running, running) == running
    changed = native.replace("import LAB", "import OTHER")
    assert check_device("vyos", native, readback=changed).comparison == "different"
    with pytest.raises(ConfigError, match="Review changes to vyos-bgp-policy as a unit"):
        merge(running, parse("vyos", changed))
