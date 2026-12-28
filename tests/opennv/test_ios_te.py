import pytest

from opennv_rosetta import parse, translate
from opennv_rosetta.model import ConfigError


def test_ios_rsvp_explicit_and_dynamic_paths_round_trip():
    native = """mpls traffic-eng tunnels
ip explicit-path name EAST
 next-address strict 192.0.2.2
 next-address loose 192.0.2.6
interface GigabitEthernet0/0
 mpls traffic-eng tunnels
 ip rsvp bandwidth 20000
interface Tunnel10
 ip unnumbered Loopback0
 tunnel destination 192.0.2.9
 tunnel mode mpls traffic-eng
 tunnel mpls traffic-eng bandwidth 5000
 tunnel mpls traffic-eng path-option 1 explicit name EAST
 tunnel mpls traffic-eng path-option 20 dynamic
"""
    candidate = parse("ios", native)
    rendered = translate("ios", candidate)
    assert parse("ios", rendered) == candidate


def test_xe_sr_te_and_remote_lfa_round_trip():
    native = """segment-routing mpls
router ospf 10
 segment-routing mpls
 fast-reroute per-prefix remote-lfa area 0 tunnel mpls-ldp
interface Tunnel20
 tunnel mode mpls traffic-eng
 tunnel destination 198.51.100.20
 tunnel mpls traffic-eng path-option 1 dynamic segment-routing
"""
    candidate = parse("iosxe", native)
    assert parse("iosxe", translate("iosxe", candidate)) == candidate


@pytest.mark.parametrize("platform", ["eos", "iosxr", "iosxe_sdwan", "nxos"])
def test_other_profiles_rejected(platform):
    with pytest.raises(ConfigError):
        parse(platform, "mpls traffic-eng tunnels\n")


@pytest.mark.parametrize(
    "native",
    [
        "interface Serial0/0\n mpls traffic-eng tunnels\n",
        "router ospf 10\n segment-routing mpls\n",
        "interface Tunnel1\n tunnel mode mpls traffic-eng\n tunnel mpls traffic-eng path-option 1 explicit name MISSING\n",
        "segment-routing mpls\n",
    ],
)
def test_invalid_context_and_reference_rejected(native):
    with pytest.raises(ConfigError):
        parse("ios", native)


@pytest.mark.parametrize(
    "native",
    [
        "mpls traffic-eng tunnels\ninterface GigabitEthernet0/0\n mpls traffic-eng tunnels\n interface GigabitEthernet0/1\n",
        "mpls traffic-eng tunnels\ninterface Tunnel1\n tunnel mode mpls traffic-eng\n tunnel mpls traffic-eng path-option 1 dynamic\n tunnel mpls traffic-eng path-option 1 explicit name MISSING\n",
        "mpls traffic-eng tunnels\ninterface GigabitEthernet0/0\n mpls traffic-eng tunnels\n ip rsvp bandwidth 99999999\n",
    ],
)
def test_duplicate_or_invalid_path_state_rejected(native):
    with pytest.raises(ConfigError):
        parse("ios", native)


def test_ios_rejects_sr_te_even_when_global_sr_line_is_present():
    with pytest.raises(ConfigError):
        parse("ios", "segment-routing mpls\n")


def test_no_tunnel_or_process_capture_and_no_duplicate_headers():
    from opennv_rosetta import ROOT, check_device

    gre = "interface Tunnel88\n tunnel source Loopback1\n tunnel destination 192.0.2.2\n tunnel mode gre ip\n"
    assert "ios-te" not in parse("iosxe", gre)[ROOT]
    te = (
        "segment-routing mpls\n global-block 32000 39999\n"
        "router ospf 120\n router-id 192.0.2.120\n segment-routing mpls\n"
        " fast-reroute per-prefix enable area 0.0.0.7 prefix-priority high\n"
        " fast-reroute per-prefix remote-lfa area 7 tunnel mpls-ldp\n"
        "interface GigabitEthernet1\n description EXTRANET\n mpls traffic-eng tunnels\n ip rsvp bandwidth 12000\n"
        "interface Tunnel12\n ip unnumbered Loopback120\n tunnel destination 192.0.2.12\n"
        " tunnel mode mpls traffic-eng\n tunnel mpls traffic-eng autoroute announce\n"
        " tunnel mpls traffic-eng path-option 1 dynamic segment-routing\n"
    )
    native = gre + te
    data = parse("iosxe", native)
    rendered = translate("iosxe", data)
    assert parse("iosxe", rendered) == data
    assert [t["name"] for t in data[ROOT]["ios-te"]["tunnel"]] == ["Tunnel12"]
    for header in (
        "interface Tunnel88",
        "interface Tunnel12",
        "interface GigabitEthernet1",
        "router ospf 120",
    ):
        assert rendered.splitlines().count(header) == 1
    for target in ("ios", "iosxe_sdwan", "nxos", "iosxr", "eos", "vyos", "sonic"):
        with pytest.raises(ConfigError):
            translate(target, data)
    review = check_device("iosxe", native, readback=rendered)
    assert review.comparison == "equivalent-model"
    assert "ios-te-unnumbered-source" in {r.code for r in review.candidate.unresolved}
    assert "ios-te-reservations-labels-and-forwarding-review-required" in review.candidate.issues
    assert not review.passed_offline_checks


@pytest.mark.parametrize(
    "native",
    [
        "ip explicit-path name EAST\n next-address 192.0.2.1 strict\n",
        "interface Tunnel1\n tunnel mode mpls traffic-eng autoroute announce\n",
        "interface Tunnel1\n tunnel mode mpls traffic-eng\n tunnel source Loopback1\n",
        "interface Tunnel1\n tunnel mode mpls traffic-eng\n ip unnumbered Tunnel2\n",
        "interface Tunnel1\n tunnel mode mpls traffic-eng\n tunnel destination 192.0.2.1\n tunnel destination 192.0.2.2\n",
        "interface Tunnel1\n tunnel mode mpls traffic-eng\n tunnel mpls traffic-eng bandwidth 10\n tunnel mpls traffic-eng bandwidth 20\n",
        "interface Tunnel01\n tunnel mode mpls traffic-eng\n",
        "interface Tunnel1\n tunnel mode mpls traffic-eng\n tunnel mpls traffic-eng path-option 1 dynamic\n tunnel mpls traffic-eng path-option 1 dynamic segment-routing\n",
        "segment-routing global-block 16000 23999\n",
        "segment-routing mpls\n global-block 80000 60000\n",
        "segment-routing mpls\n global-block 15 60000\n",
        "segment-routing mpls\n global-block 16 1048576\n",
        "segment-routing mpls\n global-block 16000 21000\n segment-routing global-block 22000 23999\n",
        "router ospf 10\n segment-routing mpls\n segment-routing mpls\n",
    ],
)
def test_reject_lossy_te_combinations(native):
    with pytest.raises(ConfigError):
        parse("iosxe", native)


def test_partial_sr_requires_review_and_activation():
    from opennv_rosetta import check_device

    native = "router ospf 10\n segment-routing mpls\ninterface Tunnel2\n tunnel mode mpls traffic-eng\n tunnel mpls traffic-eng path-option 10 dynamic segment-routing\n"
    check = check_device("iosxe", native, readback=native)
    assert {r.code for r in check.candidate.unresolved} == {
        "ios-te-ospf-sr-activation",
        "ios-te-sr-activation",
    }
    for target in ("ios", "iosxe_sdwan"):
        with pytest.raises(ConfigError):
            translate(target, parse("iosxe", native))
