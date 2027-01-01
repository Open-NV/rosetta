"""Evaluate the native eBGP policy requirement separately from route-map decisions."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from lab.vyos.bgp_limits import policy_probe, probe
from opennv_rosetta import ConfigError, parse
from opennv_rosetta.bgp_filter_check import check_filters
from opennv_rosetta.openconfig import to_openconfig

ROOT = Path(__file__).resolve().parents[2]
ROUTES = json.loads((ROOT / "examples/bgp-limits-routes.json").read_text())


def candidate(rows):
    return parse("vyos", "\n".join(rows) + "\n")


@pytest.mark.parametrize(
    "phase,permitted,missing",
    [
        ("required", set(), set(range(1, 11))),
        ("import4", {1, 2}, set(range(4, 11))),
        ("import46", {1, 2, 6, 7}, {4, 5, 9, 10}),
    ],
)
def test_check_missing_direction_on_each_peer(phase, permitted, missing):
    model = candidate(policy_probe.phases()[phase])
    original = deepcopy(model)
    result = check_filters("vyos", model, ROUTES)
    assert not result["passed"]
    assert result["prefix-limits-not-evaluated"] == 2
    assert {r["case"] for r in result["routes"] if r["actual"] == "permit"} == permitted
    assert {
        r["case"] for r in result["routes"] if r.get("reason") == "ebgp-requires-policy"
    } == missing
    adjusted = [
        dict(route, expect="permit" if i in permitted else "deny")
        for i, route in enumerate(ROUTES, 1)
    ]
    assert check_filters("vyos", model, adjusted)["passed"]
    assert model == original
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="vyos")


def test_complete_filters_allow_the_same_routes_when_requirement_is_enabled():
    model = candidate([*probe.commands(), policy_probe.REQUIRE_POLICY])
    report = check_filters("vyos", model, ROUTES)
    assert report["passed"]
    assert report == check_filters("vyos", candidate(probe.commands()), ROUTES)


def test_an_omitted_policy_requirement_does_not_assume_default_rejection():
    with pytest.raises(ConfigError):
        check_filters("vyos", candidate(policy_probe.phases()["default"]), ROUTES)


@pytest.mark.parametrize(
    "change",
    [
        lambda s: s.replace("remote-as 64513", "remote-as 64512"),
        lambda s: s.replace("IN-V4'", "MISSING'"),
        lambda s: s.replace("IN-V4'", "IN-V6'"),
        lambda s: s.replace("route-map import 'IN-V4'", "prefix-list import CUSTOMER-V4"),
        lambda s: s + "set protocols bgp parameters graceful-restart stalepath-time 360\n",
    ],
)
def test_no_silent_fallback_for_unsupported_or_unresolved_policy(change):
    text = "\n".join(policy_probe.phases()["import46"]) + "\n"
    assert change(text) != text
    with pytest.raises(ConfigError):
        check_filters("vyos", parse("vyos", change(text)), ROUTES)


@pytest.mark.parametrize("neighbor", ["192.0.2.105", "2001:db8:1::2"])
def test_no_matching_peer_or_address_family_cannot_be_treated_as_policy_rejection(neighbor):
    model = candidate(policy_probe.phases()["required"])
    with pytest.raises(ConfigError):
        check_filters("vyos", model, [dict(ROUTES[0], neighbor=neighbor, expect="deny")])


@pytest.mark.parametrize(
    "version,neighbor,base,subnet,more_specific",
    [
        (4, "192.0.2.42", "203.0.113.0/24", "203.0.113.128/25", "203.0.113.192/26"),
        (6, "2001:db8::42", "2001:db8:100::/48", "2001:db8:100:1::/64", "2001:db8:100:1::/68"),
    ],
)
def test_native_prefix_list_sequence_range_and_implicit_denial(
    version, neighbor, base, subnet, more_specific
):
    vectors = json.loads((ROOT / "fixtures/typed/vyos.json").read_text())
    native = next(v["native"] for v in vectors if v["id"] == f"policy-ebgp-required-ipv{version}")
    rows = [
        {"neighbor": neighbor, "direction": direction, "prefix": prefix, "expect": action}
        for prefix, direction, action in (
            (base, "import", "deny"),
            (subnet, "import", "permit"),
            (more_specific, "import", "deny"),
            (subnet, "export", "deny"),
        )
    ]
    result = check_filters("vyos", parse("vyos", native), rows)
    assert result["passed"]
    assert [row["statement"] for row in result["routes"]] == ["5", "20", None, None]
    assert ["reason" in row for row in result["routes"]] == [False, False, False, True]
    blocked = (
        native
        + f"set policy prefix-list{'6' if version == 6 else ''} BRANCH rule 5 le {subnet.split('/')[1]}\n"
    )
    changed = check_filters("vyos", parse("vyos", blocked), rows)
    assert not changed["passed"] and changed["routes"][1]["statement"] == "5"
    for bad in (
        native.replace("import BRANCH", "import UNDEFINED"),
        native.replace(f"ipv{version}-unicast", f"ipv{10 - version}-unicast"),
    ):
        with pytest.raises(ConfigError):
            check_filters("vyos", parse("vyos", bad), rows)
