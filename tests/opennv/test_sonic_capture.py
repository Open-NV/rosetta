import hashlib
import importlib.util
import json
import re
from pathlib import Path

import pytest

from lab.sonic import ospf_templates

ROOT = Path(__file__).parents[2]
FIXTURES = ROOT / "fixtures" / "research" / "sonic.json"
CAPTURES = ROOT / "fixtures" / "captures" / "sonic"
READBACK_MODULE = ROOT / "lab" / "sonic" / "verify_readback.py"
ETHERNET_CAMPAIGN = ROOT / "lab" / "sonic" / "campaign-ethernet-22.json"
ETHERNET_CAPTURES = CAPTURES / "campaigns" / "sonic-ethernet-22"
OSPF_PORTABLE_CAMPAIGN = ROOT / "lab" / "sonic" / "campaign-ospf-portable-2.json"
OSPF_PORTABLE_RENDER = CAPTURES / "templates" / "ospf-portable-render.json"

_SPEC = importlib.util.spec_from_file_location("verify_readback", READBACK_MODULE)
assert _SPEC is not None and _SPEC.loader is not None
_READBACK = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_READBACK)


def _fixture_payloads():
    return {
        row["id"]: json.loads(row["native"])
        for row in json.loads(FIXTURES.read_text(encoding="utf-8"))
    }


def test_actual_sonic_capture_manifest_matches_recorded_batch():
    manifest = json.loads((CAPTURES / "manifest.json").read_text(encoding="utf-8"))
    fixtures = _fixture_payloads()
    # The research collection can grow independently of the frozen lab run.
    expected_ids = {file.stem for file in CAPTURES.glob("*.json") if file.name != "manifest.json"}
    assert expected_ids <= fixtures.keys()
    assert all("macsec" not in table.lower() for key in expected_ids for table in fixtures[key])
    captured_ids = {case["case_id"] for case in manifest["cases"]}

    assert manifest["passed"] == len(expected_ids) == 28
    assert manifest["failed"] == 0
    assert captured_ids == expected_ids
    assert len(captured_ids) == len(manifest["cases"])


def test_each_capture_matches_fixture_and_every_actual_readback_field():
    fixtures = _fixture_payloads()
    manifest = json.loads((CAPTURES / "manifest.json").read_text(encoding="utf-8"))
    digest = manifest["artifact_sha256"]
    assert re.fullmatch(r"[0-9a-f]{64}", digest)

    for case in manifest["cases"]:
        fixture_id = case["case_id"]
        capture = json.loads((CAPTURES / f"{fixture_id}.json").read_text(encoding="utf-8"))
        expected = fixtures[fixture_id]
        staged_bytes = (json.dumps(expected, indent=2) + "\n").encode("utf-8")

        assert capture["schema"] == "opennv-rosetta-sonic-configdb-capture/v1"
        assert capture["case_id"] == fixture_id
        assert capture["status"] == "passed"
        assert capture["artifact"]["sha256"] == digest
        assert capture["artifact"]["config_id"] == manifest["config_id"]
        assert capture["artifact"]["build_label"] == manifest["build_label"]
        assert capture["input_sha256"] == case["input_sha256"]
        assert capture["provenance"]["source_revision"].startswith(
            manifest["build_label"].split("-")[-1]
        )
        assert capture["input_sha256"] == hashlib.sha256(staged_bytes).hexdigest()
        assert capture["expected_config"] == expected
        assert capture["sanitized_readback_config"] == expected
        assert capture["issues"] == []

        provenance = capture["provenance"]
        assert provenance["database"] == "CONFIG_DB"
        assert provenance["redis_database_id"] == 4
        assert provenance["redis_socket"] == "/var/run/redis/redis.sock"
        assert provenance["isolated_container"] == {
            "network": "none",
            "cpus": 1,
            "memory_bytes": 3221225472,
        }
        assert re.fullmatch(r"[0-9a-f]{40}", provenance["source_revision"])


