"""EOS RIP global and Ethernet-scoped route-map filter behavior."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate
from opennv_rosetta.references import check_references

GLOBAL_AND_SCOPED = """\
router rip
   distribute-list in route-map GLOBAL-IN
   distribute-list out route-map GLOBAL-OUT
   distribute-list in route-map ETH-IN Ethernet1
   distribute-list out route-map ETH-OUT Ethernet1
"""

POLICIES = """\
ip prefix-list RIP-ALLOW seq 10 permit 192.0.2.0/24
route-map GLOBAL-IN permit 10
   match ip address prefix-list RIP-ALLOW
route-map GLOBAL-OUT permit 10
   match ip address prefix-list RIP-ALLOW
route-map ETH-IN permit 10
   match ip address prefix-list RIP-ALLOW
route-map ETH-OUT permit 10
   match ip address prefix-list RIP-ALLOW
"""


def process(model):
    return model[ROOT]["rip"]["rip-process"][0]


def test_global_and_ethernet_scoped_filters_keep_direction_and_round_trip():
    model = parse("eos", GLOBAL_AND_SCOPED)
    row = process(model)
    assert row["distribute-route-map-in"] == "GLOBAL-IN"
    assert row["distribute-route-map-out"] == "GLOBAL-OUT"
    assert row["rip-interface"] == [
        {
            "name": "Ethernet1",
            "distribute-route-map-in": "ETH-IN",
            "distribute-route-map-out": "ETH-OUT",
        }
    ]

    rendered = translate("eos", model)
    assert "distribute-list in route-map GLOBAL-IN" in rendered
    assert "distribute-list out route-map GLOBAL-OUT" in rendered
    assert "distribute-list in route-map ETH-IN Ethernet1" in rendered
    assert "distribute-list out route-map ETH-OUT Ethernet1" in rendered
    assert parse("eos", rendered) == model


def test_filter_statement_order_does_not_change_canonical_model_or_output():
    source = GLOBAL_AND_SCOPED.splitlines()
    reordered = "\n".join([source[0], source[4], source[2], source[3], source[1]]) + "\n"
    first = parse("eos", GLOBAL_AND_SCOPED)
    second = parse("eos", reordered)
    assert first == second
    assert translate("eos", first) == translate("eos", second)


def test_defined_route_maps_and_prefix_list_resolve_but_filter_review_remains():
    candidate = parse("eos", POLICIES + GLOBAL_AND_SCOPED)
    assert [issue.code for issue in check_references(candidate)] == ["rip-interface"]

    # Resolve the interface reference explicitly; policy names resolve separately.
    with_interface = parse(
        "eos", "interface Ethernet1\n   description RIP link\n" + POLICIES + GLOBAL_AND_SCOPED
    )
    assert not check_references(with_interface)
    report = check_device("eos", translate("eos", with_interface))
    assert "eos-rip-filter-precedence-and-match-review-required" in report.candidate.issues


@pytest.mark.parametrize(
    "native",
    [
        "router rip\n distribute-list in route-map MISSING\n",
        "router rip\n distribute-list out route-map MISSING Ethernet1\n",
        "router rip\n distribute-list in route-map PRESENT Ethernet1\nroute-map PRESENT permit 10\n",
    ],
)
def test_missing_route_map_or_interface_is_reported_by_reference_checks(native):
    candidate = parse("eos", native)
    codes = [issue.code for issue in check_references(candidate)]
    if "MISSING" in native:
        assert "rip-route-map-in" in codes or "rip-route-map-out" in codes
    else:
        assert codes == ["rip-interface"]


def test_merge_is_idempotent_and_rip_filter_changes_are_atomic():
    candidate = parse("eos", GLOBAL_AND_SCOPED)
    assert merge(candidate, candidate) == candidate

    changed = parse("eos", GLOBAL_AND_SCOPED.replace("ETH-IN", "OTHER-IN"))
    with pytest.raises(ConfigError, match="Review changes to rip as a unit"):
        merge(changed, candidate)


@pytest.mark.parametrize(
    "native",
    [
        "router rip\n distribute-list sideways route-map MAP\n",
        "router rip\n distribute-list in prefix-list MAP\n",
        "router rip\n distribute-list in route-map MAP Ethernet0\n",
        "router rip\n distribute-list in route-map MAP GigabitEthernet1\n",
        "router rip\n distribute-list in route-map MAP Ethernet1 Ethernet2\n",
        "router rip\n distribute-list in route-map MAP\n distribute-list in route-map OTHER\n",
        "router rip\n distribute-list in route-map MAP Ethernet1\n distribute-list in route-map OTHER Ethernet1\n",
    ],
)
def test_unsupported_or_duplicate_filter_forms_fail_closed(native):
    with pytest.raises(ConfigError):
        parse("eos", native)


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos", "iosxr", "vyos"])
def test_eos_filter_dialect_is_rejected_on_other_profiles(profile):
    with pytest.raises(ConfigError):
        parse(profile, "router rip\n distribute-list in route-map MAP Ethernet1\n")


def test_prefix_list_route_map_references_and_eos_filter_binding_coexist():
    native = """\
interface Ethernet1
   description RIP link
ip prefix-list RIP-ALLOW seq 10 permit 192.0.2.0/24
route-map RIP-IN permit 10
   match ip address prefix-list RIP-ALLOW
router rip
   distribute-list in route-map RIP-IN Ethernet1
"""
    candidate = parse("eos", native)
    assert not check_references(candidate)
    rendered = translate("eos", candidate)
    assert "ip prefix-list RIP-ALLOW seq 10 permit 192.0.2.0/24" in rendered
    assert "match ip address prefix-list RIP-ALLOW" in rendered
    assert "distribute-list in route-map RIP-IN Ethernet1" in rendered
    assert parse("eos", rendered) == candidate


def test_global_and_scoped_filters_may_coexist_without_claiming_fallback_semantics():
    candidate = parse("eos", GLOBAL_AND_SCOPED)
    assert process(candidate)["distribute-route-map-in"] == "GLOBAL-IN"
    assert process(candidate)["rip-interface"][0]["distribute-route-map-in"] == "ETH-IN"
    # The parser preserves both explicit scopes; check_device requires review of
    # precedence and route-map matching instead of treating either as a fallback.
    assert (
        "eos-rip-filter-precedence-and-match-review-required"
        in check_device("eos", GLOBAL_AND_SCOPED).candidate.issues
    )
