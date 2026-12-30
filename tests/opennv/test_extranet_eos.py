"""Exercise the EOS RIPv2 agreement profile with process-wide filters."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import check_device, parse, translate
from opennv_rosetta.extranet import check_extranet

ROOT = Path(__file__).parents[2]
FOLDER = ROOT / "docs/examples/extranet-eos"


def pair(tagged=False):
    suffix = "-tagged" if tagged else ""
    return tuple(
        (FOLDER / f"{name}{suffix}.{ext}").read_text()
        for name, ext in (("agreement", "json"), ("ios", "cfg"), ("eos", "cfg"))
    )


@pytest.mark.parametrize("tagged", [False, True])
def test_saved_agreement_and_round_trip(tagged):
    agreement, ios, eos = pair(tagged)
    examples = {
        c["id"]: c["native"] for c in json.loads((ROOT / "fixtures/research/eos.json").read_text())
    }
    assert eos == examples["eos-rip-extranet-host" + ("-tagged" if tagged else "")]
    assert check_device("eos", eos).candidate.issues == (
        "eos-rip-filter-precedence-and-match-review-required",
    )
    for cli in (eos, translate("eos", parse("eos", eos))):
        assert check_extranet(agreement, ios, cli).passed_agreement_checks


@pytest.mark.parametrize(
    "before,after",
    [
        ("ip routing\n", ""),
        ("no switchport", "switchport"),
        ("interface Loopback101", "interface Ethernet101"),
        ("interface Loopback101", "interface Loopback101.1"),
        ("network 203.0.113.1/32", "network 203.0.113.0/24"),
        ("network 192.0.2.0/30", "network 192.0.2.0/24"),
        ("network 203.0.113.1/32", ""),
        ("ip address 203.0.113.1/32", "ip address 203.0.113.1/31"),
        ("ip address 203.0.113.1/32", "ip address 203.0.113.2/32"),
        ("ip address 203.0.113.1/32\n no shutdown", "ip address 203.0.113.1/32\n shutdown"),
        ("router rip", "router rip vrf PARTNER"),
        ("timers 30 180 120", ""),
        ("distribute-list out route-map EOS-RIP-G-OUT", ""),
        (
            "distribute-list out route-map EOS-RIP-G-OUT",
            "distribute-list out route-map EOS-RIP-G-IN",
        ),
        (
            "distribute-list in route-map EOS-RIP-G-IN",
            "distribute-list in route-map EOS-RIP-G-IN Ethernet1",
        ),
        (
            "distribute-list in route-map EOS-RIP-G-IN",
            "distribute-list in route-map EOS-RIP-G-IN\n distribute-list out route-map EOS-RIP-G-OUT Ethernet1",
        ),
        ("route-map EOS-RIP-G-IN permit 10", "route-map EOS-RIP-G-IN deny 10"),
        ("match ip address prefix-list EOS-RIP-G-IN", "match ip address prefix-list EOS-RIP-G-OUT"),
        (
            "match ip address prefix-list EOS-RIP-G-IN",
            "match ip address prefix-list EOS-RIP-G-IN\n set metric 3",
        ),
        (
            "match ip address prefix-list EOS-RIP-G-IN",
            "match ip address prefix-list EOS-RIP-G-IN\nroute-map EOS-RIP-G-IN permit 20",
        ),
        ("permit 198.51.100.0/24", "permit 198.51.100.0/24 le 32"),
        ("permit 203.0.113.1/32", "permit 0.0.0.0/0 le 32"),
        ("permit 203.0.113.1/32", "deny 203.0.113.1/32"),
        (
            "permit 203.0.113.1/32",
            "permit 203.0.113.1/32\nip prefix-list EXTRA seq 10 permit 203.0.113.2/32",
        ),
        (
            "router rip",
            "interface Ethernet2\n no switchport\n ip address 198.18.0.1/30\n no shutdown\nrouter rip",
        ),
    ],
)
def test_no_extra_links_unfiltered_peers_or_policy_leaks(before, after):
    a, ios, eos = pair()
    assert eos.count(before) == 1
    result = check_extranet(a, ios, eos.replace(before, after))
    assert not result.passed_agreement_checks
    assert any(x.startswith("right-") for x in result.issues)


@pytest.mark.parametrize(
    "before,after",
    [
        ("interface Ethernet1\n no switchport\n no shutdown\n", ""),
        ("no switchport", "no switchport\n ip address 192.0.2.5/30"),
        ("encapsulation dot1q vlan 217", "encapsulation dot1q vlan 999"),
        ("encapsulation dot1q vlan 217", ""),
        ("Ethernet1.310", "Ethernet2.310"),
        ("Ethernet1.310", "Ethernet1.217"),
    ],
)
def test_eos_parent_and_tag_both_checked(before, after):
    a, ios, eos = pair(True)
    assert before in eos
    assert not check_extranet(a, ios, eos.replace(before, after)).passed_agreement_checks


def test_two_loopbacks_must_match_export_and_peer_policy_independently():
    a, ios, eos = pair()
    agreement = json.loads(a)
    agreement["right"]["export"].append("203.0.113.2/32")
    added = json.dumps(agreement)
    expanded = (
        "interface Loopback102\n ip address 203.0.113.2/32\n no shutdown\n"
        "ip prefix-list EOS-RIP-G-OUT seq 20 permit 203.0.113.2/32\n"
        + eos.replace("router rip\n", "router rip\n network 203.0.113.2/32\n")
    )
    remote = "ip prefix-list ACCEPT-REMOTE seq 10 permit 203.0.113.2/32\n" + ios
    assert check_extranet(added, remote, expanded).passed_agreement_checks
    assert not check_extranet(added, ios, expanded).passed_agreement_checks
    assert not check_extranet(added, remote, eos).passed_agreement_checks
    assert not check_extranet(a, remote, expanded).passed_agreement_checks


def vrf_pair():
    return (
        (FOLDER / "agreement-tagged-vrf.json").read_text(),
        (FOLDER / "ios-tagged.cfg").read_text(),
        (FOLDER / "eos-tagged-vrf.cfg").read_text(),
    )


def test_eos_vrf_belongs_to_one_side_only():
    agreement, ios, eos = vrf_pair()
    for cfg in (eos, translate("eos", parse("eos", eos))):
        assert check_extranet(agreement, ios, cfg).passed_agreement_checks
        assert not check_extranet(pair(True)[0], ios, cfg).passed_agreement_checks
    other = json.loads(agreement)
    other["left"] = dict(
        other["right"], vrf="LOCAL", address="192.0.2.1/30", export=["198.51.100.1/32"]
    )
    remote = (
        eos.replace("PARTNER", "LOCAL")
        .replace("192.0.2.2", "192.0.2.1")
        .replace("203.0.113.1/32", "198.51.100.1/32")
        .replace("198.51.100.0/24", "203.0.113.1/32")
    )
    local = eos.replace("198.51.100.0/24", "198.51.100.1/32")
    assert check_extranet(json.dumps(other), remote, local).passed_agreement_checks
    assert not check_extranet(json.dumps(other), remote, eos).passed_agreement_checks


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("vrf instance PARTNER\n", ""),
        ("ip routing vrf PARTNER\n", ""),
        ("ip routing vrf PARTNER", "ip routing"),
        ("vrf PARTNER\n ip address 192", "ip address 192"),
        ("vrf PARTNER\n ip address 203", "ip address 203"),
        ("router rip vrf PARTNER", "router rip"),
        ("vrf PARTNER\n ip address 203", "vrf OTHER\n ip address 203"),
        ("interface Ethernet1\n", "interface Ethernet1\n vrf PARTNER\n"),
        (
            "ip routing vrf PARTNER",
            "ip routing vrf PARTNER\nvrf instance OTHER\nip routing vrf OTHER",
        ),
        ("network 192.0.2.0/30", "network 192.0.2.0/29"),
        ("vlan 217", "vlan 310"),
        ("198.51.100.0/24", "198.51.100.0/23 le 24"),
        ("in route-map EOS-RIP-G-IN\n", "in route-map EOS-RIP-G-IN Ethernet1\n"),
    ],
)
def test_vrf_cannot_mask_changed_routing_or_policy(old, new):
    agreement, ios, eos = vrf_pair()
    assert old in eos
    result = check_extranet(agreement, ios, eos.replace(old, new))
    assert not result.passed_agreement_checks
    assert all("PARTNER" not in code for code in result.issues)


@pytest.mark.parametrize(
    "value", [None, True, "", "default", "DEFAULT", "name space", "A" * 64, "A\nB"]
)
def test_bad_vrf_cannot_change_agreement_scope(value):
    text, ios, eos = vrf_pair()
    agreement = json.loads(text)
    agreement["right"]["vrf"] = value
    assert check_extranet(json.dumps(agreement), ios, eos).issues == ("invalid-agreement",)
    agreement["left"]["vrf"] = "PARTNER"
    del agreement["right"]["vrf"]
    assert check_extranet(json.dumps(agreement), ios, eos).issues == ("invalid-agreement",)
