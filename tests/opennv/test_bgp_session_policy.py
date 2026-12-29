"""Global BGP neighbor origination, policy, and TTL controls."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.references import check_references

PEER = "192.0.2.2"
BASE = f"router bgp 64512\n neighbor {PEER} remote-as 64513\n"


def controls(candidate):
    return candidate[ROOT]["routing"]["bgp"]["neighbor"][0]["config"]["peer-controls"]


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "commands,expected",
    [
        ("default-originate", {"default-originate": True}),
        (
            "default-originate route-map DEFAULT-ONLY",
            {
                "default-originate": True,
                "default-originate-route-map": "DEFAULT-ONLY",
            },
        ),
        (
            "soft-reconfiguration inbound",
            {"soft-reconfiguration-inbound": True},
        ),
        ("ttl-security hops 1", {"ttl-security-hops": 1}),
        ("ttl-security hops 254", {"ttl-security-hops": 254}),
    ],
)
def test_cisco_global_neighbor_controls_round_trip(profile, commands, expected):
    candidate = parse(profile, BASE + f" neighbor {PEER} {commands}\n")
    assert controls(candidate) == {"profile": profile, **expected}
    assert parse(profile, translate(profile, candidate)) == candidate


@pytest.mark.parametrize("hops", [0, 1, 254])
def test_eos_global_neighbor_ttl_round_trips(hops):
    native = BASE + f" neighbor {PEER} ttl maximum-hops {hops}\n"
    candidate = parse("eos", native)
    assert controls(candidate) == {"profile": "eos", "ttl-security-hops": hops}
    assert parse("eos", translate("eos", candidate)) == candidate


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_conditional_default_route_map_is_resolved_in_the_candidate(profile):
    candidate = parse(
        profile,
        "route-map DEFAULT-ONLY permit 10\n"
        " match ip address prefix-list DEFAULT-PREFIX\n"
        + BASE
        + f" neighbor {PEER} default-originate route-map DEFAULT-ONLY\n"
        "ip prefix-list DEFAULT-PREFIX permit 0.0.0.0/0\n",
    )
    assert not any(issue.code == "bgp-neighbor-route-map" for issue in check_references(candidate))

    missing = parse(
        profile,
        BASE + f" neighbor {PEER} default-originate route-map MISSING\n",
    )
    assert [issue.code for issue in check_references(missing)] == ["bgp-neighbor-route-map"]


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_directional_route_maps_coexist_with_conditional_origination(profile):
    native = (
        "route-map DEFAULT-ONLY permit 10\n"
        " match ip address prefix-list DEFAULT-PREFIX\n"
        "route-map IMPORT permit 10\n"
        "route-map EXPORT permit 10\n"
        + BASE
        + f" neighbor {PEER} route-map IMPORT in\n"
        + f" neighbor {PEER} route-map EXPORT out\n"
        + f" neighbor {PEER} default-originate route-map DEFAULT-ONLY\n"
        "ip prefix-list DEFAULT-PREFIX permit 0.0.0.0/0\n"
    )
    candidate = parse(profile, native)
    options = controls(candidate)
    assert options == {
        "profile": profile,
        "route-map-in": "IMPORT",
        "route-map-out": "EXPORT",
        "default-originate": True,
        "default-originate-route-map": "DEFAULT-ONLY",
    }
    rendered = translate(profile, candidate)
    assert parse(profile, rendered) == candidate
    assert not check_references(candidate)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "native",
    [
        BASE + f" neighbor {PEER} default-originate route-map\n",
        BASE
        + f" neighbor {PEER} default-originate\n neighbor {PEER} default-originate route-map ONLY\n",
        BASE + f" neighbor {PEER} no default-originate\n",
        BASE + f" no neighbor {PEER} default-originate\n",
        BASE + f" neighbor {PEER} soft-reconfiguration outbound\n",
        BASE
        + f" neighbor {PEER} soft-reconfiguration inbound\n"
        + f" neighbor {PEER} soft-reconfiguration inbound\n",
        BASE + f" neighbor {PEER} ttl-security hops 0\n",
        BASE + f" neighbor {PEER} ttl-security hops 255\n",
        BASE
        + f" neighbor {PEER} ttl-security hops 1\n"
        + f" neighbor {PEER} ttl-security hops 2\n",
        BASE
        + f" neighbor {PEER} default-originate\n"
        + f" neighbor {PEER} default-originate route-map ONLY\n",
        BASE
        + " address-family ipv4 unicast\n"
        + f"  neighbor {PEER} default-originate\n"
        + " exit-address-family\n",
        BASE
        + " address-family ipv4 unicast\n"
        + f"  neighbor {PEER} soft-reconfiguration inbound\n"
        + " exit-address-family\n",
        BASE
        + " address-family ipv4 unicast\n"
        + f"  neighbor {PEER} ttl-security hops 5\n"
        + " exit-address-family\n",
        BASE
        + " address-family ipv6 unicast\n"
        + f"  neighbor {PEER} ttl-security hops 5\n"
        + " exit-address-family\n",
        "router bgp 64512\n"
        " neighbor 2001:db8::2 remote-as 64513\n"
        " neighbor 2001:db8::2 default-originate\n",
    ],
)
def test_cisco_controls_reject_duplicates_false_unsupported_scope_and_ipv6(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize(
    "profile,native",
    [
        ("eos", BASE + f" neighbor {PEER} ttl maximum-hops 255\n"),
        ("eos", BASE + f" neighbor {PEER} ttl maximum-hops 256\n"),
        (
            "eos",
            BASE
            + f" neighbor {PEER} ttl maximum-hops 1\n"
            + f" neighbor {PEER} ttl maximum-hops 2\n",
        ),
        (
            "eos",
            BASE
            + " address-family ipv4\n"
            + f"  neighbor {PEER} ttl maximum-hops 5\n"
            + " exit-address-family\n",
        ),
        (
            "eos",
            "router bgp 64512\n"
            " neighbor 2001:db8::2 remote-as 64513\n"
            " neighbor 2001:db8::2 ttl maximum-hops 5\n",
        ),
    ],
)
def test_eos_ttl_rejects_out_of_range_duplicate_scope_and_ipv6(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_cisco_ttl_requires_ebgp_and_conflicts_with_multihop(profile):
    internal = BASE.replace("remote-as 64513", "remote-as 64512")
    with pytest.raises(ConfigError):
        parse(profile, internal + f" neighbor {PEER} ttl-security hops 2\n")

    with pytest.raises(ConfigError):
        parse(
            profile,
            BASE
            + f" neighbor {PEER} ttl-security hops 2\n"
            + f" neighbor {PEER} ebgp-multihop 3\n",
        )


def test_eos_ttl_conflicts_with_ebgp_multihop():
    with pytest.raises(ConfigError):
        parse(
            "eos",
            BASE + f" neighbor {PEER} ttl maximum-hops 2\n" + f" neighbor {PEER} ebgp-multihop 3\n",
        )


@pytest.mark.parametrize("profile", ["ios", "iosxe", "eos"])
def test_peer_controls_are_profile_bound_and_reject_invalid_injected_model(profile):
    native_control = (
        f" neighbor {PEER} ttl maximum-hops 2\n"
        if profile == "eos"
        else f" neighbor {PEER} ttl-security hops 2\n"
    )
    candidate = parse(profile, BASE + native_control)
    controls(candidate)["ttl-security-hops"] = True
    with pytest.raises(ConfigError):
        validate(candidate)

    candidate = parse(profile, BASE + native_control)
    controls(candidate)["profile"] = "iosxe_sdwan"
    with pytest.raises(ConfigError):
        validate(candidate)

    candidate = parse(profile, BASE + native_control)
    for target in {"ios", "iosxe", "eos"} - {profile}:
        with pytest.raises(ConfigError):
            translate(target, candidate)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "mutate",
    [
        lambda value: value.update({"default-originate": False}),
        lambda value: value.update({"default-originate-route-map": "BAD NAME"}),
        lambda value: value.update({"soft-reconfiguration-inbound": False}),
        lambda value: value.update({"ttl-security-hops": 0}),
        lambda value: value.update({"ttl-security-hops": 255}),
        lambda value: value.update({"ttl-security-hops": True}),
        lambda value: value.update({"default-originate": True, "ebgp-multihop": 2}),
    ],
)
def test_invalid_injected_cisco_control_values_fail_validation(profile, mutate):
    candidate = parse(profile, BASE + f" neighbor {PEER} default-originate\n")
    mutate(controls(candidate))
    with pytest.raises(ConfigError):
        validate(candidate)


@pytest.mark.parametrize("profile", ["ios", "iosxe", "eos"])
def test_ttl_and_ebgp_multihop_cannot_coexist_in_injected_model(profile):
    ttl = "ttl maximum-hops 2" if profile == "eos" else "ttl-security hops 2"
    candidate = parse(profile, BASE + f" neighbor {PEER} {ttl}\n")
    peer_config = candidate[ROOT]["routing"]["bgp"]["neighbor"][0]["config"]
    peer_config["ebgp-multihop"] = 3
    with pytest.raises(ConfigError):
        validate(candidate)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_default_condition_is_not_valid_without_origination(profile):
    candidate = parse(profile, BASE + f" neighbor {PEER} default-originate route-map TEST\n")
    del controls(candidate)["default-originate"]
    with pytest.raises(ConfigError):
        validate(candidate)


@pytest.mark.parametrize(
    ("profile", "control", "reason"),
    [
        ("ios", "default-originate", "bgp-default-origination-policy-review-required"),
        ("iosxe", "soft-reconfiguration inbound", "bgp-inbound-update-storage-review-required"),
        ("eos", "ttl maximum-hops 0", "bgp-ttl-security-peer-and-path-review-required"),
        ("iosxe", "ttl-security hops 1", "bgp-ttl-security-peer-and-path-review-required"),
    ],
)
def test_session_settings_require_review(profile, control, reason):
    result = check_device(profile, BASE + f" neighbor {PEER} {control}\n")
    assert result.candidate.round_trip and not result.passed_offline_checks
    assert result.candidate.issues == (reason,)


def test_recorded_eos_gtsm_readbacks_preserve_the_configured_boundaries():
    root = Path(__file__).resolve().parents[2]
    path = root / "fixtures/captures/eos/gtsm/trial-1.json"
    from lab.eos.campaign.validate_report import validate_report

    assert len(validate_report(path)) == 3
    record = json.loads(path.read_bytes())
    assert record["case_set_id"] == "eos-gtsm-v1" and record["overall_status"] == "passed"
    seen = {}
    for case in record["cases"]:
        assert case["status"] == "passed" and case["readback"] == case["expected_readback"]
        native = "\n".join(case["readback"]) + "\n"
        model = parse("eos", native)
        assert parse("eos", translate("eos", model)) == model
        (peer,) = model[ROOT]["routing"]["bgp"]["neighbor"]
        seen[peer["address"]] = controls(model)["ttl-security-hops"]
    assert seen == {"192.0.2.11": 2, "192.0.2.12": 0, "192.0.2.13": 254}


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_merge_does_not_silently_keep_or_drop_a_default_origination_condition(profile):
    def peer(command):
        return parse(profile, BASE + f" neighbor {PEER} {command}\n")

    bare = peer("default-originate")
    conditional = peer("default-originate route-map FILTER")
    with pytest.raises(ConfigError, match="default-originate route map"):
        merge(bare, conditional)
    assert merge(conditional, bare) == conditional
    replacement = peer("default-originate route-map FILTER2")
    assert merge(replacement, conditional) == replacement

    combined = merge(peer("ttl-security hops 2"), conditional)
    assert controls(combined) == {**controls(conditional), "ttl-security-hops": 2}
    assert parse(profile, translate(profile, combined)) == combined
    other = parse(
        profile,
        "router bgp 64512\n neighbor 192.0.2.3 remote-as 64514\n"
        " neighbor 192.0.2.3 default-originate\n",
    )
    both = translate(profile, merge(other, conditional))
    assert f" neighbor {PEER} default-originate route-map FILTER\n" in both
    assert " neighbor 192.0.2.3 default-originate\n" in both
