"""End-to-end regression cases for shared CLI submodes and trust boundaries."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.references import check_references

ROOT_DIR = Path(__file__).parents[2]


def source(profile, case_id, collection="research"):
    records = json.loads((ROOT_DIR / "fixtures" / collection / f"{profile}.json").read_text())
    return next(c["native"] for c in records if c["id"] == case_id)


FLEX = (ROOT_DIR / "lab/c8000v/flex.cfg").read_text()
SNOOP = source("iosxr", "iosxr-dhcp-snooping-bridge-domain") + "\n"
TUNNEL = source("nxos", "nxos-n7k-rsvp-te-dynamic-tunnel", "hardware")
PD = source("iosxe", "iosxe-dhcpv6-delegate-48")


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_an_ike_policy_and_two_pool_families_do_not_establish_a_tunnel(platform):
    check = check_device(platform, FLEX, readback=FLEX.replace("db8", "DB8"))
    assert check.candidate.round_trip and check.readback.round_trip
    assert check.candidate.issues == (
        "flexvpn-pool-allocation-identity-and-routing-review-required",
    )
    assert not check.passed_offline_checks
    model = parse(platform, FLEX)
    assert parse(platform, translate(platform, model)) == model
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", model)
    with pytest.raises(ConfigError):
        translate("ios" if platform == "iosxe" else "iosxe", model)


@pytest.mark.parametrize("native", [FLEX + PD, PD + FLEX])
def test_ipv6_pool_ownership_is_decided_by_references(native):
    candidate = parse("iosxe", native)
    assert candidate[ROOT]["dhcpv6"]["local-pool"][0]["name"] == "LAB-PD"
    assert [pool["name"] for pool in candidate[ROOT]["flexvpn"]["pool"]] == ["LAB-RA", "LAB-V6"]
    output = translate("iosxe", candidate)
    assert output.count("ipv6 local pool ") == 2
    assert parse("iosxe", output) == candidate
    assert "flexvpn" not in parse("iosxe", PD)[ROOT]


@pytest.mark.parametrize(
    "bad",
    [
        FLEX + PD.replace("LAB-PD", "LAB-V6"),
        FLEX + PD.replace("2001:db8:2200::/40", "2001:db8:400::/40"),
        FLEX
        + "ip local pool CLIENTS 192.0.2.110 192.0.2.125\ncrypto ikev2 authorization policy PAIR\n pool CLIENTS\n",
        FLEX.replace(" pool LAB-RA\n", " pool LAB-V6\n"),
        FLEX.replace(" ipv6 pool LAB-V6\n", " ipv6 pool OTHER\n"),
        FLEX + "crypto ikev2 authorization policy LAB-REMOTE\n pool LAB-RA\n",
        FLEX + "crypto ikev2 authorization policy EMPTY\n",
        FLEX + " password PRIVATE-CANARY\n",
    ],
)
def test_ambiguous_or_incomplete_authorization_fails_closed(bad):
    with pytest.raises(ConfigError) as err:
        parse("iosxe", bad)
    assert "PRIVATE-CANARY" not in str(err.value)


def test_bridge_ac_requires_transport_and_does_not_infer_trust_from_name():
    missing = check_references(parse("iosxr", SNOOP))
    assert [(r.code, r.item) for r in missing] == [
        ("xr-snoop-ethernet-l2transport", 1),
        ("xr-snoop-ethernet-l2transport", 2),
    ]
    with pytest.raises(ConfigError):
        parse("iosxr", SNOOP.replace("  trusted\n", ""))
    with pytest.raises(ConfigError):
        parse("iosxr", "interface HundredGigE0/0/0/0\n ipv4 address 192.0.2.1/24\n" + SNOOP)
    with pytest.raises(ConfigError):
        parse("iosxr", SNOOP.replace("HundredGigE0/0/0/1", "hundredgige0/0/0/0"))
    native = "".join(f"interface HundredGigE0/0/0/{n} l2transport\n!\n" for n in range(2)) + SNOOP
    check = check_device("iosxr", native)
    assert check.candidate.round_trip and not check.candidate.unresolved
    assert check.candidate.issues == ("xr-dhcp-snoop-trust-direction-and-platform-review-required",)
    assert not check.passed_offline_checks


def test_multiple_xr_dhcp_services_keep_one_parent_and_disjoint_names():
    server = """pool vrf default ipv4 ALLOC
 network 192.0.2.0/24 default-router 192.0.2.1