def test_ethernet_variant_campaign_matches_all_22_observed_config_db_cases():
    spec = json.loads(ETHERNET_CAMPAIGN.read_text(encoding="utf-8"))
    manifest = json.loads((ETHERNET_CAPTURES / "manifest.json").read_text(encoding="utf-8"))
    fixtures = _fixture_payloads()
    requested_ids = set(spec["source_fixture_ids"])
    cases = {case["case_id"]: case for case in manifest["cases"]}

    assert spec["campaign_id"] == manifest["campaign_id"] == "sonic-ethernet-22"
    assert manifest["passed"] == 22
    assert manifest["failed"] == 0
    assert len(cases) == len(manifest["cases"]) == len(requested_ids)
    assert set(cases) == requested_ids
    assert {case_id for case_id in requested_ids if case_id.startswith("sonic-edge-hostname-")} == {
        "sonic-edge-hostname-hyphen",
        "sonic-edge-hostname-mixed",
        "sonic-edge-hostname-short",
    }
    assert {case_id for case_id in requested_ids if case_id.startswith("sonic-edge-multihop-")} == {
        "sonic-edge-multihop-minimum",
        "sonic-edge-multihop-v6",
        "sonic-edge-multihop-maximum",
        "sonic-edge-multihop-dual",
    }

    digest = manifest["artifact_sha256"]
    assert re.fullmatch(r"[0-9a-f]{64}", digest)
    for case_id, case in cases.items():
        capture = json.loads((ETHERNET_CAPTURES / f"{case_id}.json").read_text(encoding="utf-8"))
        expected = fixtures[case_id]
        staged = (json.dumps(expected, indent=2) + "\n").encode("utf-8")

        assert case["status"] == capture["status"] == "passed"
        assert capture["schema"] == "opennv-rosetta-sonic-configdb-capture/v1"
        assert capture["case_id"] == case_id
        assert case["input_sha256"] == hashlib.sha256(staged).hexdigest()
        assert capture["input_sha256"] == case["input_sha256"]
        assert capture["expected_config"] == expected
        assert capture["sanitized_readback_config"] == expected
        assert capture["issues"] == []
        assert capture["artifact"]["sha256"] == digest
        assert capture["artifact"]["config_id"] == manifest["image_config_id"]
        assert capture["artifact"]["build_label"] == manifest["build_label"]
        assert capture["provenance"]["source_revision"] == manifest["source_revision"]
        assert capture["provenance"]["campaign_id"] == "sonic-ethernet-22"
        assert capture["provenance"]["database"] == "CONFIG_DB"
        assert capture["provenance"]["redis_database_id"] == 4
        assert capture["provenance"]["isolated_container"] == {
            "network": "none",
            "cpus": 1,
            "memory_bytes": 3221225472,
        }


def test_actual_acl_roundtrips_are_included_and_macsec_is_excluded():
    manifest = json.loads((CAPTURES / "manifest.json").read_text(encoding="utf-8"))
    ids = {case["case_id"] for case in manifest["cases"]}

    assert {"sonic-acl-table-rule", "sonic-acl-ipv6"} <= ids
    assert not any("macsec" in fixture_id for fixture_id in ids)


@pytest.mark.parametrize(
    ("expected_value", "actual_value"),
    [(True, 1), (False, 0), (1, 1.0)],
)
def test_readback_requires_strict_json_scalar_types(expected_value, actual_value):
    expected = {"PORT": {"Ethernet0": {"admin_status": expected_value}}}
    actual = {"PORT": {"Ethernet0": {"admin_status": actual_value}}}

    assert _READBACK.compare(expected, actual) == ["PORT:Ethernet0:admin_status:unequal"]


def test_readback_distinguishes_missing_row_from_empty_row():
    expected = {"PORTCHANNEL_MEMBER": {"PortChannel10|Ethernet0": {}}}

    assert _READBACK.compare(expected, {"PORTCHANNEL_MEMBER": {}}) == [
        "PORTCHANNEL_MEMBER:PortChannel10|Ethernet0:missing-row"
    ]
    assert _READBACK.compare(expected, expected) == []


def test_readback_allows_extra_rows_and_fields_outside_provided_fields():
    expected = {"PORT": {"Ethernet0": {"admin_status": "up"}}}
    actual = {
        "PORT": {
            "Ethernet0": {"admin_status": "up", "mtu": "9100"},
            "Ethernet4": {"admin_status": "down"},
        },
        "DEVICE_METADATA": {"localhost": {"hwsku": "synthetic"}},
    }

    assert _READBACK.compare(expected, actual) == []


