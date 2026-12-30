"""Path selection is distinct from session negotiation or FIB installation."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.model import ROOT
from opennv_rosetta.references import check_references
from opennv_rosetta.vyos_paths import require_valid

BASE = Path(__file__).parents[2] / "fixtures"
ROUTER = "router bgp 64512\n"
AF = ROUTER + " address-family ipv4 unicast\n"
PEER = ROUTER + " neighbor 192.0.2.2 remote-as 64513\n neighbor 192.0.2.2 "


def fixture(platform, slug):
    cases = json.loads((BASE / "research" / f"{platform}.json").read_text())
    return next(c["native"] for c in cases if c["id"] == platform.replace("_", "-") + "-" + slug)


def replay(platform, native):
    model = parse(platform, native)
    rendered = translate(platform, model)
    assert parse(platform, rendered) == model
    return model, rendered


@pytest.mark.parametrize(
    "platform,slug",
    [
        ("ios", "bgp-path-selection"),
        ("ios", "bgp-missing-med-worst"),
        ("iosxe", "bgp-additional-path-selection"),
        ("iosxe", "bgp-add-paths-three"),
        ("iosxe", "bgp-add-paths-all"),
        ("iosxe", "bgp-missing-med-preference"),
        ("iosxe_sdwan", "bgp-missing-med-worst"),
        ("iosxe_sdwan", "bgp-relax-and-tie-break"),
        ("nxos", "bgp-path-selection"),
        ("nxos", "bgp-ibgp-and-ebgp-max"),
        ("iosxr", "bgp-add-paths-ebgp"),
        ("iosxr", "bgp-add-paths-both"),
        ("eos", "bgp-path-weight"),
        ("eos", "bgp-ecmp-limit"),
        ("eos", "bgp-maximum-paths-aspath-relax"),
        ("eos", "bgp-neighbor-weights"),
        ("sonic", "bgp-med-selection"),
        ("sonic", "bgp-explicit-med-flags"),
        ("vyos", "bgp-ebgp-multipath"),
        ("vyos", "bgp-dual-stack-multipath"),
    ],
)
def test_profile_bound_examples(platform, slug):
    source = fixture(platform, slug)
    candidate, rendered = replay(platform, source)
    if platform == "vyos":
        require_valid(rendered)
    if platform == "sonic":
        assert json.loads(source) == json.loads(rendered)
    if platform == "iosxr" and slug.endswith("ebgp"):
        assert [i.code for i in check_references(candidate)] == ["bgp-add-path-policy"]
    else:
        assert not check_references(candidate)
    with pytest.raises(ConfigError):
        translate("iosxe" if platform != "iosxe" else "ios", candidate)


@pytest.mark.parametrize("profile", ["ios", "iosxe", "iosxe_sdwan"])
def test_global_med_knobs_have_independent_truth_values(profile):
    native = fixture(profile, "bgp-med-comparison-pair")
    model, out = replay(profile, native)
    assert model[ROOT]["routing"]["bgp"]["config"]["path-selection"] == {
        "profile": profile,
        "always-compare-med": True,
        "deterministic-med": True,
    }
    assert out.startswith(native)
    with pytest.raises(ConfigError):
        parse(profile, native + " bgp deterministic-med\n")


@pytest.mark.parametrize(
    "platform,native",
    [
        ("iosxe", AF + "  bgp additional-paths select best 1"),
        ("iosxe", AF + "  bgp additional-paths select best 4"),
        ("iosxe", AF + "  bgp additional-paths select best 2\n  bgp additional-paths select all"),
        ("iosxe", ROUTER + " address-family ipv6 unicast\n  bgp additional-paths select all all"),
        ("iosxe", ROUTER + " bgp additional-paths select best 2"),
        ("iosxe_sdwan", AF + "  bgp additional-paths select best 2"),
        ("iosxe_sdwan", AF + "  bgp deterministic-med"),
        ("nxos", ROUTER + " maximum-paths 2"),
        ("nxos", AF + "  maximum-paths 9"),
        ("nxos", AF + "  maximum-paths ibgp 0"),
        ("nxos", AF + "  maximum-paths 4\n  maximum-paths 4"),
        ("iosxr", ROUTER + " additional-paths send"),
        ("iosxr", AF + "  additional-paths receive disable"),
        ("iosxr", AF + "  additional-paths selection route-policy BAD NAME"),
        (
            "vyos",
            "set protocols bgp system-as 64512\nset protocols bgp address-family ipv4-unicast maximum-paths ibgp 257",
        ),
        (
            "vyos",
            "set protocols bgp system-as 64512\nset protocols bgp address-family ipv6-unicast maximum-paths ebgp 0",
        ),
        ("eos", ROUTER + " maximum-paths 9 ecmp 8"),
        ("eos", ROUTER + " maximum-paths 1 ecmp 33"),
        ("eos", PEER + "weight 0"),
        ("eos", PEER + "weight 65536"),
        ("ios", PEER + "weight 125"),
        ("eos", PEER + "weight 7\n neighbor 192.0.2.2 weight 10"),
        ("eos", ROUTER + " neighbor 192.0.2.2 weight 50"),
    ],
)
def test_invalid_or_unqualified_combinations_fail(platform, native):
    with pytest.raises(ConfigError):
        parse(platform, native + "\n")


def test_eos_neighbor_weight_is_not_a_global_path_limit():
    model, out = replay("eos", PEER + "weight 65535\n maximum-paths 2 ecmp 4")
    bgp = model[ROOT]["routing"]["bgp"]
    assert bgp["neighbor"][0]["config"]["peer-controls"]["weight"] == 65535
    assert bgp["config"]["path-selection"] == {
        "profile": "eos",
        "maximum-paths": 2,
        "ecmp-limit": 4,
    }
    assert out.count("weight 65535") == 1


def test_sonic_replay_checks_storage_and_preserves_explicit_false():
    capture = BASE / "captures/sonic/campaigns/sonic-services-37/sonic-bgp-med-selection.json"
    actual = json.loads(capture.read_text())["sanitized_readback_config"]
    expected = fixture("sonic", "bgp-med-selection")
    assert check_device("sonic", expected, readback=json.dumps(actual)).passed_offline_checks
    source = fixture("sonic", "bgp-explicit-med-flags")
    data = json.loads(source)
    del data["BGP_GLOBALS"]["default"]["always_compare_med"]
    assert check_device("sonic", source, readback=json.dumps(data)).comparison == "different"


@pytest.mark.parametrize("bad", [False, True, 1, "False", "yes", "", None, [], {}])
def test_sonic_paths_do_not_coerce_flags(bad):
    db = {"BGP_GLOBALS": {"default": {"local_asn": "64512", "always_compare_med": bad}}}
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(db))


def test_manual_models_and_merges_cannot_switch_semantics():
    original = parse("iosxe", ROUTER + " bgp deterministic-med")
    other = parse("iosxe", ROUTER + " bgp always-compare-med")
    with pytest.raises(ConfigError):
        merge(other, original)
    for bad in [
        {"profile": "iosxe"},
        {"profile": "iosxe", "deterministic-med": False},
        {"profile": "nxos", "maximum-paths": 1},
        {"profile": "eos", "ecmp-limit": 8},
    ]:
        original[ROOT]["routing"]["bgp"]["config"]["path-selection"] = bad
        with pytest.raises(ConfigError):
            validate(original)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_implicit_prefix_order_is_not_a_device_sequence(profile):
    pfx = "ip prefix-list LAB "
    rules = [pfx + "deny 192.0.2.0/24", pfx + "permit 0.0.0.0/0 le 32"]
    native = "\n".join(rules) + "\n"
    m, out = replay(profile, native)
    assert out == native
    assert (
        check_device(profile, native, readback="\n".join(reversed(rules))).comparison == "different"
    )
    single = parse(profile, rules[0])
    with pytest.raises(ConfigError):
        merge(single, m)
    with pytest.raises(ConfigError):
        merge(parse(profile, pfx + "seq 1 deny 192.0.2.0/24"), m)
    for malformed in (
        native + rules[0],
        native + pfx + "seq 8 permit 203.0.113.0/24",
        pfx + "seq 20 permit 198.51.100.0/24\n" + native,
    ):
        with pytest.raises(ConfigError):
            parse(profile, malformed)
    group = m[ROOT]["routing-policy"]["prefix-list"][0]
    assert group["implicit-sequence-profile"] == profile
    group["rule"][0]["sequence"] = 7
    with pytest.raises(ConfigError):
        validate(m)
