"""BGP receive limits must retain direction, family, action, time units and filters."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.openconfig import INSTANCES, _ordered, from_openconfig, to_openconfig
from opennv_rosetta.openconfig_policy import ROOT as POLICY

BASE = Path(__file__).resolve().parents[2]
SOURCE = (BASE / "examples/iosxe-bgp-limits.cfg").read_text()
EXPECTED = json.loads((BASE / "examples/iosxe-bgp-limits.json").read_text())
CISCO = ("ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr")
TARGETS = (*CISCO, "vyos", "sonic")


def bgp(data):
    (table,) = data[INSTANCES]["network-instance"]
    (protocol,) = table["protocols"]["protocol"]
    return protocol["bgp"]


def family(data, index=0):
    neighbor = bgp(data)["neighbors"]["neighbor"][index]
    (af,) = neighbor["afi-safis"]["afi-safi"]
    return af


def limit(data, index=0):
    af = family(data, index)
    key = "ipv6-unicast" if "ipv6-unicast" in af else "ipv4-unicast"
    return af[key]["prefix-limit"]["config"]


def native(platform, data):
    original = deepcopy(data)
    output = translate(platform, from_openconfig(data, platform=platform))
    assert data == original
    assert to_openconfig(parse(platform, output), platform=platform) == original
    return output


def export(text, source="iosxe"):
    return to_openconfig(parse(source, text), platform=source)


def test_example_roundtrip_and_expected_config():
    assert export(SOURCE) == EXPECTED
    assert limit(EXPECTED) == limit(EXPECTED, 1) == {"max-prefixes": 1}
    assert native("vyos", EXPECTED) == (BASE / "examples/vyos-bgp-limits.set").read_text()


@pytest.mark.parametrize("target", TARGETS)
def test_distinct_limits_with_both_families_and_filters(target):
    data = export(SOURCE.replace("maximum-prefix 1\n", "maximum-prefix 35\n", 1))
    assert limit(data) == {"max-prefixes": 35} and limit(data, 1) == {"max-prefixes": 1}
    text = native(target, data)
    if target == "sonic":
        rows = json.loads(text)["BGP_NEIGHBOR_AF"]
        assert rows["default|192.0.2.102|ipv4_unicast"]["max_prefix_limit"] == "35"
        assert rows["default|2001:db8:1::2|ipv6_unicast"]["max_prefix_limit"] == "1"
    else:
        assert "maximum-prefix 35" in text and "maximum-prefix 1" in text

    for filename in ("iosxe-bgp-filters.cfg", "iosxe-bgp-ipv6-filters.cfg"):
        base = (BASE / "examples" / filename).read_text()
        (activation,) = [line for line in base.splitlines() if line.endswith(" activate")]
        command = activation.removesuffix(" activate") + " maximum-prefix 25"
        data = export(base.replace(activation, activation + "\n" + command))
        assert limit(data) == {"max-prefixes": 25}
        assert "apply-policy" in family(data)
        native(target, data)


@pytest.mark.parametrize("target", (*CISCO, "sonic"))
def test_decimal_seconds_and_threshold_survive_native_conversion(target):
    data = export(SOURCE.replace("maximum-prefix 1", "maximum-prefix 200 87 restart 5", 1))
    assert limit(data) == {
        "max-prefixes": 200,
        "warning-threshold-pct": 87,
        "restart-timer": "300.0",
    }
    assert limit(data, 1) == {"max-prefixes": 1}
    text = native(target, data)
    if target == "sonic":
        assert '"max_prefix_restart_interval": "300"' in text
    else:
        assert "maximum-prefix 200 87 restart 5" in text


@pytest.mark.parametrize("target", ("ios", "iosxe", "nxos", "iosxr", "sonic"))
def test_log_only_is_not_discard_or_restart(target):
    data = export(SOURCE.replace("maximum-prefix 1", "maximum-prefix 900 80 warning-only"))
    assert limit(data, 1) == {
        "max-prefixes": 900,
        "warning-threshold-pct": 80,
        "prevent-teardown": True,
    }
    text = native(target, data)
    assert ("warning-only" if target != "sonic" else '"max_prefix_warning_only": "true"') in text


@pytest.mark.parametrize("variant", ("restart-seconds", "warning-only", "warning-percent"))
def test_real_sonic_database_fields_round_trip(variant):
    folder = BASE / "fixtures/captures/sonic/campaigns/sonic-gateway-9"
    capture = json.loads((folder / f"sonic-bgp-af-max-prefix-{variant}.json").read_text())
    assert capture["status"] == "passed"
    saved = capture["sanitized_readback_config"]
    data = export(json.dumps(saved), "sonic")
    if variant == "restart-seconds":
        assert limit(data) == {
            "max-prefixes": 2048,
            "warning-threshold-pct": 90,
            "prevent-teardown": False,
            "restart-timer": "120.0",
        }
        # SONiC distinguishes an explicit false from an omitted database field.
        with pytest.raises(ConfigError):
            from_openconfig(data, platform="iosxe")
    else:
        assert limit(data)["prevent-teardown"] is True
    assert json.loads(native("sonic", data)) == saved


def test_uneven_minutes_preserved_in_sonic_and_rejected_on_cisco():
    data = deepcopy(EXPECTED)
    limit(data)["restart-timer"] = "91.0"
    assert '"max_prefix_restart_interval": "91"' in native("sonic", data)
    for target in CISCO:
        with pytest.raises(ConfigError):
            from_openconfig(data, platform=target)


@pytest.mark.parametrize(
    ("target", "changes"),
    [
        ("iosxe", {"max-prefixes": 0}),
        ("nxos", {"max-prefixes": 300001}),
        ("iosxe", {"max-prefixes": True}),
        ("ios", {"warning-threshold-pct": 0}),
        ("iosxr", {"warning-threshold-pct": 101}),
        ("sonic", {"restart-timer": "65536.0"}),
        ("iosxe", {"restart-timer": "3932160.0"}),
        ("sonic", {"restart-timer": "1.5"}),
        ("sonic", {"restart-timer": "60.0", "prevent-teardown": True}),
        ("iosxe_sdwan", {"prevent-teardown": True}),
        ("vyos", {"warning-threshold-pct": 85}),
        ("vyos", {"restart-timer": "120.0"}),
        ("eos", {}),
        (None, {}),
    ],
)
def test_never_round_change_action_or_move_to_session(target, changes):
    data = deepcopy(EXPECTED)
    limit(data).update(changes)
    with pytest.raises(ConfigError):
        from_openconfig(data, platform=target)


def test_only_explicitly_active_matching_neighbor_family_is_eligible():
    for edit in ("inactive", "global", "wrong-family", "no-limit"):
        data = deepcopy(EXPECTED)
        af = family(data)
        if edit == "inactive":
            af["config"]["enabled"] = False
        elif edit == "global":
            bgp(data)["global"]["afi-safis"] = {"afi-safi": [deepcopy(af)]}
        elif edit == "wrong-family":
            af["ipv6-unicast"] = af.pop("ipv4-unicast")
        else:
            af["ipv4-unicast"]["prefix-limit"]["config"] = {"warning-threshold-pct": 80}
        with pytest.raises(ConfigError):
            from_openconfig(data, platform="nxos")


@pytest.mark.parametrize(
    "text",
    [
        SOURCE.replace("maximum-prefix 1", "maximum-prefix 99 discard-extra"),
        "router bgp 64512\n neighbor 192.0.2.2 remote-as 64512\n neighbor 192.0.2.2 route-reflector-client\n!\n",
        "router bgp 64512\n neighbor 192.0.2.2 remote-as 64513\n neighbor 192.0.2.2 maximum-prefix 500\n!\n",
    ],
)
def test_unsupported_native_scope_or_actions_stay_rejected(text):
    device = parse("iosxe", text)
    with pytest.raises(ConfigError):
        to_openconfig(device, platform="iosxe")


def test_sonic_boundary_readbacks_preserve_explicit_false_and_unusual_intervals():
    folder = BASE / "fixtures/captures/sonic/campaigns/sonic-prefix-limits-9"
    samples = sorted(folder.glob("sonic-bgp-prefix-limit-*.json"))
    assert len(samples) == 9
    for path in samples:
        record = json.loads(path.read_text())
        saved = record["sanitized_readback_config"]
        assert record["status"] == "passed"
        data = export(json.dumps(saved), "sonic")
        assert json.loads(native("sonic", data)) == saved


def test_passing_policy_cases_do_not_imply_that_limits_were_tested():
    from opennv_rosetta.bgp_filter_check import check_filters

    source = (BASE / "examples/iosxe-bgp-filters.cfg").read_text()
    data = export(
        source.replace(
            " exit-address-family", "  neighbor 192.0.2.102 maximum-prefix 1\n exit-address-family"
        )
    )
    cases = json.loads((BASE / "examples/bgp-routes-ipv4.json").read_text())
    for profile in TARGETS:
        model = parse(profile, native(profile, data))
        result = check_filters(profile, model, cases)
        assert result["passed"]
        assert result["prefix-limits-not-evaluated"] == 1


@pytest.mark.parametrize("target", TARGETS)
def test_one_transport_can_have_two_distinct_family_limits(target):
    source = SOURCE.replace(" neighbor 2001:db8:1::2 remote-as 64513\n", "")
    source = source.replace("2001:db8:1::2", "192.0.2.102").replace(
        "maximum-prefix 1", "maximum-prefix 500", 1
    )
    data = export(source)
    (neighbor,) = bgp(data)["neighbors"]["neighbor"]
    four, six = neighbor["afi-safis"]["afi-safi"]
    assert four["ipv4-unicast"]["prefix-limit"]["config"] == {"max-prefixes": 500}
    assert six["ipv6-unicast"]["prefix-limit"]["config"] == {"max-prefixes": 1}
    native(target, data)


def test_independent_definition_order_is_distinct_from_rule_order():
    original = export((BASE / "examples/iosxe-bgp-filters.cfg").read_text())
    reordered = deepcopy(original)
    rules = reordered[POLICY]
    rules["defined-sets"]["prefix-sets"]["prefix-set"].reverse()
    definitions = rules["policy-definitions"]["policy-definition"]
    definitions.reverse()
    assert original != reordered
    assert _ordered(reordered) == _ordered(original)
    multi = next(item for item in definitions if len(item["statements"]["statement"]) > 1)
    multi["statements"]["statement"].reverse()
    assert _ordered(reordered) != _ordered(original)
