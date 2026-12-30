"""Documented, route-map-gated static redistribution in EOS and VyOS RIP."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.references import check_references
from opennv_rosetta.vyos_paths import require_valid

EOS = """ip prefix-list RIP-STATIC seq 10 permit 203.0.113.0/24
route-map RIP-STATIC permit 10
 match ip address prefix-list RIP-STATIC
ip route 203.0.113.0/24 192.0.2.14
interface Ethernet1
 no switchport
 ip address 192.0.2.13/30
 shutdown
router rip
 network 192.0.2.12/30
 redistribute static route-map RIP-STATIC
"""

VYOS = """set interfaces ethernet eth4 address '192.0.2.13/30'
set interfaces ethernet eth4 disable
set protocols rip interface eth4
set protocols rip interface eth4 send version '2'
set protocols rip interface eth4 receive version '2'
set protocols rip redistribute static route-map 'RIP-STATIC'
set protocols static route 203.0.113.0/24 next-hop 192.0.2.14
set policy prefix-list RIP-STATIC rule 10 action permit
set policy prefix-list RIP-STATIC rule 10 prefix 203.0.113.0/24
set policy route-map RIP-STATIC rule 10 action permit
set policy route-map RIP-STATIC rule 10 match ip address prefix-list RIP-STATIC
"""


@pytest.mark.parametrize("profile,native", [("eos", EOS), ("vyos", VYOS)])
def test_static_redistribution_policy_roundtrips_and_is_reviewed(profile, native):
    data = parse(profile, native)
    process = data[ROOT]["rip"]["rip-process"][0]
    assert process["redistribute-static-map"] == "RIP-STATIC"
    assert check_references(data) == ()
    rendered = translate(profile, data)
    assert parse(profile, rendered) == data
    assert (
        "redistribution-route-export-review-required"
        in check_device(profile, native).candidate.issues
    )
    if profile == "vyos":
        assert require_valid(native).valid
        assert require_valid(rendered).valid


@pytest.mark.parametrize(
    "profile,header,unsafe",
    [
        ("eos", "router rip\n", "redistribute static\n"),
        ("eos", "router rip\n", "redistribute connected route-map RIP-STATIC\n"),
        ("eos", "router rip\n", "redistribute ospf route-map RIP-STATIC\n"),
        ("vyos", "", "set protocols rip redistribute static\n"),
        ("vyos", "", "set protocols rip redistribute connected route-map RIP-STATIC\n"),
        ("vyos", "", "set protocols rip redistribute ospf route-map RIP-STATIC\n"),
        ("vyos", "", "set protocols ripng redistribute static route-map RIP-STATIC\n"),
    ],
)
def test_unsupported_or_unfiltered_redistribution_is_rejected(profile, header, unsafe):
    with pytest.raises(ConfigError):
        parse(profile, header + unsafe)


def test_eos_redistribution_command_requires_router_rip_context():
    with pytest.raises(ConfigError):
        parse("eos", "redistribute static route-map RIP-STATIC\n")


def test_unresolved_map_and_cross_profile_models_fail_closed():
    unresolved = parse("eos", "router rip\n redistribute static route-map MISSING\n")
    assert any(item.code == "rip-route-map" for item in check_references(unresolved))

    vyos = parse("vyos", VYOS)
    with pytest.raises(ConfigError):
        translate("eos", vyos)

    wrong_scope = parse("eos", EOS)
    wrong_scope[ROOT]["rip"]["rip-process"][0]["redistribute-direct-map"] = "RIP-STATIC"
    with pytest.raises(ConfigError):
        validate(wrong_scope)

    wrong_family = parse("vyos", VYOS)
    process = wrong_family[ROOT]["rip"]["rip-process"][0]
    process["family"] = "ipv6"
    with pytest.raises(ConfigError):
        validate(wrong_family)


@pytest.mark.parametrize(
    "suffix,review", [("", True), (" shutdown\n", True), (" no shutdown\n", False)]
)
def test_process_state_survives_independently_of_interface_shutdown(suffix, review):
    candidate = EOS + suffix
    result = check_device("eos", candidate)
    assert result.candidate.round_trip
    assert (
        "eos-rip-static-export-process-enable-review-required" in result.candidate.issues
    ) == review
    assert "redistribution-route-export-review-required" in result.candidate.issues
    assert not result.passed_offline_checks
