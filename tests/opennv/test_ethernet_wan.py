"""Scope of the active inventory, independent of upstream schema archives."""

import csv
import json
import re
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, check_device, parse, translate
from opennv_rosetta.model import PLATFORMS
from opennv_rosetta.references import check_references

BASE = Path(__file__).parents[2]
INVENTORY = BASE / "inventory"
FIXTURES = BASE / "fixtures"
OUT_OF_SCOPE = re.compile(
    r"vpn(?:/| )l2tp(?:/| )remote-access|pppoe|pagp|frame[ _-]?relay|\b(?:atm|hdlc|adsl|vdsl|dsl|ppp|cellular|wi-fi|isdn|sonet)\b"
    r"|\b(?:serial|atm|cellular|dialer|bri|pos|dot11radio)[0-9]|\bchannel-group \S+ mode (?:auto|desirable)\b",
    re.I,
)


def test_inventory_excludes_legacy_media_and_preserves_rip_and_ethernet():
    for name in [
        "features.psv",
        "virtual-evidence.psv",
        "research-map.psv",
        "schema/feature-selectors.psv",
        "schema/feature-paths.csv",
        "matrix.csv",
        "gaps.csv",
        "operations.md",
        "coverage.md",
        "hardware.md",
    ]:
        assert not OUT_OF_SCOPE.search((INVENTORY / name).read_text()), name
    rows = list(csv.DictReader((INVENTORY / "matrix.csv").read_text().splitlines()))
    for family in ("Ethernet WAN", "LACP", "RIP and RIPng"):
        coverage = [row for row in rows if row["feature"] == family]
        assert sorted(row["platform"] for row in coverage) == sorted(PLATFORMS)
        if family == "Ethernet WAN":
            assert all(row["typed_research"] for row in coverage)
        if family == "RIP and RIPng":
            assert all(
                row["typed_research"] or row["typed_vectors"]
                for row in coverage
                if row["platform"] != "sonic"
            )


@pytest.mark.parametrize(
    "collection",
    [path for path in sorted(FIXTURES.iterdir()) if path.is_dir() and not path.name.startswith(".")]
    + [BASE / "examples", BASE / "lab", BASE / "docs/examples"],
    ids=lambda path: path.relative_to(BASE).as_posix(),
)
def test_active_native_and_regression_examples_are_in_scope(collection):
    inspected = 0
    for path in collection.rglob("*"):
        if path.is_file() and path.suffix in {".json", ".cfg", ".set", ".conf", ".cli", ".ini"}:
            assert OUT_OF_SCOPE.search(path.read_text()) is None, path.relative_to(BASE)
            inspected += 1
    assert inspected > 0


def extranet(profile):
    rows = json.loads((FIXTURES / f"research/{profile}.json").read_text())
    native = next(row["native"] for row in rows if row["id"] == f"{profile}-rip-ethernet-extranet")
    model = parse(profile, native)
    assert not check_references(model)
    rendered = translate(profile, model)
    assert parse(profile, rendered) == model
    assert rendered.index("passive-interface default") < rendered.index(
        "no passive-interface Gigabit"
    )
    assert check_device(profile, native, readback=rendered).passed_offline_checks
    device = model[ROOT]
    (process,) = device["rip"]["rip-process"]
    (link,) = process["rip-interface"]
    assert process["version"] == 2 and process["auto-summary"] is False
    assert link["receive-version"] == link["send-version"] == "2"
    assert link["name"] == device["interfaces"]["interface"][0]["name"]
    assert {row["name"]: row["passive"] for row in process["rip-passive-interface"]} == {
        "default": True,
        link["name"]: False,
    }
    allowed = {}
    for policy in device["routing-policy"]["prefix-list"]:
        (rule,) = policy["rule"]
        assert rule == {"sequence": 10, "action": "permit", "prefix": rule["prefix"]}
        allowed[policy["name"]] = rule["prefix"]
    missing = native.replace("prefix PARTNER-IN in", "prefix UNDEFINED in")
    assert [issue.code for issue in check_references(parse(profile, missing))] == [
        "rip-prefix-list"
    ]
    assert not check_device(profile, native, readback=missing).passed_offline_checks
    return allowed[link["distribute-list-in"]], allowed[link["distribute-list-out"]]


def test_partner_route_filters_are_reciprocal_and_exact():
    assert extranet("ios") == ("203.0.113.0/24", "198.51.100.0/24")
    assert extranet("iosxe") == ("198.51.100.0/24", "203.0.113.0/24")


def test_sonic_wan_database_replay_and_vrf_membership():
    manifest = FIXTURES / "captures/sonic/campaigns/sonic-wan-6/manifest.json"
    records = json.loads(manifest.read_text())["cases"]
    assert len(records) == 6
    cases = {
        row["id"]: row["native"]
        for row in json.loads((FIXTURES / "research/sonic.json").read_text())
    }
    for record in records:
        assert record["status"] == "passed"
        source = cases[record["case_id"]]
        model = parse("sonic", source)
        assert model == parse("sonic", translate("sonic", model))
        if "partner" in record["case_id"]:
            (link,) = model[ROOT]["interfaces"]["interface"]
            assert link["config"]["vrf"] == "VrfPartner"
            assert not check_references(model)


