"""Paired IPv4 and IPv6 OpenConfig filters on IOS XR."""

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate, validate
from opennv_rosetta.bgp_filter_check import check_filters
from opennv_rosetta.cli import main
from opennv_rosetta.openconfig import INSTANCES, from_openconfig, to_openconfig
from opennv_rosetta.references import check_references

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


@pytest.mark.parametrize("version, family", [(4, ""), (6, "ipv6-")])
def test_iosxr_paired_filter_conversion_and_route_decisions(version, family):
    source = (EXAMPLES / f"iosxe-bgp-{family}filters.cfg").read_text()
    native = (EXAMPLES / f"iosxr-bgp-{family}filters.cfg").read_text()
    cases = json.loads((EXAMPLES / f"bgp-routes-ipv{version}.json").read_text())
    expected = to_openconfig(parse("iosxe", source), platform="iosxe")

    model = from_openconfig(expected, platform="iosxr")
    assert translate("iosxr", model) == native
    reparsed = parse("iosxr", native)
    assert reparsed == model
    assert not check_references(reparsed)
    returned = to_openconfig(reparsed, platform="iosxr")
    assert returned == expected
    xe = translate("iosxe", from_openconfig(returned, platform="iosxe"))
    assert parse("iosxe", xe) == parse("iosxe", source)

    report = check_filters("iosxr", reparsed, cases)
    assert report["passed"] is True
    assert [row["actual"] for row in report["routes"]] == [row["expect"] for row in cases]
    assert len(report["routes"]) == 12


def test_iosxr_filters_keep_family_scope_and_reject_unpaired_openconfig():
    source = (EXAMPLES / "iosxe-bgp-filters.cfg").read_text()
    data = to_openconfig(parse("iosxe", source), platform="iosxe")
    broken = deepcopy(data)
    tables = broken[INSTANCES]["network-instance"]
    protocol = next(row for row in tables[0]["protocols"]["protocol"] if row["name"] == "BGP")
    peer = protocol["bgp"]["neighbors"]["neighbor"][0]
    peer["afi-safis"]["afi-safi"][0]["apply-policy"]["config"]["export-policy"] = ["MISSING"]
    before = deepcopy(broken)
    with pytest.raises(ConfigError):
        from_openconfig(broken, platform="iosxr")
    assert broken == before

    xr = from_openconfig(data, platform="iosxr")
    with pytest.raises(ConfigError):
        to_openconfig(xr, platform="iosxe")


def test_public_cli_checks_iosxr_filter_route_cases(tmp_path, monkeypatch, capsys):
    source = (EXAMPLES / "iosxe-bgp-filters.cfg").read_text()
    xr = translate(
        "iosxr", from_openconfig(to_openconfig(parse("iosxe", source)), platform="iosxr")
    )
    native = tmp_path / "iosxr.cfg"
    routes = tmp_path / "routes.json"
    native.write_text(xr)
    routes.write_text((EXAMPLES / "bgp-routes-ipv4.json").read_text())
    monkeypatch.setattr(
        sys,
        "argv",
        ["rosetta", "check-bgp-filters", "iosxr", str(native), "--routes", str(routes)],
    )

    main()
    report = json.loads(capsys.readouterr().out)
    assert report["passed"] is True


XR = (EXAMPLES / "iosxr-bgp-filters.cfg").read_text()


def _import(text, cases):
    rows = [
        {"neighbor": "192.0.2.102", "direction": "import", "prefix": prefix, "expect": expected}
        for prefix, expected in cases.items()
    ]
    model = parse("iosxr", text)
    original = deepcopy(model)
    report = check_filters("iosxr", model, rows)
    assert report["passed"] and model == original
    return [item["statement"] for item in report["routes"]]


def test_first_match_and_explicit_then_implicit_fallback():
    ordered = XR.replace(
        "prefix-set BLOCKED", "prefix-set HOST\n 203.0.113.135/32\nend-set\nprefix-set BLOCKED"
    ).replace(
        "if destination in BLOCKED then",
        "if destination in HOST then\n  pass\n elseif destination in BLOCKED then",
        1,
    )
    cases = {
        "203.0.113.135/32": "permit",
        "203.0.113.134/32": "deny",
        "203.0.113.0/25": "permit",
        "192.0.2.0/24": "deny",
    }
    implicit = ordered.replace(" else\n  drop\n endif", " endif", 1)
    for text in (ordered, implicit):
        assert _import(text, cases) == ["10", "20", "30", None]
        assert translate("iosxr", parse("iosxr", text)) == text
    fallback = ordered.replace(" else\n  drop\n endif", " else\n  pass\n endif", 1)
    assert _import(fallback, cases | {"192.0.2.0/24": "permit"}) == ["10", "20", "30", "40"]
    assert (
        translate(
            "iosxr", from_openconfig(to_openconfig(parse("iosxr", fallback)), platform="iosxr")
        )
        == fallback
    )


@pytest.mark.parametrize("length", [25, 28, 32])
def test_eq_matches_a_specific_length_including_hosts(length):
    native = XR.replace("ge 25 le 26", f"eq {length}")
    cases = {f"203.0.113.0/{n}": "permit" if n == length else "deny" for n in range(24, 33)}
    _import(native, cases)
    oc = to_openconfig(parse("iosxr", native), platform="iosxr")
    assert translate("iosxr", from_openconfig(oc, platform="iosxr")) == native


