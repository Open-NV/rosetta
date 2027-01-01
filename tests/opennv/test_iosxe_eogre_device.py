"""Autonomous IOS XE devices containing multiple Ethernet and routed tunnels."""

import json
from collections import defaultdict
from pathlib import Path

import pytest

from lab.c8000v.replay_eogre import replay, rows
from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta import iosxe_eogre as eogre
from opennv_rosetta.device_check import check_device
from opennv_rosetta.model import merge, validate
from opennv_rosetta.openconfig import to_openconfig
from opennv_rosetta.references import check_references

FIXTURES = Path(__file__).parents[2] / "fixtures"
CAPTURES = FIXTURES / "captures/iosxe/c8000v-eogre"
ROUTER = (FIXTURES / "supplements/iosxe-eogre-status/router.cfg").read_text()
FRAGMENTS = json.loads((FIXTURES / "supplements/iosxe-eogre.json").read_text())["cases"]
DEVICES = {
    r["id"].removeprefix("iosxe-device-eogre-"): r["native"]
    for r in json.loads((FIXTURES / "research/iosxe.json").read_text())
    if r["id"].startswith("iosxe-device-eogre-")
}


def ports(candidate):
    return {row["name"]: row["config"] for row in candidate[ROOT]["interfaces"]["interface"]}


def test_only_a_complete_pair_of_router_reads_supports_the_example():
    early = replay((CAPTURES / "trial-1/projection.txt").read_bytes())
    assert early["counts"] == {"matched": 32, "changed": 5}
    assert "interface Tunnel125" not in early["matched_tunnels"]
    final = replay((CAPTURES / "trial-6/projection.txt").read_bytes())
    assert final["counts"] == {"matched": 37}
    groups = defaultdict(list)
    for key, parent, command in rows():
        assert final["by_parent"][parent][key] == "matched"
        groups[parent].append(command)
    assert len(groups) == 9
    assert (
        ROUTER
        == DEVICES["trial-6"]
        == "".join(
            parent + "\n" + "".join(" " + command + "\n" for command in commands) + "!\n"
            for parent, commands in groups.items()
        )
    )
    device = parse("iosxe", ROUTER)
    expected = {row["native"].splitlines()[0]: row["expected"] for row in FRAGMENTS}
    assert len(ports(device)) == 9 and len(final["matched_tunnels"]) == 6
    for header in final["matched_tunnels"]:
        assert eogre.from_interface(ports(device)[header.split()[1]]) == expected[header]
    saved = translate("iosxe", device)
    assert saved.count("tunnel mode ethernet gre ") == 6
    assert saved.count("ip address dhcp") == 2
    report = check_device("iosxe", ROUTER, readback=saved)
    assert not report.candidate.unresolved and report.candidate.round_trip
    assert "iosxe-eogre-dhcp-lease-unverified" in report.candidate.issues
    assert "iosxe-eogre-endpoint-learning-and-forwarding-review-required" in report.candidate.issues
    assert not report.passed_offline_checks


@pytest.mark.parametrize("row", FRAGMENTS, ids=lambda row: row["id"])
def test_independent_model_survives_device_conversion(row):
    raw = DEVICES[row["id"].removeprefix("iosxe-eogre-")]
    candidate = parse("iosxe", raw)
    tunnel = ports(candidate)[row["native"].splitlines()[0].split()[1]]
    assert eogre.from_interface(tunnel) == row["expected"]
    assert not check_references(candidate)
    assert parse("iosxe", translate("iosxe", candidate)) == candidate


@pytest.mark.parametrize(
    "key,source",
    [("gigabit-ipv4", "GigabitEthernet0/0/0"), ("ten-gigabit-ipv6", "TenGigabitEthernet0/1/0/3")],
)
def test_ethernet_sources_and_common_fields_survive_reordering(key, source):
    raw = DEVICES[key]
    prefix, slot = source.split("0", 1)
    raw = raw.replace("source " + source, "source " + prefix + " 0" + slot)
    lines = raw.strip().splitlines()
    mode = next(line for line in lines if "tunnel mode " in line)
    lines.remove(mode)
    lines.insert(-1, mode)
    candidate = parse("iosxe", "\n".join(lines) + "\n")
    tunnel = next(cfg for cfg in ports(candidate).values() if "iosxe-eogre" in cfg)
    assert tunnel["iosxe-eogre"]["source-interface"] == source
    assert (tunnel["description"], tunnel["enabled"], tunnel["mtu"]) == ("LAB-ETHERNET", True, 1420)
    assert not check_references(candidate)
    assert parse("iosxe", translate("iosxe", candidate)) == candidate