def test_vyos_wan_capture_and_separate_rip_families():
    from opennv_rosetta.vyos_paths import require_valid

    folder = FIXTURES / "captures/vyos/wan"
    info = json.loads((folder / "provenance.json").read_text())
    assert info["phase"] == "wan"
    assert info["guest_version"] == "VyOS 2026.12.24-0014-rolling"
    assert info["iso_sha256"] == (folder / "vyos-iso.sha256").read_text().split()[0]
    assert info["minisign_verified"] and info["commit_readback_confirmed"]
    assert (
        info["readback_statement_count"] == 11 and info["raw_transcript_removed_after_sanitization"]
    )
    assert info["container_limits"] == {"cpus": 1, "memory_gib": 3, "network": "none"}
    assert not info["route_exchange_asserted"] and not info["tag_forwarding_asserted"]
    native = (folder / "candidate.set").read_text()
    observed = (folder / "running-readback.set").read_text()
    assert len(require_valid(native).commands) == len(require_valid(observed).commands) == 11
    check = check_device("vyos", native, readback=observed)
    assert check.passed_offline_checks and check.comparison == "equivalent-model"
    model = parse("vyos", observed)
    assert parse("vyos", translate("vyos", model)) == model
    device = model[ROOT]
    tagged = next(r["config"] for r in device["interfaces"]["interface"] if r["name"] == "eth0.410")
    assert tagged["dot1q"] == {"outer-id": 410}
    assert tagged["address"] == ["198.51.100.0/31", "2001:db8:410::1/127"]
    rows = {p["family"]: p for p in device["rip"]["rip-process"]}
    assert rows["ipv4"]["rip-interface"] == [
        {"name": "eth0.410", "send-version": "2", "receive-version": "2"}
    ]
    assert rows["ipv4"]["rip-network"] == [{"address": "198.51.100.0/31"}]
    assert rows["ipv6"]["rip-network"] == [{"address": "2001:db8:410::/127"}]
    assert {k: (p["timeout"], p["garbage-collection"]) for k, p in rows.items()} == {
        "ipv4": (195, 125),
        "ipv6": (205, 135),
    }
    for old, new in [("205", "195"), ("198.51.100.0", "198.51.100.2"), ("410", "411")]:
        assert not check_device(
            "vyos", native, readback=observed.replace(old, new)
        ).passed_offline_checks


def test_published_schema_indexes_and_vyos_trie_stay_in_scope():
    paths = sorted((INVENTORY / "schema").glob("*.csv"))
    assert len(paths) >= 7
    for path in [*paths, BASE / "opennv_rosetta/yang/vyos-paths.json"]:
        assert not OUT_OF_SCOPE.search(path.read_text()), path.name


@pytest.mark.parametrize(
    "source,path",
    [
        ("vpn_l2tp.xml.in", "vpn/l2tp/remote-access/default-pool"),
        ("Cisco-IOS-XE-frame-relay.yang", "native/interface/group"),
        ("Cisco-IOS-XE-atm.yang", "native/interface/other"),
        ("Cisco-IOS-XR-um-pppoe-cfg.yang", "interfaces/interface-preconfigure/key"),
        ("vendor.yang", "native/interface/Serial-subinterface/Serial"),
        ("vendor.yang", "native/group/ATM-ACRsubinterface"),
        ("vendor.yang", "native/link/pagp-flap"),
        ("vendor.yang", "native/link/only-frame-relay"),
        ("vendor.yang", "native/interface/Cellular/async/mode"),
        ("sync.xml.in", "service/config-sync/section/interfaces/pppoe"),
    ],
)
def test_filter_rejects_media_from_origin_or_path(source, path):
    from tools.schema_index import in_ethernet_scope

    assert not in_ethernet_scope(source, path)


@pytest.mark.parametrize(
    "source,path",
    [
        ("sonic-serial-console.yang", "sonic-serial-console/SERIAL_CONSOLE/POLICIES/sysrq"),
        ("Cisco-IOS-XE-crypto.yang", "native/crypto/pki/certificate/chain/certificate/serial"),
        ("Cisco-IOS-XE-rip.yang", "native/router/rip/passive-interface/GigabitEthernet"),
        ("Cisco-IOS-XE-lacp.yang", "native/interface/Port-channel/lacp"),
        ("protocols_rip.xml.in", "protocols/rip/interface/{key}/receive/version"),
        ("vendor.yang", "timers/async/timeout"),
    ],
)
def test_filter_retains_management_and_ethernet_paths(source, path):
    from tools.schema_index import in_ethernet_scope

    assert in_ethernet_scope(source, path)


@pytest.mark.parametrize(
    "command",
    [
        "set interfaces pppoe pppoe0 address 192.0.2.1/24",
        "delete interfaces pppoe",
        "set vpn l2tp remote-access default-pool CLIENTS",
        "delete service pppoe-server",
        "set service config-sync section interfaces pppoe",
        "set service snmp mib interface wwan",
        "set protocols babel interface eth0 type wireless",
    ],
)
def test_vyos_path_checker_excludes_non_ethernet_commands(command):
    from opennv_rosetta.vyos_paths import validate

    assert not validate(command).valid


def test_vyos_path_checker_retains_ethernet_extranet_rip():
    from opennv_rosetta.vyos_paths import require_valid

    require_valid(
        "set interfaces ethernet eth1 address 192.0.2.1/30\n"
        "set protocols rip interface eth1 receive version 2\n"
        "set protocols rip distribute-list interface eth1 prefix-list in PARTNER-IN\n"
        "set protocols rip distribute-list interface eth1 prefix-list out PARTNER-OUT\n"
        "set service snmp mib interface eth\n"
    )
