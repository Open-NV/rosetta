"""Read-only WireGuard template boundaries. Test values are reference labels only."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.vyos_paths import require_valid
from opennv_rosetta.wireguard_pair import check_wireguard_pair

ROWS = {
    c["id"].removeprefix("vyos-wireguard-"): c["native"]
    for c in json.loads(
        (Path(__file__).resolve().parents[2] / "fixtures/research/vyos.json").read_text()
    )
    if c["id"].startswith("vyos-wireguard-")
}
LEFT = ROWS["v4-fixed-east"]
RIGHT = ROWS["v4-fixed-west"]


@pytest.mark.parametrize("slug", sorted(ROWS))
def test_template_roundtrips_and_requires_external_material(slug):
    native = ROWS[slug]
    model = parse("vyos", native)
    link = model[ROOT]["vyos-wireguard"]["interface"][0]
    assert link["private-key-reference"].startswith("LAB_WG_")
    assert "private-key" not in link
    rendered = translate("vyos", model)
    assert require_valid(rendered).valid
    assert parse("vyos", rendered) == model
    report = check_device("vyos", native, readback=rendered)
    assert report.candidate.round_trip and not report.passed_offline_checks
    assert "vyos-wireguard-external-private-key" in {
        item.code for item in report.candidate.unresolved
    }
    assert "LAB_WG_" not in repr(report)
    with pytest.raises(ConfigError):
        translate("iosxe", model)


@pytest.mark.parametrize("tag", ["PRIVATE_KEY", "PUBLIC_KEY", "PRESHARED_KEY"])
@pytest.mark.parametrize(
    "bad",
    [
        "UNSAFE_INPUT_SENTINEL",
        "${BAD_REFERENCE}",
        "${LAB_WG_BAD_KEY}",
        "${LAB_WG_PEER_PUBLIC_KEY};bad",
        "${LAB_WG_$(BAD)_PRIVATE_KEY}",
    ],
)
def test_never_echo_or_accept_key_values(tag, bad):
    native = ROWS["v6-fixed-east"]
    line = next(line for line in native.splitlines() if line.endswith(tag + "}"))
    raw = native.replace(line, line.rsplit(" ", 1)[0] + " " + bad)
    with pytest.raises(ConfigError) as exc:
        parse("vyos", raw)
    assert bad not in str(exc.value)
    report = check_device("vyos", raw)
    assert not report.passed_offline_checks and not report.candidate.round_trip
    assert bad not in repr(report)


@pytest.mark.parametrize(
    "before,after",
    [
        ("port 51001", "port 0"),
        ("port 51002", "port 65536"),
        ("port 51002", "port 0001"),
        ("persistent-keepalive 25", "persistent-keepalive 65536"),
        ("persistent-keepalive 25", "persistent-keepalive 0"),
        ("persistent-keepalive 25", "host-name example.net"),
        ("port 51002", "description 'no port here'"),
        ("address 192.0.2.2", "description 'no address here'"),
        ("address 192.0.2.2", "host-name malicious.example;no"),
        ("address 192.0.2.2", "address 0.0.0.0"),
        ("address 192.0.2.2", "address ff00::1"),
        ("peer WEST", "peer ../WEST"),
        ("allowed-ips 198.51.100.2/32", "allowed-ips 198.51.100.2/24"),
        ("allowed-ips 198.51.100.2/32", "description peer"),
        ("mtu 1400", "mtu 67"),
        ("mtu 1400", "mtu 16001"),
        ("mtu 1400", "max-dns-retry 16"),
        ("mtu 1400", "fwmark 4294967296"),
        ("mtu 1400", "description 'reject; unsafe'"),
        ("wg0", "wg00000000000000"),
        ("mtu 1400", "disable extra"),
        ("mtu 1400", "unknown value"),
    ],
)
def test_malformed_commands_fail_closed(before, after):
    assert before in LEFT
    with pytest.raises(ConfigError):
        parse("vyos", LEFT.replace(before, after))


def test_peers_cannot_share_an_exact_prefix_or_key_and_nested_prefixes_require_review():
    hub = ROWS["hub-spokes"]
    with pytest.raises(ConfigError):
        parse("vyos", hub.replace("192.0.2.3/32", "192.0.2.2/32"))
    with pytest.raises(ConfigError):
        parse("vyos", hub.replace("WEST_PUBLIC_KEY", "EAST_PUBLIC_KEY"))
    report = check_device("vyos", hub.replace("198.51.100.128/25", "198.51.100.0/24"))
    assert "vyos-wireguard-overlapping-peer-prefixes" in report.candidate.issues


def test_external_policy_and_vrf_reviews():
    unresolved = check_device("vyos", ROWS["staged-vrf"]).candidate.unresolved
    assert "vyos-wireguard-vrf" in {row.code for row in unresolved}
    default = check_device("vyos", ROWS["default-route"])
    assert "vyos-wireguard-default-route-and-recursion-review-required" in default.candidate.issues
    full = check_device("vyos", LEFT + "set firewall flowtable F interface wg0\n")
    assert "vyos-flowtable-interface" not in {row.code for row in full.candidate.unresolved}
    unresolved = check_device("vyos", LEFT + "set firewall flowtable F interface wg10\n")
    assert "vyos-flowtable-interface" in {row.code for row in unresolved.candidate.unresolved}


@pytest.mark.parametrize("mode", ["v4-fixed", "v6-fixed", "v4-roaming"])
def test_complete_pairs_with_review_conditions(mode):
    a, b = ROWS[mode + "-east"], ROWS[mode + "-west"]
    report = check_wireguard_pair(a, b)
    assert report == check_wireguard_pair(b, a)
    assert report.passed_pair_checks and len(report.reviews) == 3


@pytest.mark.parametrize(
    "before,after,issue",
    [
        ("port 51002", "port 51999", "remote-address-or-port-mismatch"),
        ("192.0.2.2/30", "192.0.2.5/30", "direct-ethernet-underlay-mismatch"),
        ("198.51.100.2/30", "198.51.100.1/30", "numbered-tunnel-endpoint-mismatch"),
        ("198.51.100.1/32", "198.51.100.3/32", "remote-tunnel-address-outside-allowed-prefixes"),
        ("198.51.100.1/32", "0.0.0.0/0", "local-or-underlay-address-in-allowed-prefixes"),
        ("EAST_PUBLIC_KEY", "NORTH_PUBLIC_KEY", "peer-key-reference-label-mismatch"),
        ("mtu 1400", "mtu 1500", "insufficient-underlay-mtu-for-template"),
        ("mtu 1400", "mtu 1350", "tunnel-mtu-mismatch"),
        ("mtu 1400", "disable", "endpoint-disabled"),
    ],
)
def test_pair_mismatches_are_redacted(before, after, issue):
    report = check_wireguard_pair(LEFT, RIGHT.replace(before, after))
    assert not report.passed_pair_checks and issue in report.issues
    assert not any(s in repr(report) for s in ("192.0.2.", "LAB_WG_", "wg0", "EAST"))


def test_pair_rejects_missing_roles_and_mismatched_optional_references():
    assert (
        "ambiguous-or-invalid-wireguard-template"
        in check_wireguard_pair(LEFT, "private bad command").issues
    )
    assert (
        "preshared-key-reference-mismatch"
        in check_wireguard_pair(
            ROWS["v6-fixed-east"],
            ROWS["v6-fixed-west"].replace("PAIR_PRESHARED_KEY", "ALT_PRESHARED_KEY"),
        ).issues
    )
    responder = ROWS["v4-roaming-west"]
    assert "missing-initiating-endpoint" in check_wireguard_pair(responder, responder).issues