dhcp ipv4
 profile ALLOCATION server
  pool ALLOC
"""
    text = server + SNOOP.removeprefix("dhcp ipv4\n")
    candidate = parse("iosxr", text)
    output = translate("iosxr", candidate)
    assert output.splitlines().count("dhcp ipv4") == 1
    assert parse("iosxr", output) == candidate
    with pytest.raises(ConfigError):
        parse("iosxr", text.replace("ALLOCATION", "LAB-TRUSTED"))


def test_n7k_te_leaves_regular_features_and_link_settings_intact():
    ordinary = parse("nxos", "feature ospf\nfeature ospfv3\n")
    assert set(ordinary[ROOT]) == {"system"}
    missing = check_references(parse("nxos", TUNNEL))
    assert {item.code for item in missing} == {
        "nx-te-router-id-loopback",
        "nx-te-unnumbered-loopback",
        "nx-te-routed-ethernet",
    }
    supplied = TUNNEL.replace(
        "router ospf 100",
        "interface loopback0\n ip address 198.51.100.1/32\nrouter ospf 100\n  router-id 198.51.100.1",
    ).replace(
        "interface ethernet 2/1",
        "interface Ethernet2/1\n  no switchport\n  ip address 192.0.2.5/30",
    )
    check = check_device("nxos", supplied)
    assert check.candidate.round_trip and not check.candidate.unresolved
    assert check.candidate.issues == ("n7k-rsvp-te-line-card-igp-and-reservations-review-required",)
    with pytest.raises(ConfigError):
        parse("nxos", supplied.replace("no switchport\n  ip address 192.0.2.5/30", "switchport"))
    with pytest.raises(ConfigError):
        parse("nxos", TUNNEL.replace("feature ospf\n", ""))
    with pytest.raises(ConfigError):
        parse(
            "nxos",
            TUNNEL.replace(
                "  mpls traffic-eng router-id", "router ospf 200\n  mpls traffic-eng router-id"
            ),
        )


def test_eos_declares_resources_without_activation():
    text = source("eos", "eos-extension-repository-described") + source(
        "eos", "eos-guest-kvm-definition"
    )
    check = check_device("eos", text)
    assert check.candidate.round_trip
    assert set(check.candidate.issues) == {
        "eos-extension-repository-source-trust-review-required",
        "eos-extension-repository-ceos-4-35-8m-syntax-review-required",
        "eos-kvm-platform-image-and-capacity-review-required",
    }
    model = parse("eos", text)
    assert model[ROOT]["eos-packages"]["virtual-machine"][0]["memory-size"] == "536870912"
    for bad in (
        text + "   enable\n",
        text.replace("repo.example", "repo..example"),
        text.replace("tools/", "tools/?"),
    ):
        with pytest.raises(ConfigError):
            parse("eos", bad)


@pytest.mark.parametrize("short", [False, True])
def test_vyos_certificate_and_group_boundaries(short):
    name = (
        "vyos-remote-access-ikev2-x509-ethernet"
        if short
        else "vyos-ikev2-client-and-server-certificates"
    )
    text = source("vyos", name)
    expected = {"external-ca", "external-certificate"}
    if short:
        expected.update({"ikev2-group", "esp-group"})
    parsed = parse("vyos", text)
    assert {i.code for i in check_references(parsed)} == {
        "vyos-remote-access-" + kind for kind in expected
    }
    report = check_device("vyos", text)
    assert report.candidate.round_trip and not report.passed_offline_checks
    assert (
        "vyos-remote-access-client-authentication-unspecified" in report.candidate.issues
    ) == short
    missing = parse("vyos", text.partition("\n")[2])
    assert "vyos-remote-access-local-address" in {i.code for i in check_references(missing)}


@pytest.mark.parametrize("phase", ["webproxy", "ipoe"])
def test_vyos_service_ethernet_references_and_delete_guard(phase):
    text = (ROOT_DIR / f"lab/vyos/{phase}/candidate.set").read_text()
    report = check_device("vyos", text)
    assert report.candidate.round_trip and not report.passed_offline_checks
    assert not check_references(parse("vyos", text))
    missing = parse("vyos", text.partition("\n")[2])
    code = "vyos-ipoe-interface" if phase == "ipoe" else "vyos-webproxy-local-address"
    assert [i.code for i in check_references(missing)] == [code]
    feature = "ipoe-server" if phase == "ipoe" else "webproxy"
    with pytest.raises(ConfigError):
        parse("vyos", text + f"delete service {feature}\n")


def test_all_vyos_edge_cases_match_pinned_paths_in_both_directions():
    from opennv_rosetta.vyos_paths import require_valid

    tested = set()
    for collection in ("typed", "research"):
        records = json.loads((ROOT_DIR / f"fixtures/{collection}/vyos.json").read_text())
        for row in records:
            text = row["native"]
            if not any(
                term in text
                for term in (
                    "set service ipoe-server ",
                    "set service webproxy ",
                    "set vpn ipsec remote-access ",
                )
            ):
                continue
            tested.add(row["id"])
            require_valid(text)
            model = parse("vyos", text)
            rendered = translate("vyos", model)
            require_valid(rendered)
            assert parse("vyos", rendered) == model
    assert {"ipoe-local-multi-range", "webproxy-listener-8080", "x509vpn-ipv6"} <= tested


@pytest.mark.parametrize("phase", ["webproxy", "ipoe"])
def test_service_phase_reaches_the_config_only_guest_runner(phase):
    lab = ROOT_DIR / "lab/vyos"
    commands = (lab / "run-container.sh").read_text()
    groups = [line.strip()[:-1].split("|") for line in commands.splitlines() if line.endswith(")")]
    target = [group for group in groups if phase in group]
    assert len(target) == 1 and "edge-services" in target[0]
    assert "forwarding" not in target[0]
    console = (lab / "run-vyos-config.exp").read_text()
    assert (
        sum(
            "edge-services" in line and phase in line.partition("in {")[2].split()
            for line in console.splitlines()
        )
        == 2
    )


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "discovery", ["ip nbar protocol-discovery", "no ip nbar protocol-discovery"]
)
def test_discovery_preserves_routed_port_and_refuses_other_targets(platform, discovery):
    text = f"interface GigabitEthernet0/2\n description Transit\n ip address 192.0.2.1 255.255.255.0\n {discovery}\n!"
    model = parse(platform, text)
    assert model[ROOT]["interfaces"]["interface"][0]["config"]["nbar-protocol-discovery"] is (
        not discovery.startswith("no ")
    )
    assert not check_device(platform, text).passed_offline_checks
    rendered = translate(platform, model)
    assert rendered.count("interface GigabitEthernet0/2") == 1
    assert parse(platform, rendered) == model
    for other in ("iosxe_sdwan", "nxos", "iosxr", "eos", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            translate(other, model)


@pytest.mark.parametrize("name", ["eos-mvpn-rsvp-p2mp", "eos-dci-multidomain-vrf"])
def test_eos_interconnect_never_drops_an_incomplete_vrf_or_unrelated_bgp_child(name):
    text = source("eos", name).rstrip() + "\n"
    model = parse("eos", text)
    assert check_references(model)
    assert parse("eos", translate("eos", model)) == model
    assert not check_device("eos", text).passed_offline_checks
    with pytest.raises(ConfigError):
        parse("eos", text + "   vrf SECOND\n      rd 64512:999\n")
    with pytest.raises(ConfigError):
        parse("eos", text.replace("router bgp 64512", "router bgp 64512\n   router-id 192.0.2.44"))
    with pytest.raises(ConfigError):
        translate("iosxe", model)


def test_xr_ike_local_reference_and_malformed_inputs():
    text = source("iosxr", "iosxr-ncs540-ikev2-global-policy")
    assert [i.code for i in check_references(parse("iosxr", text))] == ["xr-ike-local-address"]
    port = "interface GigabitEthernet0/0/0/1\n ipv4 address 198.51.100.1 255.255.255.0\n!\n"
    model = parse("iosxr", port + text)
    assert not check_references(model)
    assert not check_device("iosxr", port + text).passed_offline_checks
    assert parse("iosxr", translate("iosxr", model)) == model
    for original, bad in [
        ("dh-group 20", "dh-group 020"),
        ("dh-group 20", "dh-group +20"),
        ("198.51.100.1", "0.0.0.0"),
        ("198.51.100.1", "224.0.0.2"),
        ("198.51.100.1", "255.255.255.255"),
    ]:
        with pytest.raises(ConfigError):
            parse("iosxr", text.replace(original, bad))
    with pytest.raises(ConfigError):
        parse("iosxr", source("iosxr", "iosxr-ikev2-profile-outline"))


@pytest.mark.parametrize(
    "phase,candidate_sha,readback_sha",
    [
        (
            "webproxy",
            "b4aa6d783d4c77181d2ec28cc0a3b41d667be843c2a6cc566223fc8ac46e56eb",
            "84782664122e35516ff4dad1ac866f8057b1ce996a18b194e1cb4c1cee05c4b1",
        ),
        (
            "ipoe",
            "c1dbd1204eae9b7238b29fffa41a12c59dd244e02c76d9a62d8dcc372a873d42",
            "a1a95b32a4ac6c9ba0275692ddd4ad9088895232048d468c513b281b9b6f1a08",
        ),
    ],
)
def test_vyos_service_lab_evidence(phase, candidate_sha, readback_sha):
    import hashlib
    import shlex

    lab = ROOT_DIR / "lab/vyos" / phase
    out = ROOT_DIR / "fixtures/captures/vyos" / phase
    prior = {"trial-1.json"} if phase == "ipoe" else set()
    assert {f.name for f in out.iterdir()} == prior | {
        "candidate.set",
        "running-readback.set",
        "vyos-iso.sha256",
        "vyos-iso-verification.txt",
        "provenance.json",
    }
    meta = json.loads((out / "provenance.json").read_text())
    assert meta["guest_version"] == "VyOS 2026.12.24-0014-rolling"
    assert meta["container_limits"] == {"cpus": 1, "memory_gib": 3, "network": "none"}
    assert meta["guest_resources"]["vcpus"] == 1
    assert meta["minisign_verified"] is meta["commit_readback_confirmed"] is True
    assert meta["raw_transcript_removed_after_sanitization"] is True
    assert meta["traffic_generated"] is False and meta["phase"] == phase
    assert meta["iso_sha256"] == "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
    assert (out / "vyos-iso.sha256").read_text().split() == [
        meta["iso_sha256"],
        "/inputs/" + meta["iso_filename"],
    ]
    candidate = (out / "candidate.set").read_bytes()
    readback = (out / "running-readback.set").read_bytes()
    assert candidate == (lab / "candidate.set").read_bytes()
    assert hashlib.sha256(candidate).hexdigest() == candidate_sha == meta["candidate_sha256"]
    assert hashlib.sha256(readback).hexdigest() == readback_sha
    first = [tuple(shlex.split(line)) for line in candidate.decode().splitlines()]
    second = [tuple(shlex.split(line)) for line in readback.decode().splitlines()]
    assert len(first) == len(set(first)) == meta["candidate_statement_count"]
    assert len(second) == len(set(second)) == meta["readback_statement_count"]
    if phase == "webproxy":
        assert len(first) == 4 and set(first) == set(second)
        assert not meta["proxy_behavior_asserted"] and not meta["forwarding_asserted"]
    else:
        assert len(first) == 12 and meta["interface_presence_read_back"] is True
        assert not meta["dhcp_discover_sent"] and not meta["session_asserted"]
        assert not meta["subscriber_forwarding_asserted"]
        assert set(second) - set(first) <= {tuple("set service ipoe-server interface eth0".split())}
        allowed = {
            tuple(("set service ipoe-server " + line).split())
            for line in (
                "authentication mode local",
                "interface eth0 mode l2",
                "interface eth0 network shared",
                "interface eth0 start-session dhcp",
            )
        }
        parent = tuple(
            "set service ipoe-server authentication interface eth0 mac 02:00:00:00:00:10".split()
        )
        assert meta["mac_parent_represented_by_children"] == (parent not in second)
        children = [t for t in first if t[: len(parent)] == parent and t != parent]
        assert len(children) == 3 and set(children) <= set(second)
        assert set(first) - set(second) - {parent} <= allowed
        previous = json.loads((out / "trial-1.json").read_text())
        assert previous["evidence"] == "local-incomplete" and not previous["readback_verified"]
        assert previous["input_sha256"]["lab/vyos/ipoe/candidate.set"] == candidate_sha
    model = parse("vyos", candidate.decode())
    assert model == parse("vyos", readback.decode()) == parse("vyos", translate("vyos", model))
    review = check_device("vyos", candidate.decode(), readback=readback.decode())
    assert review.candidate.round_trip and review.readback.round_trip
    assert not review.passed_offline_checks


@pytest.mark.parametrize("host", ["0.0.0.0", "127.0.0.1", "224.0.0.1", "255.255.255.255"])
def test_fixed_ipoe_address_requires_unicast_even_without_gateway(host):
    text = source("vyos", "vyos-ipoe-local-shared-ethernet")
    without_gateway = "\n".join(line for line in text.splitlines() if "gateway-address" not in line)
    parse("vyos", without_gateway)
    with pytest.raises(ConfigError):
        parse("vyos", without_gateway.replace("192.0.2.50", host))


@pytest.mark.parametrize("invalid", ["192.0.2.0/24", "192.0.2.255/24", "224.0.0.1/24"])
def test_ipoe_gateway_cannot_be_network_broadcast_or_multicast(invalid):
    text = source("vyos", "vyos-ipoe-local-shared-ethernet")
    with pytest.raises(ConfigError):
        parse(
            "vyos", text.replace("gateway-address '192.0.2.1/24'", f"gateway-address '{invalid}'")
        )


@pytest.mark.parametrize("address", ["198.51.100.15", "2001:db8:100::1", "224.0.0.1", "::"])
def test_remote_listener_requires_unicast_outside_client_pools(address):
    text = source("vyos", "vyos-ikev2-client-and-server-certificates")
    with pytest.raises(ConfigError):
        parse("vyos", text.replace("local-address '192.0.2.1'", f"local-address '{address}'"))


@pytest.mark.parametrize(
    "family,prefix,base",
    [(4, "198.51.100.0/24", "198.51.100."), (6, "2001:db8:100::/64", "2001:db8:100::")],
)
def test_remote_listener_cannot_use_the_start_interior_or_end_of_a_client_range(
    family, prefix, base
):
    source_cfg = source("vyos", "vyos-ikev2-client-and-server-certificates")
    pool = f"set vpn ipsec remote-access pool RA-POOL-V{family}"
    candidate = source_cfg.replace(
        f"{pool} prefix '{prefix}'",
        f"{pool} range start '{base}10'\n{pool} range stop '{base}20'",
    )
    assert candidate != source_cfg

    def with_listener(suffix):
        return candidate.replace("local-address '192.0.2.1'", f"local-address '{base}{suffix}'")

    for suffix in ("10", "15", "20"):
        with pytest.raises(ConfigError):
            parse("vyos", with_listener(suffix))
    for suffix in ("9", "21"):
        model = parse("vyos", with_listener(suffix))
        assert parse("vyos", translate("vyos", model)) == model
