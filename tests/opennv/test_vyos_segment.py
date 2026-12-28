import pytest

from opennv_rosetta import check_device, parse, translate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.vyos_paths import require_valid
from opennv_rosetta.vyos_segment import validate


def round_trip(text):
    require_valid(text)
    candidate = parse("vyos", text)
    rendered = translate("vyos", candidate)
    require_valid(rendered)
    assert parse("vyos", rendered) == candidate
    return candidate


def test_isis_sr_global_blocks_and_prefix_sid_round_trip():
    candidate = round_trip("""set protocols isis net '49.0001.1920.0200.2010.00'
set protocols isis segment-routing global-block low-label-value '16000'
set protocols isis segment-routing global-block high-label-value '23999'
set protocols isis segment-routing local-block low-label-value '15000'
set protocols isis segment-routing local-block high-label-value '15999'
set protocols isis segment-routing maximum-label-depth '8'
set protocols isis segment-routing prefix '192.0.2.60/32' index value '60'
set protocols isis segment-routing prefix '192.0.2.60/32' index explicit-null
""")
    assert candidate["opennv-rosetta:device"]["vyos-segment"]["prefix-sid"][0]["value"] == 60


def test_isis_sr_absolute_prefix_sid_and_php_flag():
    round_trip("""set protocols isis net '49.0001.1920.0200.2010.00'
set protocols isis segment-routing global-block low-label-value '16000'
set protocols isis segment-routing global-block high-label-value '23999'
set protocols isis segment-routing prefix '2001:db8:60::/128' absolute value '16060'
set protocols isis segment-routing prefix '2001:db8:60::/128' absolute no-php-flag
""")


def test_isis_sr_prefix_sid_index_zero_is_valid():
    round_trip("""set protocols isis net '49.0001.1920.0200.2010.00'
set protocols isis segment-routing prefix '192.0.2.0/32' index value '0'
""")


def test_sr_te_mpls_segment_list_round_trip():
    round_trip("""set protocols isis net '49.0001.1920.0200.2010.00'
set protocols segment-routing traffic-engineering database-import-protocol 'isis'
set protocols segment-routing traffic-engineering segment-list 'LAB-PATH' index '10' mpls label '16010'
set protocols segment-routing traffic-engineering segment-list 'LAB-PATH' index '20' mpls label '16020'
""")


def test_sr_te_adjacency_nai_round_trip():
    round_trip("""set protocols isis net '49.0001.1920.0200.2010.00'
set protocols segment-routing traffic-engineering database-import-protocol 'isis'
set protocols segment-routing traffic-engineering segment-list 'ADJ-PATH' index '10' nai adjacency ipv4 source-identifier '192.0.2.1'
set protocols segment-routing traffic-engineering segment-list 'ADJ-PATH' index '10' nai adjacency ipv4 destination-identifier '192.0.2.2'
""")


def test_sr_te_index_can_carry_both_mpls_label_and_nai():
    round_trip("""set protocols isis net '49.0001.1920.0200.2010.00'
set protocols segment-routing traffic-engineering database-import-protocol 'isis'
set protocols segment-routing traffic-engineering segment-list 'BOTH' index '10' mpls label '16010'
set protocols segment-routing traffic-engineering segment-list 'BOTH' index '10' nai adjacency ipv4 source-identifier '192.0.2.1'
set protocols segment-routing traffic-engineering segment-list 'BOTH' index '10' nai adjacency ipv4 destination-identifier '192.0.2.2'
""")


def test_sr_te_prefix_nai_round_trip():
    round_trip("""set protocols isis net '49.0001.1920.0200.2010.00'
set protocols segment-routing traffic-engineering database-import-protocol 'isis'
set protocols segment-routing traffic-engineering segment-list 'PREFIX-PATH' index '0' nai prefix ipv6 prefix-identifier '2001:db8:20::/64' algorithm strict-spf
""")


