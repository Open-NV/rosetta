"""Exercise the narrow, global-only EOS RIPv2 agreement profile."""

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