def test_mixed_tunnels_and_iosxe_only_rendering():
    candidate = parse("iosxe", DEVICES["mixed"])
    assert "ip-tunnel" in ports(candidate)["Tunnel777"]
    assert "iosxe-eogre" in ports(candidate)["Tunnel125"]
    assert parse("iosxe", translate("iosxe", candidate)) == candidate
    for platform in ("ios", "iosxe_sdwan", "nxos", "iosxr", "eos", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            translate(platform, parse("iosxe", ROUTER))
    with pytest.raises(ConfigError):
        to_openconfig(parse("iosxe", ROUTER), platform="iosxe")


@pytest.mark.parametrize(
    "extra",
    [
        " tunnel mode gre ip",
        " tunnel key 18",
        " tunnel vlan 17",
        " tunnel destination 192.0.2.87",
        " ip address dhcp",
        " switchport",
        " service-policy input MARK",
        "interface Tunnel120",
        "interface tunnel 120",
    ],
)
def test_unsupported_or_duplicate_fields_cannot_disappear(extra):
    with pytest.raises(ConfigError):
        parse("iosxe", ROUTER.replace(" tunnel vlan 120\n", " tunnel vlan 120\n" + extra + "\n"))


@pytest.mark.parametrize(
    "old,new,issue",
    [
        ("interface Loopback2\n", "interface Loopback2\n shutdown\n", "source-shutdown"),
        (
            "interface Loopback2\n",
            "interface Loopback2\n vrf forwarding LAB\n",
            "source-scope-review-required",
        ),
        (" ipv6 address 2001:DB8:2::2/128\n", "", "source-address-family-unconfirmed"),
        ("interface Loopback2\n", "interface Loopback3\n", "source-missing"),
        ("198.51.100.10 255.255.255.255", "198.51.100.11 255.255.255.255", "source-missing"),
        (
            "interface Loopback2\n",
            "interface Loopback8\n ip address 198.51.100.10 255.255.255.255\n!\ninterface Loopback2\n",
            "source-ambiguous",
        ),
    ],
)
def test_check_outer_transport_independently_of_inner_client(old, new, issue):
    raw = ROUTER.replace(old, new)
    result = check_device("iosxe", raw).candidate
    assert "iosxe-eogre-" + issue in result.issues
    if issue in {"source-missing", "source-ambiguous"}:
        assert "iosxe-eogre-" + issue in {r.code for r in check_references(parse("iosxe", raw))}


def test_overlap_uses_outer_address_even_with_different_source_spellings():
    raw = (
        ROUTER.replace("source 198.51.100.10", "source 198.51.100.2")
        .replace("key 17", "key 22")
        .replace("vlan 120", "vlan 125")
    )
    assert (
        "iosxe-eogre-overlapping-service-review-required"
        in check_device("iosxe", raw).candidate.issues
    )


def test_invalid_model_shapes_and_implicit_endpoint_replacement_fail():
    original = parse("iosxe", ROUTER)
    candidate = parse("iosxe", ROUTER.replace("tunnel key 17", "tunnel key 19"))
    with pytest.raises(ConfigError):
        merge(candidate, original)
    for changes in (
        {"source-interface": "Loopback10"},
        {"source-address": "2001:db8::1"},
        {"profile": "iosxe_sdwan"},
        {"vlan-id": 4095},
    ):
        bad = parse("iosxe", ROUTER)
        ports(bad)["Tunnel120"]["iosxe-eogre"].update(changes)
        with pytest.raises(ConfigError):
            validate(bad)
