"""Failures must never turn a missing or unrepresentable filter into a broader one."""

from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.openconfig import INSTANCES, from_openconfig, to_openconfig
from opennv_rosetta.openconfig_policy import ROOT as POLICY

SOURCE = (Path(__file__).resolve().parents[2] / "examples/iosxe-bgp-filters.cfg").read_text()
IN = "  neighbor 192.0.2.102 route-map FROM-PARTNER in\n"
OUT = "  neighbor 192.0.2.102 route-map TO-PARTNER out\n"


def export(text=SOURCE):
    return to_openconfig(parse("iosxe", text), platform="iosxe")


def neighbor(data):
    (table,) = data[INSTANCES]["network-instance"]
    (protocol,) = table["protocols"]["protocol"]
    (peer,) = protocol["bgp"]["neighbors"]["neighbor"]
    return peer


@pytest.mark.parametrize("target", ["ios", "iosxe", "eos"])
def test_global_filters_stay_at_session_scope(target):
    src = SOURCE.replace(IN + OUT, "").replace(
        " address-family ipv4", IN[1:] + OUT[1:] + " address-family ipv4"
    )
    data = export(src)
    row = neighbor(data)
    assert row["apply-policy"]["config"]["import-policy"] == ["FROM-PARTNER"]
    assert "apply-policy" not in row["afi-safis"]["afi-safi"][0]
    candidate = from_openconfig(data, platform=target)
    assert to_openconfig(parse(target, translate(target, candidate)), platform=target) == data
    for wrong in ("nxos", "iosxe_sdwan", "vyos", "iosxr", "sonic"):
        with pytest.raises(ConfigError):
            from_openconfig(data, platform=wrong)


@pytest.mark.parametrize(
    ("original", "replacement"),
    [
        (IN, ""),
        (OUT, ""),
        ("FROM-PARTNER in", "MISSING in"),
        ("prefix-list LOCAL\n", "prefix-list MISSING\n"),
        ("LOCAL seq 10 permit", "LOCAL seq 10 deny"),
        ("LOCAL seq 10", "LOCAL seq 35"),
        ("match ip address prefix-list LOCAL", "set local-preference 90"),
        ("address-family ipv4", "address-family ipv6"),
        ("ge 25 le 26", "ge 25 le 32"),
        ("ge 25 le 26", "le 24"),
    ],
)
def test_native_filter_must_be_representable_and_self_contained(original, replacement):
    model = parse("iosxe", SOURCE.replace(original, replacement))
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="iosxe")


@pytest.mark.parametrize(
    "change",
    [
        "default",
        "omit",
        "missing",
        "chain",
        "reverse",
        "invert",
        "policy",
        "family",
        "long",
        "short",
        "empty",
        "overlap",
        "two-sets",
        "other-action",
    ],
)
def test_invalid_or_lossy_import(change):
    data = export()
    definitions = data[POLICY]["policy-definitions"]["policy-definition"]
    statements = definitions[0]["statements"]["statement"]
    sets = data[POLICY]["defined-sets"]["prefix-sets"]["prefix-set"]
    peer = neighbor(data)
    af = peer["afi-safis"]["afi-safi"][0]
    config = af["apply-policy"]["config"]
    if change == "default":
        config["default-export-policy"] = "ACCEPT_ROUTE"
    elif change == "omit":
        del config["default-import-policy"]
    elif change == "missing":
        config["export-policy"] = ["UNKNOWN"]
    elif change == "chain":
        config["import-policy"].append("TO-PARTNER")
    elif change == "reverse":
        statements.reverse()
    elif change == "invert":
        statements[0]["conditions"]["match-prefix-set"]["config"]["match-set-options"] = "INVERT"
    elif change == "policy":
        definitions.pop()
    elif change == "family":
        sets[0]["config"]["mode"] = "IPV6"
    elif change in {"long", "short"}:
        entry = sets[1]["prefixes"]["prefix"][0]
        entry["masklength-range"] = entry["config"]["masklength-range"] = (
            "25..33" if change == "long" else "22..24"
        )
    elif change == "empty":
        del statements[0]["conditions"]
    elif change == "overlap":
        peer["apply-policy"] = deepcopy(af["apply-policy"])
    elif change == "two-sets":
        sets.append(deepcopy(sets[0]))
    elif change == "other-action":
        statements[1]["actions"]["openconfig-bgp-policy:bgp-actions"] = {"config": {"set-med": 42}}
    original = deepcopy(data)
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="eos")
    assert data == original


def test_terminal_permit_and_minimum_length_are_distinct_from_default_rejection():
    text = SOURCE.replace("ge 25 le 26", "ge 25").replace(
        "router bgp", "route-map FROM-PARTNER permit 100\n!\nrouter bgp"
    )
    data = export(text)
    group = data[POLICY]["policy-definitions"]["policy-definition"][0]
    fallback = group["statements"]["statement"][-1]
    assert fallback["name"] == "100" and "conditions" not in fallback
    assert fallback["actions"]["config"]["policy-result"] == "ACCEPT_ROUTE"
    candidate = from_openconfig(data, platform="eos")
    assert candidate[ROOT]["routing-policy"] == parse("iosxe", text)[ROOT]["routing-policy"]
    assert to_openconfig(parse("eos", translate("eos", candidate)), platform="eos") == data


@pytest.mark.parametrize("target", ["ios", "iosxe", "eos"])
def test_inbound_ipv4_prefix_match_can_set_local_preference(target):
    text = SOURCE.replace(
        " match ip address prefix-list PARTNER\n!",
        " match ip address prefix-list PARTNER\n set local-preference 150\n!",
    )
    data = to_openconfig(parse("iosxe", text), platform="iosxe")
    definition = data[POLICY]["policy-definitions"]["policy-definition"][0]
    statement = definition["statements"]["statement"][1]
    assert statement["actions"]["config"] == {"policy-result": "ACCEPT_ROUTE"}
    assert statement["actions"]["openconfig-bgp-policy:bgp-actions"]["config"] == {
        "set-local-pref": 150
    }
    candidate = from_openconfig(data, platform=target)
    translated = translate(target, candidate)
    assert "set local-preference 150" in translated
    assert to_openconfig(parse(target, translated), platform=target) == data


@pytest.mark.parametrize(
    ("platform", "edit"),
    [
        ("nxos", None),
        ("sonic", None),
        ("iosxe", "outbound"),
        ("iosxe", "wrong-family"),
    ],
)
def test_local_preference_rejects_unsupported_scope(platform, edit):
    text = SOURCE.replace(
        " match ip address prefix-list PARTNER\n!",
        " match ip address prefix-list PARTNER\n set local-preference 150\n!",
    )
    if edit == "outbound":
        text = text.replace("route-map TO-PARTNER out", "route-map FROM-PARTNER out")
    elif edit == "wrong-family":
        text = text.replace(
            "match ip address prefix-list PARTNER", "match ipv6 address prefix-list PARTNER"
        )
    if edit is None:
        data = to_openconfig(parse("iosxe", text), platform="iosxe")
        with pytest.raises(ConfigError):
            from_openconfig(data, platform=platform)
    else:
        with pytest.raises(ConfigError):
            to_openconfig(parse("iosxe", text), platform=platform)
