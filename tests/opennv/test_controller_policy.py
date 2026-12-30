"""Independent Controller policy cases never parse as edge configuration."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.controller import ROOT, audit, parse, render, validate

FIXTURES = Path(__file__).parents[2] / "fixtures"
HARDWARE = json.loads((FIXTURES / "hardware" / "iosxe_sdwan.json").read_text())
RESEARCH = json.loads((FIXTURES / "research" / "iosxe_sdwan.json").read_text())
CASES = {
    row["id"]: row
    for row in HARDWARE + RESEARCH
    if row["id"]
    in {
        "iosxe-sdwan-controller-aar-policy",
        "iosxe-sdwan-controller-omp-preference",
        "iosxe-sdwan-policy-tag-count",
        "iosxe-sdwan-sig-action",
    }
}


def native(case_id):
    return CASES[case_id]["native"]


@pytest.mark.parametrize("case_id", sorted(CASES))
def test_source_cases_parse_independent_values_and_round_trip(case_id):
    assert len(CASES) == 4
    candidate = parse(native(case_id))
    assert parse(render(candidate)) == candidate

    data = candidate[ROOT]
    if case_id == "iosxe-sdwan-controller-aar-policy":
        assert data["sla-class"] == [{"name": "LAB-SLA", "latency": 100, "loss": 2}]
        assert data["vpn-list"] == [{"name": "LAB-VPN", "vpn": 10}]
        assert data["site-list"] == [{"name": "LAB-SITES", "site-id": 201}]
        assert data["policy"] == [
            {
                "kind": "app-route-policy",
                "name": "LAB-AAR",
                "vpn-list": "LAB-VPN",
                "sequence": [
                    {
                        "id": 10,
                        "match": {"protocol": 6},
                        "action": {"sla-class": "LAB-SLA", "strict": True},
                    }
                ],
            }
        ]
        assert data["apply-policy"] == [
            {
                "site-list": "LAB-SITES",
                "kind": "app-route-policy",
                "name": "LAB-AAR",
                "direction": "implicit",
            }
        ]
    elif case_id == "iosxe-sdwan-controller-omp-preference":
        assert data["prefix-list"] == [{"name": "LAB-PREFIXES", "ip-prefix": "203.0.113.0/24"}]
        assert data["policy"] == [
            {
                "kind": "control-policy",
                "name": "LAB-PREFER",
                "default-action": "accept",
                "sequence": [
                    {
                        "id": 10,
                        "match": {"prefix-list": "LAB-PREFIXES"},
                        "action": {"disposition": "accept", "preference": 200},
                    }
                ],
            }
        ]
        assert data["apply-policy"][0]["direction"] == "out"
    elif case_id == "iosxe-sdwan-policy-tag-count":
        assert data["policy"] == [
            {
                "kind": "data-policy",
                "name": "LAB-EDGE",
                "vpn-list": "BRANCHES",
                "sequence": [
                    {
                        "id": 40,
                        "match": {"source-tag-instance": "LOW", "destination-tag-instance": "HIGH"},
                        "action": {"disposition": "accept", "count": "LAB-LOW-HIGH"},
                    }
                ],
            }
        ]
        assert "apply-policy" not in data
    else:
        assert data["policy"] == [
            {
                "kind": "data-policy",
                "name": "LAB-INTERNET",
                "vpn-list": "LAB-SERVICE",
                "sequence": [
                    {
                        "id": 20,
                        "match": {"destination-ip": "198.51.100.45/32", "protocol": 17},
                        "action": {"disposition": "accept", "sig": True},
                    }
                ],
            }
        ]


def test_audit_reports_only_safe_counts_codes_and_external_dependencies():
    aar = audit(native("iosxe-sdwan-controller-aar-policy"))
    assert aar == {
        "target": "sdwan-controller",
        "round_trip": True,
        "policies": 1,
        "sequences": 1,
        "attachments": 1,
        "unresolved": [],
        "reviews": [
            "controller-release-site-scope-and-activation",
            "strict-sla-loss-of-reachability",
            "tunnel-sla-and-bfd-measurements",
        ],
    }

    tags = audit(native("iosxe-sdwan-policy-tag-count"))
    assert tags["unresolved"] == ["external-tag-instance", "vpn-list"]
    assert tags["reviews"] == [
        "controller-release-site-scope-and-activation",
        "implicit-drop-unmatched-traffic",
        "unattached-policy",
    ]

    sig = audit(native("iosxe-sdwan-sig-action"))
    assert sig["unresolved"] == ["vpn-list"]
    assert sig["reviews"] == [
        "controller-release-site-scope-and-activation",
        "implicit-drop-unmatched-traffic",
        "sig-tunnel-reachability-and-failover",
        "unattached-policy",
    ]
    for report in (aar, tags, sig, audit(native("iosxe-sdwan-controller-omp-preference"))):
        text = json.dumps(report)
        for secretish in ("LAB-", "BRANCHES", "203.0.113.0", "198.51.100.45", "LOW", "HIGH"):
            assert secretish not in text


@pytest.mark.parametrize(
    "text",
    [
        native("iosxe-sdwan-controller-aar-policy") + "hostname EDGE-1\n",
        native("iosxe-sdwan-controller-aar-policy").replace(
            "protocol 6", "protocol 6\ninterface GigabitEthernet0/0/0\n"
        ),
        native("iosxe-sdwan-controller-omp-preference") + "system\n system-ip 10.0.0.1\n",
        native("iosxe-sdwan-controller-omp-preference").replace(
            "site-list LAB-SITES control-policy LAB-PREFER out",
            "site-list LAB-SITES control-policy LAB-PREFER out\n"
            " site-list LAB-SITES control-policy LAB-OTHER out",
        ),
        native("iosxe-sdwan-controller-omp-preference").replace(
            "site-list LAB-SITES control-policy LAB-PREFER out",
            "site-list LAB-SITES control-policy LAB-PREFER out\n"
            " site-list LAB-SITES control-policy LAB-OTHER out",
        ),
        native("iosxe-sdwan-policy-tag-count")
        + "apply-policy\n site-list LAB-SITES data-policy LAB-ONE all\n"
        " site-list LAB-SITES data-policy LAB-TWO from-service\n",
    ],
)
def test_mixed_device_or_conflicting_controller_scope_is_rejected(text):
    with pytest.raises(ConfigError):
        parse(text)


@pytest.mark.parametrize(
    "text",
    [
        native("iosxe-sdwan-controller-omp-preference").replace("sequence 10", "sequence 0"),
        native("iosxe-sdwan-controller-omp-preference").replace("sequence 10", "sequence 65536"),
        native("iosxe-sdwan-policy-tag-count").replace(
            "sequence 40", "sequence 40\n    match\n     protocol 256"
        ),
        native("iosxe-sdwan-controller-omp-preference")
        .replace("sequence 10", "sequence 20")
        .replace(
            "default-action accept",
            "sequence 10\n   match route\n    prefix-list LAB-PREFIXES\n   !\n   action accept\n    set preference 10\n   !\n  !\n  default-action accept",
        ),
        native("iosxe-sdwan-controller-omp-preference").replace(
            "sequence 10", "sequence 10\n  sequence 10"
        ),
        native("iosxe-sdwan-controller-aar-policy").replace("latency 100", "latency 0"),
        native("iosxe-sdwan-controller-aar-policy").replace("loss 2", "loss 101"),
    ],
)
def test_invalid_numbers_and_sequence_order_are_rejected(text):
    with pytest.raises(ConfigError):
        parse(text)


@pytest.mark.parametrize(
    "text",
    [
        native("iosxe-sdwan-controller-aar-policy").replace(
            "action sla-class LAB-SLA strict", "action accept"
        ),
        native("iosxe-sdwan-controller-omp-preference").replace(
            "action accept\n    set preference 200", "action reject\n    set preference 200"
        ),
        native("iosxe-sdwan-policy-tag-count").replace("action accept", "action reject"),
        native("iosxe-sdwan-sig-action").replace("action accept", "action drop"),
        native("iosxe-sdwan-sig-action").replace("     sig", "     set preference 10"),
    ],
)
def test_actions_outside_the_qualified_shapes_are_rejected(text):
    with pytest.raises(ConfigError):
        parse(text)


def test_render_revalidates_controller_model_and_preserves_independent_scope():
    candidate = parse(native("iosxe-sdwan-controller-omp-preference"))
    assert parse(render(candidate)) == candidate
    with pytest.raises(ConfigError):
        render({"opennv-rosetta:device": {"policy": candidate[ROOT]}})
    wrong_root = {"opennv-sdwan-controller:controller": candidate[ROOT]}
    wrong_root["opennv-sdwan-controller:controller"]["policy"][0]["sequence"][0]["id"] = 0
    with pytest.raises(ConfigError):
        validate(wrong_root)