@pytest.mark.parametrize(
    "text",
    [
        "set protocols static route6 '2001:db8:100::/48' next-hop '2001:db8:1::2' segments '2001:db8:aaaa::7/2002::4/2002::3'\n",
        "set protocols static route6 '2001:db8:100::/48' interface 'eth2' segments '2001:db8:aaaa::7/2002::4'\n",
    ],
)
def test_srv6_static_route_next_hop_and_interface_round_trip(text):
    round_trip(text)


@pytest.mark.parametrize(
    "suffix",
    ["", " node-protection", " node-protection link-fallback"],
)
@pytest.mark.parametrize("level", ["level-1", "level-2"])
def test_ti_lfa_variants_round_trip(level, suffix):
    text = (
        "set protocols isis net '49.0001.1920.0200.2010.00'\n"
        "set protocols isis interface 'eth1' network point-to-point\n"
        f"set protocols isis interface 'eth1' fast-reroute ti-lfa {level}{suffix}\n"
    )
    round_trip(text)


@pytest.mark.parametrize(
    "text",
    [
        "set protocols isis segment-routing global-block low-label-value '24000'\n",
        "set protocols isis segment-routing global-block low-label-value '16000'\nset protocols isis segment-routing global-block high-label-value '90000'\n",
        "set protocols isis net '49.0001.1920.0200.2010.00'\nset protocols isis segment-routing local-block low-label-value '16000'\nset protocols isis segment-routing local-block high-label-value '17000'\n",
        "set protocols segment-routing traffic-engineering segment-list 'EMPTY'\n",
        "set protocols segment-routing traffic-engineering segment-list 'BAD' index '4' nai adjacency ipv4 source-identifier '192.0.2.1'\n",
        "set protocols static route6 '2001:db8:100::/48' next-hop '2001:db8:1::2' segments '192.0.2.1'\n",
        "set protocols isis net '49.0001.1920.0200.2010.00'\nset protocols isis interface 'eth1' network point-to-point\nset protocols isis interface 'eth1' fast-reroute ti-lfa level-2 link-fallback\n",
        "set protocols isis segment-routing made-up value '1'\n",
        "set protocols isis segment-routing prefix '192.0.2.60/32' index value '60'\nset protocols isis segment-routing prefix '192.0.2.60/32' index explicit-null\nset protocols isis segment-routing prefix '192.0.2.60/32' index no-php-flag\n",
        "set protocols static route6 '2001:db8:100::/48' interface 'bad interface' segments '2001:db8:aaaa::7'\n",
    ],
)
def test_invalid_values_or_context_rejected(text):
    with pytest.raises(ConfigError):
        round_trip(text)


def test_generic_isis_settings_remain_owned_by_existing_projection():
    candidate = parse(
        "vyos",
        "set protocols isis net '49.0001.1920.0200.2010.00'\nset protocols isis metric-style wide\n",
    )
    device = candidate["opennv-rosetta:device"]
    assert "vyos-segment" not in device
    assert device["routing"]["isis-process"][0]["metric-style"] == "wide"


def test_other_native_profile_rejects_vyos_segment_paths():
    with pytest.raises(ConfigError):
        parse(
            "iosxe",
            "set protocols segment-routing traffic-engineering database-import-protocol isis\n",
        )


def test_python_validator_rejects_unknown_or_malformed_typed_rows():
    invalid = [
        {"profile": "vyos", "surprise": True},
        {"profile": "vyos", "global-block": {"low-label-value": True, "high-label-value": 20000}},
        {
            "profile": "vyos",
            "segment-list": [{"name": "L", "segment": [{"index": True, "mpls-label": 16001}]}],
        },
        {
            "profile": "vyos",
            "srv6-static-route": [
                {
                    "destination": "2001:db8::/32",
                    "via-kind": "unexpected",
                    "via": "eth1",
                    "segments": ["2001:db8::1"],
                }
            ],
        },
    ]
    for row in invalid:
        with pytest.raises(ConfigError):
            validate(row)