@pytest.mark.parametrize(
    "wrong",
    [
        "elseif destination in PARTNER then\n  drop\n  pass",
        "elseif destination in PARTNER then",
        "elseif destination in PARTNER then\n  set med 10\n  pass",
        "else\n  pass\n elseif destination in PARTNER then\n  pass",
        "else\n  pass",
        "elseif community matches-any PARTNER then\n  pass",
        "elseif destination in PARTNER then\n  apply CHILD",
        "elseif destination in PARTNER then\n  pass\n endif\n drop",
    ],
)
def test_unsupported_control_flow_is_never_flattened(wrong):
    with pytest.raises(ConfigError):
        parse("iosxr", XR.replace("elseif destination in PARTNER then\n  pass", wrong))


@pytest.mark.parametrize(
    "old,new",
    [
        ("elseif destination in PARTNER", "elseif destination in MISSING"),
        ("203.0.113.0/24 ge 25 le 26", "2001:db8::/32 ge 48"),
        ("198.51.100.0/25", "198.51.100.0/25, 2001:db8::/32"),
        ("   route-policy TO-PARTNER out\n", ""),
        ("if destination in LOCAL then", "if destination in LOCAL then\n  set med 20"),
        ("address-family ipv4 unicast", "address-family ipv6 unicast"),
    ],
)
def test_unsupported_policy_or_scope_cannot_become_an_openconfig_filter(old, new):
    model = parse("iosxr", XR.replace(old, new))
    if "MISSING" in new:
        assert [issue.code for issue in check_references(model)] == ["route-policy-prefix-set"]
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="iosxr")


def test_refuse_branch_splicing_nonnative_numbering_and_mixed_actions():
    original = parse("iosxr", XR)
    changed = parse("iosxr", XR.replace("  drop\n elseif", "  pass\n elseif", 1))
    with pytest.raises(ConfigError, match="destination filter"):
        merge(original, changed)
    for change in ("skip", "reverse", "action"):
        candidate = deepcopy(original)
        policy = candidate[ROOT]["routing-policy"]["route-policy"][0]
        branches = policy["destination-filter"]["destination-branch"]
        if change == "skip":
            branches[1]["position"] = 3
        elif change == "reverse":
            branches.reverse()
        else:
            policy["local-preference"] = 10
        with pytest.raises(ConfigError):
            validate(candidate)
    source = (
        (EXAMPLES / "iosxe-bgp-filters.cfg")
        .read_text()
        .replace("FROM-PARTNER permit 20", "FROM-PARTNER permit 30")
    )
    data = to_openconfig(parse("iosxe", source), platform="iosxe")
    with pytest.raises(ConfigError, match="statement numbers"):
        from_openconfig(data, platform="iosxr")


@pytest.mark.parametrize("version", [4, 6])
def test_explicit_process_and_neighbor_families_are_independent(version):
    family = "ipv6-" if version == 6 else ""
    native = (EXAMPLES / f"iosxr-bgp-{family}filters.cfg").read_text()
    text = native.replace(" neighbor ", f" address-family ipv{version} unicast\n !\n neighbor ", 1)
    data = to_openconfig(parse("iosxr", text), platform="iosxr")
    bgp = data[INSTANCES]["network-instance"][0]["protocols"]["protocol"][0]["bgp"]
    global_af = bgp["global"]["afi-safis"]["afi-safi"][0]
    neighbor_af = bgp["neighbors"]["neighbor"][0]["afi-safis"]["afi-safi"][0]
    assert global_af["config"] == neighbor_af["config"]
    assert "apply-policy" not in global_af and "apply-policy" in neighbor_af
    for target in ("iosxr", "nxos"):
        converted = translate(target, from_openconfig(data, platform=target))
        assert converted.count(f"address-family ipv{version} unicast") == 2
        assert to_openconfig(parse(target, converted), platform=target) == data
    for target in ("iosxe", "vyos", "eos", "iosxe_sdwan", "ios", "sonic"):
        with pytest.raises(ConfigError):
            from_openconfig(data, platform=target)
    global_af["config"]["enabled"] = False
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="iosxr")


@pytest.mark.parametrize("target", ["iosxr", "nxos"])
def test_filter_check_counts_global_origination_without_claiming_a_route(target):
    data = to_openconfig(parse("iosxr", XR), platform="iosxr")
    cli = translate(target, from_openconfig(data, platform=target))
    with_networks = cli.replace(
        " neighbor 192.0.2.102",
        " address-family ipv4 unicast\n  network 198.51.100.0/25\n  network 198.51.100.128/25\n !\n neighbor 192.0.2.102",
    )
    candidate = parse(target, with_networks)
    original = deepcopy(candidate)
    cases = json.loads((EXAMPLES / "bgp-routes-ipv4.json").read_text())
    result = check_filters(target, candidate, cases)
    assert result["network-statements-not-evaluated"] == 2
    assert result["passed"]
    assert candidate == original
    with pytest.raises(ConfigError):
        to_openconfig(candidate, platform=target)