@pytest.mark.parametrize(
    ("expected", "actual", "issue"),
    [
        ([], {}, "expected:invalid-config"),
        ({}, [], "actual:invalid-config"),
        ({"PORT": []}, {}, "expected:invalid-table"),
        ({"PORT": {"Ethernet0": []}}, {"PORT": {}}, "PORT:invalid-row"),
        (
            {"PORT": {"Ethernet0": {"admin_status": "up"}}},
            {"PORT": {"Ethernet0": []}},
            "PORT:Ethernet0:invalid-row",
        ),
    ],
)
def test_readback_rejects_invalid_shapes_without_raising(expected, actual, issue):
    assert _READBACK.compare(expected, actual) == [issue]


CAMPAIGN = json.loads((ROOT / "lab/sonic/campaign-extra-20.json").read_text())
SERVICES = json.loads((ROOT / "lab/sonic/campaign-services-37.json").read_text())
ACCESS = json.loads((ROOT / "lab/sonic/campaign-access-36.json").read_text())
RESEARCH = json.loads((ROOT / "lab/sonic/campaign-research-21.json").read_text())
FRR = json.loads((ROOT / "lab/sonic/campaign-frr-26.json").read_text())
PROFILES = json.loads((ROOT / "lab/sonic/campaign-services-5.json").read_text())
GATEWAY = json.loads((ROOT / "lab/sonic/campaign-gateway-9.json").read_text())
PASSWH = json.loads((ROOT / "lab/sonic/campaign-passwh-9.json").read_text())
RESTART_EVENTS = json.loads((ROOT / "lab/sonic/campaign-restart-events-14.json").read_text())
MUX = json.loads((ROOT / "lab/sonic/campaign-mux-10.json").read_text())
RESOURCES = json.loads((ROOT / "lab/sonic/campaign-resources-8.json").read_text())
NAT44 = json.loads((ROOT / "lab/sonic/campaign-nat-4.json").read_text())
RELAY_PAC = json.loads((ROOT / "lab/sonic/campaign-relay-pac-8.json").read_text())
OSPF_SCOPE = json.loads((ROOT / "lab/sonic/campaign-ospf-scope-8.json").read_text())
FLEX = json.loads((ROOT / "lab/sonic/campaign-flex-30.json").read_text())
WAN = json.loads((ROOT / "lab/sonic/campaign-wan-6.json").read_text())
FABRIC = json.loads((ROOT / "lab/sonic/campaign-fabric-6.json").read_text())
FABRIC_GLOBALS = json.loads((ROOT / "lab/sonic/campaign-fabric-globals-3.json").read_text())
DHCP_SERVER = json.loads((ROOT / "lab/sonic/campaign-dhcp-6.json").read_text())
CHASSIS = json.loads((ROOT / "lab/sonic/campaign-chassis-9.json").read_text())
MANAGEMENT = json.loads((ROOT / "lab/sonic/campaign-management-9.json").read_text())
ECMP_RA = json.loads((ROOT / "lab/sonic/campaign-ecmp-ra-9.json").read_text())
ROUTING = json.loads((ROOT / "lab/sonic/campaign-routing-18.json").read_text())
POLICY_CONTROLS = json.loads((ROOT / "lab/sonic/campaign-policy-controls-18.json").read_text())
PFCWD = json.loads((ROOT / "lab/sonic/campaign-pfcwd-9.json").read_text())
ETHERNET = json.loads((ROOT / "lab/sonic/campaign-ethernet-22.json").read_text())
FABRIC_VARIANTS = json.loads((ROOT / "lab/sonic/campaign-fabric-30.json").read_text())
LINKED = json.loads((ROOT / "lab/sonic/campaign-linked-24.json").read_text())
LACP = json.loads((ROOT / "lab/sonic/campaign-lacp-4.json").read_text())
ROUTE_MAP_ACTIONS = json.loads((ROOT / "lab/sonic/campaign-route-map-actions-6.json").read_text())
PREFIX_LIMITS = json.loads((ROOT / "lab/sonic/campaign-prefix-limits-9.json").read_text())
LARGE_COMMUNITIES = json.loads((ROOT / "lab/sonic/campaign-large-communities-6.json").read_text())
ARP = json.loads((ROOT / "lab/sonic/campaign-arp-12.json").read_text())
IGMP = json.loads((ROOT / "lab/sonic/campaign-igmp-12.json").read_text())
VXLAN_COMPANIONS = json.loads((ROOT / "lab/sonic/campaign-vxlan-companions-4.json").read_text())
VXLAN_BOUNDARIES = json.loads((ROOT / "lab/sonic/campaign-vxlan-boundaries-8.json").read_text())
RA_MTU = json.loads((ROOT / "lab/sonic/campaign-ra-mtu-6.json").read_text())
FEATURE = json.loads((ROOT / "lab/sonic/campaign-feature-24.json").read_text())
COPP_TRAPS = json.loads((ROOT / "lab/sonic/campaign-copp-traps-16.json").read_text())
LINK_MTU = json.loads((ROOT / "lab/sonic/campaign-mtu-12.json").read_text())
ACL_REDIRECT = json.loads((ROOT / "lab/sonic/campaign-acl-redirect-14.json").read_text())
LAG_MODES = json.loads((ROOT / "lab/sonic/campaign-lag-modes-6.json").read_text())
OC_VLAN = json.loads((ROOT / "lab/sonic/campaign-oc-vlan-8.json").read_text())
OSPF_PORTABLE = json.loads(OSPF_PORTABLE_CAMPAIGN.read_text())
CAMPAIGNS = [
    (json.loads((ROOT / "lab/sonic/campaign-dhcp-yang-20.json").read_text()), 20, 0),
    (json.loads((ROOT / "lab/sonic/campaign-dhcp-lease-16.json").read_text()), 16, 0),
    (json.loads((ROOT / "lab/sonic/campaign-lldp-10.json").read_text()), 10, 0),
    (json.loads((ROOT / "lab/sonic/campaign-lldp-identity-12.json").read_text()), 12, 0),
    (json.loads((ROOT / "lab/sonic/campaign-port-rates-7.json").read_text()), 7, 0),
    (json.loads((ROOT / "lab/sonic/campaign-mclag-unique-12.json").read_text()), 12, 0),
    (json.loads((ROOT / "lab/sonic/campaign-mclag-lanes-12.json").read_text()), 12, 0),
    (json.loads((ROOT / "lab/sonic/campaign-netconf-startup-6.json").read_text()), 6, 0),
    (json.loads((ROOT / "lab/sonic/campaign-learning-7.json").read_text()), 7, 0),
    (json.loads((ROOT / "lab/sonic/campaign-reflector-6.json").read_text()), 6, 0),
    (LAG_MODES, 6, 0),
    (OC_VLAN, 8, 0),
    (ACL_REDIRECT, 14, 0),
    (LINK_MTU, 12, 0),
    (COPP_TRAPS, 16, 0),
    (FEATURE, 24, 2),
    (VXLAN_COMPANIONS, 4, 0),
    (VXLAN_BOUNDARIES, 8, 0),
    (RA_MTU, 6, 0),
    (IGMP, 12, 0),
    (ARP, 12, 0),
    (LARGE_COMMUNITIES, 6, 0),
    (PREFIX_LIMITS, 9, 0),
    (ROUTE_MAP_ACTIONS, 6, 0),
    (LACP, 4, 0),
    (LINKED, 24, 0),
    (FABRIC_VARIANTS, 30, 0),
    (ETHERNET, 22, 0),
    (PFCWD, 9, 0),
    (ROUTING, 18, 0),
    (POLICY_CONTROLS, 18, 0),
    (ECMP_RA, 9, 0),
    (MANAGEMENT, 9, 0),
    (CHASSIS, 9, 0),
    (json.loads((ROOT / "lab/sonic/campaign-thermal-4.json").read_text()), 4, 0),
    (json.loads((ROOT / "lab/sonic/campaign-telemetry-20.json").read_text()), 20, 0),
    (json.loads((ROOT / "lab/sonic/campaign-ntp-8.json").read_text()), 8, 0),
    (json.loads((ROOT / "lab/sonic/campaign-dns-order-5.json").read_text()), 5, 0),
    (json.loads((ROOT / "lab/sonic/campaign-stp-5.json").read_text()), 5, 0),
    (json.loads((ROOT / "lab/sonic/campaign-stp-vlan-10.json").read_text()), 10, 0),
    (DHCP_SERVER, 6, 0),
    (FABRIC, 6, 0),
    (FABRIC_GLOBALS, 3, 0),
    (WAN, 6, 0),
    (FLEX, 30, 0),
    (OSPF_SCOPE, 8, 0),
    (OSPF_PORTABLE, 2, 0),
    (RELAY_PAC, 8, 2),
    (RESTART_EVENTS, 14, 0),
    (PASSWH, 9, 0),
    (RESOURCES, 8, 0),
    (MUX, 10, 0),
    (NAT44, 4, 0),
    (GATEWAY, 9, 0),
    (PROFILES, 5, 0),
    (FRR, 26, 0),
    (CAMPAIGN, 20, 2),
    (SERVICES, 37, 0),
    (ACCESS, 36, 0),
    (RESEARCH, 21, 0),
]
OBSERVED_TYPES = {
    "sonic-feature-json-true": {"FEATURE:labext:has_global_scope": "True"},
    "sonic-feature-json-false": {"FEATURE:labext:has_global_scope": "False"},
    **{
        f"sonic-pac-db-{variant}": {
            "PAC_PORT_CONFIG:Ethernet4:reauth_period": "900",
            "PAC_PORT_CONFIG:Ethernet4:max_users_per_port": "4",
        }
        for variant in ("example", "fields")
    },
    "sonic-system-syslog": {"SYSLOG_SERVER:192.0.2.221:port": "514"},
    "sonic-system-lldp": {
        "LLDP:GLOBAL:enabled": "True",
        "LLDP:GLOBAL:hello_time": "30",
        "LLDP:GLOBAL:multiplier": "4",
        "LLDP_PORT:Ethernet0:enabled": "True",
    },
}