def test_review_flags_cover_vyos_segment_operational_dependencies():
    native = "set protocols static route6 '2001:db8:100::/48' next-hop '2001:db8:1::2' segments '2001:db8:aaaa::7/2002::4'\n"
    issues = check_device("vyos", native).candidate.issues
    assert "vyos-srv6-static-route-sid-reachability-review-required" in issues


def test_review_flags_cover_each_segment_routing_family():
    native = """set protocols isis net '49.0001.1920.0200.2010.00'
set protocols isis interface 'eth1' network point-to-point
set protocols isis segment-routing global-block low-label-value '16000'
set protocols isis segment-routing global-block high-label-value '23999'
set protocols isis segment-routing prefix '192.0.2.60/32' index value '60'
set protocols segment-routing traffic-engineering database-import-protocol 'isis'
set protocols segment-routing traffic-engineering segment-list 'LAB-PATH' index '10' mpls label '16010'
set protocols static route6 '2001:db8:100::/48' next-hop '2001:db8:1::2' segments '2001:db8:aaaa::7/2002::4'
set protocols isis interface 'eth1' fast-reroute ti-lfa level-1 node-protection
"""
    issues = check_device("vyos", native).candidate.issues
    assert {
        "vyos-sr-mpls-label-plan-and-underlay-review-required",
        "vyos-sr-te-ted-and-segment-list-review-required",
        "vyos-srv6-static-route-sid-reachability-review-required",
        "vyos-ti-lfa-interface-and-failure-testing-review-required",
    } <= set(issues)


def test_vyos_segment_research_roundtrip():
    import json
    from pathlib import Path

    wanted = {
        "vyos-sr-isissrgb-basic",
        "vyos-sr-isissrgb-low-range",
        "vyos-sr-isis-srlb-separated",
        "vyos-sr-isis-prefix-index-null",
        "vyos-sr-isis-prefix-absolute-no-php",
        "vyos-sr-te-label-list",
        "vyos-sr-te-single-label-list",
        "vyos-sr-te-adjacency-v4",
        "vyos-sr-te-adjacency-v6",
        "vyos-sr-te-prefix-v4-spf",
        "vyos-sr-te-prefix-v6-strict",
        "vyos-srv6-static-next-hop",
        "vyos-srv6-static-interface",
        "vyos-isis-tilfa-level1-link",
        "vyos-isis-tilfa-level2-node",
        "vyos-isis-tilfa-level2-fallback",
    }
    rows = [
        r
        for r in json.loads((Path(__file__).parents[2] / "fixtures/research/vyos.json").read_text())
        if r["id"] in wanted
    ]
    assert {row["id"] for row in rows} == wanted
    for row in rows:
        assert parse("vyos", row["native"]) == parse(
            "vyos", translate("vyos", parse("vyos", row["native"]))
        )


def test_vyos_commit_prerequisites_and_inclusive_srgb_endpoint():
    # VyOS protocols_isis.py requires an interface to commit and checks
    # prefix indices against high - low. Preserve isolated parser fragments.
    base = (
        "set protocols isis net 49.0001.1920.0200.2010.00\n"
        "set protocols isis segment-routing global-block low-label-value 16000\n"
        "set protocols isis segment-routing global-block high-label-value 23999\n"
    )
    prefix = "set protocols isis segment-routing prefix 192.0.2.60/32 index "
    cli = base + prefix + "value 7999\n"
    round_trip(cli)
    assert "vyos-isis-routing-interface" in {
        i.code for i in check_device("vyos", cli).candidate.unresolved
    }
    full = (
        "set interfaces ethernet eth0 address 192.0.2.60/32\nset protocols isis interface eth0 passive\n"
        + cli
    )
    assert "vyos-isis-routing-interface" not in {
        i.code for i in check_device("vyos", full).candidate.unresolved
    }
    for value in ("value 8000", "explicit-null", "no-php-flag"):
        with pytest.raises(ConfigError):
            parse("vyos", base + prefix + value + "\n")
