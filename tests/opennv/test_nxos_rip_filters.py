"""NX-OS RIP route filters stay scoped to an explicitly attached family."""

from copy import deepcopy

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.references import check_references

IFACE = "Ethernet1/1"
PREFIXES = """feature rip
ip prefix-list RIP4-IN seq 10 permit 192.0.2.0/24
ipv6 prefix-list RIP6-OUT seq 10 permit 2001:db8:10::/48
route-map RIP4-OUT permit 10
route-map RIP6-IN permit 10
"""
DUAL = f"""interface {IFACE}
 ip router rip V4
 ip rip route-filter prefix-list RIP4-IN in
 ip rip route-filter route-map RIP4-OUT out
 ipv6 router rip V6
 ipv6 rip route-filter route-map RIP6-IN in
 ipv6 rip route-filter prefix-list RIP6-OUT out
"""


def processes(data):
    return {(row["id"], row["family"]): row for row in data[ROOT]["rip"]["rip-process"]}


def test_dual_stack_filters_round_trip_with_independent_process_family_scope():
    data = parse("nxos", PREFIXES + DUAL)
    rows = processes(data)
    assert set(rows) == {("V4", "ipv4"), ("V6", "ipv6")}
    assert rows[("V4", "ipv4")]["rip-interface"] == [
        {
            "name": IFACE,
            "enabled": True,
            "route-filter-in": {"prefix-list": "RIP4-IN"},
            "route-filter-out": {"route-map": "RIP4-OUT"},
        }
    ]
    assert rows[("V6", "ipv6")]["rip-interface"] == [
        {
            "name": IFACE,
            "enabled": True,
            "route-filter-in": {"route-map": "RIP6-IN"},
            "route-filter-out": {"prefix-list": "RIP6-OUT"},
        }
    ]
    assert check_references(data) == ()
    rendered = translate("nxos", data)
    assert "ip rip route-filter prefix-list RIP4-IN in" in rendered
    assert "ip rip route-filter route-map RIP4-OUT out" in rendered
    assert "ipv6 rip route-filter route-map RIP6-IN in" in rendered
    assert "ipv6 rip route-filter prefix-list RIP6-OUT out" in rendered
    assert parse("nxos", rendered) == data
    check = check_device("nxos", rendered, readback=rendered)
    assert check.candidate.round_trip and check.readback.round_trip
    assert check.comparison == "identical"
    assert "nxos-rip-route-filter-review-required" in check.candidate.issues


@pytest.mark.parametrize(
    "body",
    [
        f"interface {IFACE}\n ip rip route-filter prefix-list RIP4-IN in\n ip router rip V4\n",
        f"interface {IFACE}\n ipv6 rip route-filter route-map RIP6-IN out\n ipv6 router rip V6\n",
    ],
)
def test_filter_and_attachment_order_is_independent(body):
    data = parse("nxos", PREFIXES + body)
    (process,) = data[ROOT]["rip"]["rip-process"]
    assert process["rip-interface"][0]["name"] == IFACE
    assert process["rip-interface"][0]["enabled"] is True
    assert (
        "route-filter-in" in process["rip-interface"][0]
        or "route-filter-out" in process["rip-interface"][0]
    )
    assert parse("nxos", translate("nxos", data)) == data


def test_ipv4_passive_attaches_only_to_the_ipv4_process_on_dual_stack_interface():
    data = parse("nxos", DUAL + f"interface {IFACE}\n ip rip passive-interface\n")
    rows = processes(data)
    assert rows[("V4", "ipv4")]["rip-interface"][0]["passive"] is True
    assert "passive" not in rows[("V6", "ipv6")]["rip-interface"][0]
    assert "ip rip passive-interface" in translate("nxos", data)


@pytest.mark.parametrize(
    "source",
    [
        f"interface {IFACE}\n ip rip route-filter prefix-list P in\n",
        f"interface {IFACE}\n ipv6 rip route-filter route-map M out\n",
        f"interface {IFACE}\n ip router rip A\n ip rip route-filter prefix-list P in\n ip router rip B\n",
        f"interface {IFACE}\n ipv6 router rip A\n ipv6 rip route-filter route-map M out\n ipv6 router rip B\n",
        f"interface {IFACE}\n ip router rip A\n ip rip route-filter prefix-list P in\n ip rip route-filter prefix-list Q in\n",
        f"interface {IFACE}\n ip router rip A\n ip rip route-filter prefix-list P sideways\n",
        f"interface {IFACE}\n ip router rip A\n ip rip route-filter acl P in\n",
        f"interface {IFACE}\n ip router rip A\n ip rip route-filter prefix-list P in extra\n",
    ],
)
def test_missing_attachment_ambiguous_process_and_malformed_filters_reject(source):
    with pytest.raises(ConfigError):
        parse("nxos", source)


@pytest.mark.parametrize(
    "bad",
    [
        {"prefix-list": "P", "route-map": "M"},
        {"prefix-list": "P", "extra": "x"},
        {},
        {"prefix-list": "bad name"},
        "P",
    ],
)
def test_tampered_filter_shapes_reject(bad):
    data = parse(
        "nxos", f"interface {IFACE}\n ip router rip V4\n ip rip route-filter prefix-list P in\n"
    )
    changed = deepcopy(data)
    changed[ROOT]["rip"]["rip-process"][0]["rip-interface"][0]["route-filter-in"] = bad
    with pytest.raises(ConfigError):
        validate(changed)


def test_missing_filter_references_use_specific_issue_codes_and_review_flag():
    data = parse(
        "nxos",
        "feature rip\n" + f"interface {IFACE}\n ip router rip V4\n"
        " ip rip route-filter prefix-list MISSING-PREFIX in\n"
        " ip rip route-filter route-map MISSING-MAP out\n",
    )
    assert {issue.code for issue in check_references(data)} == {
        "rip-route-filter-prefix-list",
        "rip-route-filter-route-map",
    }
    issues = check_device("nxos", translate("nxos", data)).candidate.issues
    assert "nxos-rip-route-filter-review-required" in issues


def test_filter_binding_merges_and_rejects_other_profiles():
    candidate = parse("nxos", PREFIXES + DUAL)
    merged = merge(candidate, candidate)
    assert merged == candidate
    assert parse("nxos", translate("nxos", merged)) == merged
    changed = deepcopy(candidate)
    changed[ROOT]["rip"]["profile"] = "iosxe"
    with pytest.raises(ConfigError):
        validate(changed)


def test_nxos_rip_filter_render_is_stable_with_crlf_input():
    data = parse("nxos", (PREFIXES + DUAL).replace("\n", "\r\n"))
    rendered = translate("nxos", data)
    assert "\r" not in rendered
    assert parse("nxos", rendered) == data