@pytest.mark.parametrize("plan,count,failures", CAMPAIGNS)
def test_sonic_campaign_identity_and_outcomes(plan, count, failures):
    folder = CAPTURES / "campaigns" / plan["campaign_id"]
    actual = json.loads((folder / "manifest.json").read_text())
    baseline = json.loads((CAPTURES / "manifest.json").read_text())
    keys = plan["source_fixture_ids"]
    assert [entry["case_id"] for entry in actual["cases"]] == keys
    assert set(keys) == {p.stem for p in folder.glob("*.json")} - {"manifest"}
    assert len(set(keys)) == count
    assert set(keys).isdisjoint(row["case_id"] for row in baseline["cases"])
    for field in (
        "campaign_id",
        "artifact_sha256",
        "image_config_id",
        "build_label",
        "source_revision",
    ):
        assert actual[field] == plan[field]
    assert actual["artifact_sha256"] == baseline["artifact_sha256"]
    assert actual["image_config_id"] == baseline["config_id"]
    assert (actual["passed"], actual["failed"]) == (count - failures, failures)
    assert {row["case_id"] for row in actual["cases"] if row["status"] == "failed"} == (
        OBSERVED_TYPES.keys() & set(keys)
    )


@pytest.mark.parametrize(
    "plan,key",
    [
        pytest.param(plan, key, id=key)
        for plan, _, _ in CAMPAIGNS
        for key in plan["source_fixture_ids"]
    ],
)
def test_sonic_campaign_pins_exact_observed_values(plan, key):
    folder = CAPTURES / "campaigns" / plan["campaign_id"]
    case = json.loads((folder / (key + ".json")).read_text())
    manifest = json.loads((folder / "manifest.json").read_text())
    record = next(row for row in manifest["cases"] if row["case_id"] == key)
    data = _fixture_payloads()[key]
    digest = hashlib.sha256(
        (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode()
    ).hexdigest()
    assert case["case_id"] == key == case["provenance"]["source_fixture_id"]
    assert case["artifact"]["config_id"] == plan["image_config_id"]
    assert case["artifact"]["sha256"] == plan["artifact_sha256"]
    assert case["artifact"]["build_label"] == plan["build_label"]
    assert case["provenance"]["source_revision"] == plan["source_revision"]
    assert case["provenance"]["database"] == "CONFIG_DB"
    assert case["provenance"]["redis_database_id"] == 4
    assert case["input_sha256"] == record["input_sha256"] == digest
    assert _READBACK._strict_equal(data, case["expected_config"])
    actual = case["sanitized_readback_config"]
    mismatches = OBSERVED_TYPES.get(key, {})
    issues = [path + ":unequal" for path in mismatches]
    assert _READBACK.compare(data, actual) == issues
    assert case["issues"] == (
        issues + ["runner:reported-failed"] + ["runner:" + x for x in issues] if issues else []
    )
    for path, value in mismatches.items():
        table, row, field = path.split(":")
        data[table][row][field] = value
    assert _READBACK._strict_equal(data, actual)
    assert case["status"] == record["status"] == ("failed" if issues else "passed")


@pytest.mark.parametrize(
    "plan,key",
    [
        pytest.param(plan, key, id=key)
        for plan in (
            GATEWAY,
            RESOURCES,
            RESTART_EVENTS,
            LINK_MTU,
            COPP_TRAPS,
            FEATURE,
            PASSWH,
            MUX,
            PFCWD,
            ETHERNET,
            ARP,
            VXLAN_COMPANIONS,
            VXLAN_BOUNDARIES,
            RA_MTU,
            IGMP,
            FABRIC_VARIANTS,
            LINKED,
            LACP,
            ROUTE_MAP_ACTIONS,
            PREFIX_LIMITS,
            ACL_REDIRECT,
            LAG_MODES,
            OC_VLAN,
        )
        for key in plan["source_fixture_ids"]
    ],
)
def test_selected_campaign_translation_matches_observed_fields_and_types(plan, key):
    from opennv_rosetta import parse, translate

    folder = CAPTURES / "campaigns" / plan["campaign_id"]
    report = json.loads((folder / (key + ".json")).read_text())
    observed = report["sanitized_readback_config"]
    typed = parse("sonic", json.dumps(observed))
    rendered = json.loads(translate("sonic", typed))
    assert _READBACK._strict_equal(rendered, observed)


def test_dns_search_campaign_preserves_ordered_suffixes_and_resolver_types():
    folder = CAPTURES / "campaigns" / "sonic-dns-order-5"
    for key, expected_search in (
        ("sonic-dns-options-ordered-search", ["a.example.invalid", "b.example.invalid"]),
        ("sonic-dns-options-singleton-list", ["a.example.invalid"]),
        ("sonic-dns-options-nonalphabetical", ["z.lab.invalid", "a.lab.invalid"]),
    ):
        capture = json.loads((folder / f"{key}.json").read_text())
        config = capture["sanitized_readback_config"]
        assert config["DNS_OPTIONS"]["GLOBAL"]["search"] == expected_search
        assert all(isinstance(suffix, str) for suffix in expected_search)
        if key != "sonic-dns-options-nonalphabetical":
            assert set(config["DNS_NAMESERVER"]) == {"192.0.2.53", "2001:db8::53"}
    options = json.loads((folder / "sonic-dns-options-ordered-search.json").read_text())[
        "sanitized_readback_config"
    ]["DNS_OPTIONS"]["GLOBAL"]
    assert options["timeout"] == "7"
    assert type(options["timeout"]) is str


def test_documented_database_ledger_matches_each_saved_manifest():
    """Keep the public evidence table in sync even when totals happen to match."""
    manifests = sorted(CAPTURES.rglob("manifest.json"))
    expected = {}
    builds = set()
    for path in manifests:
        data = json.loads(path.read_text())
        image_key = "config_id" if path.parent == CAPTURES else "image_config_id"
        builds.add((data["artifact_sha256"], data[image_key], data["build_label"]))
        passed = sum(case["status"] == "passed" for case in data["cases"])
        expected["../" + path.relative_to(ROOT).as_posix()] = (passed, len(data["cases"]))

    document = (ROOT / "docs/sonic-readbacks.md").read_text()
    section = document.split("## Isolated database comparisons\n", 1)[1].split("\n## ", 1)[0]
    rows = re.findall(r"^\| \[[^]]+\]\(([^)]+)\) \| (\d+) of (\d+) \|", section, re.M)
    assert len(rows) == len(expected)
    assert {link: (int(yes), int(total)) for link, yes, total in rows} == expected
    passed = sum(count for count, _ in expected.values())
    total = sum(count for _, count in expected.values())
    assert re.findall(r"^\| Total \| (\d+) of (\d+) \|", section, re.M) == [
        (str(passed), str(total))
    ]
    assert len(builds) == 1
    assert next(iter(builds))[2] in section


def test_all_database_campaigns_are_accounted_for_without_double_counting():
    plans = {p["campaign_id"] for p, _, _ in CAMPAIGNS}
    assert plans == {p.parent.name for p in (CAPTURES / "campaigns").glob("*/manifest.json")}
    assert plans == {
        json.loads(p.read_text())["campaign_id"]
        for p in (ROOT / "lab/sonic").glob("campaign-*.json")
    }
    results = [
        case
        for manifest in CAPTURES.rglob("manifest.json")
        for case in json.loads(manifest.read_text())["cases"]
    ]
    assert len(results) == len({row["case_id"] for row in results}) == 751
    assert sum(row["status"] == "passed" for row in results) == 745
    assert {row["case_id"] for row in results if row["status"] == "failed"} == set(OBSERVED_TYPES)


def test_portable_ospf_template_capture_matches_expected_and_rejects_unknown_commands():
    report = json.loads(OSPF_PORTABLE_RENDER.read_text())
    spec = ospf_templates.SPEC
    assert report["revision"] == spec["revision"]
    assert set(report["cases"]) == set(spec["portable_cases"])

    for case, result in report["cases"].items():
        output = "\n".join(result["lines"])
        assert result["status"] == "match"
        assert result["lines"] == spec["portable_cases"][case]["expected"]
        assert ospf_templates.check_render(case, output, portable=True) == {
            "status": "match",
            "lines": spec["portable_cases"][case]["expected"],
        }
        assert (
            ospf_templates.check_render(case, output + "\nrouter ospf unexpected", portable=True)[
                "status"
            ]
            == "unrecognized"
        )


@pytest.mark.parametrize("key", RELAY_PAC["source_fixture_ids"][:2])
def test_relay_flags_match_captured_types_and_roundtrip(key):
    from opennv_rosetta import ROOT as model_root
    from opennv_rosetta import parse, translate

    folder = CAPTURES / "campaigns" / RELAY_PAC["campaign_id"]
    observed = json.loads((folder / (key + ".json")).read_text())["sanitized_readback_config"]
    model = parse("sonic", json.dumps(observed))
    assert model[model_root]["dhcpv6"]["relay"][0]["interface-id-option"] is key.endswith("-true")
    assert _READBACK._strict_equal(json.loads(translate("sonic", model)), observed)


@pytest.mark.parametrize(
    "case_id",
    ["sonic-pac-db-example", "sonic-pac-db-fields", "sonic-system-syslog", "sonic-system-lldp"],
)
def test_string_input_variants_reproduce_the_actual_observed_types(case_id):
    current = CAPTURES / "campaigns" / RELAY_PAC["campaign_id"]
    origin = (
        current
        if case_id.startswith("sonic-pac")
        else CAPTURES / "campaigns" / CAMPAIGN["campaign_id"]
    )
    suffix = "-strings" if origin == current else "-observed-strings"
    old = json.loads((origin / (case_id + ".json")).read_text())
    retry = json.loads((current / (case_id + suffix + ".json")).read_text())
    assert old["status"] == "failed" and retry["status"] == "passed"
    assert _READBACK._strict_equal(old["sanitized_readback_config"], retry["expected_config"])
    assert _READBACK._strict_equal(retry["expected_config"], retry["sanitized_readback_config"])


@pytest.mark.parametrize("key", POLICY_CONTROLS["source_fixture_ids"])
def test_operational_controls_and_complete_policy_dependencies(key):
    from opennv_rosetta import check_device, parse, translate
    from opennv_rosetta.sonic_paths import validate

    folder = CAPTURES / "campaigns" / POLICY_CONTROLS["campaign_id"]
    case = json.loads((folder / (key + ".json")).read_text())
    data = case["expected_config"]
    native = json.dumps(data)
    paths = validate(native)
    assert paths.unverified_fields == paths.unverified_tables == 0
    observed = case["sanitized_readback_config"]
    assert _READBACK._strict_equal(data, observed)
    report = check_device("sonic", native, readback=json.dumps(observed))
    assert report.candidate.round_trip and report.readback.round_trip
    assert not report.candidate.unresolved
    assert not report.passed_offline_checks
    model = parse("sonic", native)
    assert parse("sonic", json.dumps(observed)) == model
    assert _READBACK._strict_equal(json.loads(translate("sonic", model)), observed)


@pytest.mark.parametrize(
    "key", ROUTING["source_fixture_ids"] + POLICY_CONTROLS["source_fixture_ids"]
)
def test_scoped_fields_never_silently_accept_containers_or_scalar_type_drift(key):
    from opennv_rosetta import ConfigError, parse

    native = _fixture_payloads()[key]
    for entries in native.values():
        for fields in entries.values():
            for name, value in list(fields.items()):
                variants = [None, [], {}]
                if isinstance(value, str) and value.isdecimal():
                    variants.append(int(value))
                elif value in ("true", "false"):
                    variants.append(value == "true")
                for invalid in variants:
                    fields[name] = invalid
                    with pytest.raises(ConfigError):
                        parse("sonic", json.dumps(native))
                fields[name] = value


@pytest.mark.parametrize("case_id", LINKED["source_fixture_ids"])
def test_linked_route_and_service_dependencies_and_release_reviews(case_id):
    from opennv_rosetta import check_device

    folder = CAPTURES / "campaigns" / LINKED["campaign_id"]
    case = json.loads((folder / (case_id + ".json")).read_text())
    native = case["sanitized_readback_config"]
    report = check_device("sonic", json.dumps(native)).candidate
    assert report.round_trip
    assert [(issue.code, issue.item) for issue in report.unresolved] == (
        [("sonic-portchannel-minimum-members", 1)]
        if case_id == "sonic-linked-static-tagged-uplink"
        else []
    )
    if case_id.startswith("sonic-linked-slot-"):
        assert report.issues == ("sonic-static-route-empty-path-slot-review-required",)
    elif case_id == "sonic-linked-more-qos-port-classifier-map":
        assert report.issues == ("sonic-qos-egress-queue-capability-review-required",)
    else:
        assert not report.issues


@pytest.mark.parametrize("variant", ["port", "lookup", "both"])
def test_each_observed_slot_stays_attached_to_its_original_path(variant):
    from opennv_rosetta import ROOT as model_root
    from opennv_rosetta import parse

    folder = CAPTURES / "campaigns" / LINKED["campaign_id"]

    def paths(direction):
        record = json.loads((folder / f"sonic-linked-slot-{variant}-{direction}.json").read_text())
        data = record["sanitized_readback_config"]
        rows = parse("sonic", json.dumps(data))[model_root]["routing"]["vrf-static-route"]
        return [
            (
                row["next-hop"],
                row["outgoing-interface"],
                row["sonic-options"]["next-hop-vrf"],
                row["sonic-options"]["tag"],
            )
            for row in rows
        ]

    expected = [
        ("192.0.2.33", "Ethernet32", "VrfBLUE" if variant == "port" else "", 55),
        ("192.0.2.37", "Ethernet36" if variant == "lookup" else "", "VrfGREEN", 56),
    ]
    assert paths("forward") == expected
    assert paths("reverse") == expected[::-1]


@pytest.mark.parametrize(
    "key,minimum,members",
    [
        ("sonic-lacp-one-of-two", 1, 2),
        ("sonic-lacp-two-of-two", 2, 2),
        ("sonic-lacp-two-of-three", 2, 3),
        ("sonic-lacp-tagged-route", 1, 2),
    ],
)
def test_captured_aggregate_and_member_withdrawal(key, minimum, members):
    from opennv_rosetta import check_device
    from opennv_rosetta.sonic_paths import validate

    path = CAPTURES / "campaigns" / LACP["campaign_id"] / f"{key}.json"
    case = json.loads(path.read_text())
    db = case["sanitized_readback_config"]
    original = json.dumps(case["expected_config"])
    coverage = validate(original)
    assert coverage.unverified_fields == coverage.unverified_tables == 0
    assert check_device("sonic", original, readback=json.dumps(db)).passed_offline_checks
    (name,) = db["PORTCHANNEL"]
    assert db["PORTCHANNEL"][name]["min_links"] == str(minimum)
    assert len(db["PORT"]) == members
    assert set(db["PORTCHANNEL_MEMBER"]) == {f"{name}|{port}" for port in db["PORT"]}
    for remaining in range(members - 1, -1, -1):
        db["PORTCHANNEL_MEMBER"].popitem()
        if not remaining:
            del db["PORTCHANNEL_MEMBER"]
        result = check_device("sonic", original, readback=json.dumps(db))
        assert result.comparison == "different" and not result.passed_offline_checks
        assert result.readback.round_trip
        assert [issue.code for issue in result.readback.unresolved] == (
            ["sonic-portchannel-minimum-members"] if remaining < minimum else []
        )
