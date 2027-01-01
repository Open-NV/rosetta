"""Check known ACL decisions from configuration without claiming live forwarding."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.acl_flow_check import check_acl_flows
from opennv_rosetta.cli import main

BASE = Path(__file__).resolve().parents[2]
FIXTURES = BASE / "fixtures/devices/acl"
PLATFORMS = ("ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "eos", "sonic", "vyos")
BOUND = {
    "ios": "GigabitEthernet0/1",
    "iosxe": "GigabitEthernet1",
    "iosxe_sdwan": "GigabitEthernet1",
    "iosxr": "GigabitEthernet0/0/0/1",
    "nxos": "Ethernet1/1",
    "eos": "Ethernet1",
    "sonic": "Ethernet0",
}


def flow(acl, direction, source, destination, protocol, source_port, dest_port, expected):
    return {
        "acl": acl,
        "direction": direction,
        "source": source,
        "destination": destination,
        "protocol": protocol,
        "source-port": source_port,
        "destination-port": dest_port,
        "expected": expected,
    }


FLOWS = [
    flow("WEB4", "ingress", "192.0.2.53", "198.51.100.10", "tcp", 1, 443, "permit"),
    flow("WEB4", "ingress", "192.0.2.53", "198.51.100.10", "udp", 65535, 5300, "permit"),
    flow("WEB4", "ingress", "192.0.2.53", "198.51.100.10", "udp", 53, 5310, "permit"),
    flow("WEB4", "ingress", "192.0.2.53", "198.51.100.10", "udp", 53, 5299, "deny"),
    flow("WEB4", "ingress", "192.0.2.53", "198.51.100.10", "udp", 53, 5311, "deny"),
    flow("WEB4", "ingress", "192.0.2.53", "198.51.100.11", "tcp", 443, 443, "deny"),
    flow("WEB6", "egress", "2001:db8:1::53", "2001:db8:2::10", "tcp", 65535, 443, "permit"),
    flow("WEB6", "egress", "2001:db8:1::53", "2001:db8:2::10", "udp", 1, 5300, "permit"),
    flow("WEB6", "egress", "2001:db8:1::53", "2001:db8:2::10", "udp", 5300, 5310, "permit"),
    flow("WEB6", "egress", "2001:db8:1::53", "2001:db8:2::10", "udp", 5300, 5311, "deny"),
]


def config(platform):
    path = FIXTURES / ("sonic.json" if platform == "sonic" else f"{platform}.cfg")
    return path.read_text(encoding="utf-8")


def test_all_eight_platform_fixtures_evaluate_known_flows_without_forwarding_claim():
    for platform in PLATFORMS:
        report = check_acl_flows(platform, config(platform), json.dumps(FLOWS))
        assert report["passed_known_checks"] is True, platform
        assert report["forwarding_verified"] is False
        assert report["binding_checked"] is False
        assert len(report["results"]) == len(FLOWS)
        assert [row["row"] for row in report["results"]] == list(range(1, len(FLOWS) + 1))
        assert all(row["matched"] and row["actual"] == row["expected"] for row in report["results"])
        assert [row["sequence"] for row in report["results"]] == [
            10,
            20,
            20,
            90,
            90,
            90,
            10,
            20,
            20,
            90,
        ]


@pytest.mark.parametrize("platform,interface", BOUND.items())
def test_optional_interface_checks_both_named_list_bindings(platform, interface):
    report = check_acl_flows(platform, config(platform), json.dumps(FLOWS), interface=interface)
    assert report["passed_known_checks"] and report["binding_checked"]
    assert report["forwarding_verified"] is False


def test_first_matching_rule_obeys_ordered_deny_exceptions():
    early = (FIXTURES / "ordering/ios-early.cfg").read_text(encoding="utf-8")
    late = (FIXTURES / "ordering/ios-late.cfg").read_text(encoding="utf-8")
    exception_flows = [
        flow("WEB4", "ingress", "192.0.2.53", "198.51.100.10", "tcp", 40000, 443, "deny"),
        flow("WEB4", "ingress", "192.0.2.53", "198.51.100.10", "udp", 40000, 5300, "deny"),
        flow("WEB6", "egress", "2001:db8:1::53", "2001:db8:2::10", "tcp", 40000, 443, "deny"),
        flow("WEB6", "egress", "2001:db8:1::53", "2001:db8:2::10", "udp", 40000, 5300, "deny"),
    ]
    first = check_acl_flows("ios", early, json.dumps(exception_flows))
    second = check_acl_flows("ios", late, json.dumps(exception_flows))
    assert [r["sequence"] for r in first["results"]] == [5, 15, 5, 15]
    assert [r["sequence"] for r in second["results"]] == [10, 20, 10, 20]
    assert all(r["actual"] == "deny" for r in first["results"])
    assert all(r["actual"] == "permit" for r in second["results"])
    assert first["passed_known_checks"] and not second["passed_known_checks"]


def test_requested_interface_must_have_each_named_acl_in_requested_direction():
    source = config("ios")
    for bad in (
        source.replace("ip access-group WEB4 in", "ip access-group WEB4 out"),
        source.replace("ipv6 traffic-filter WEB6 out", "ipv6 traffic-filter OTHER out"),
        source.replace("interface GigabitEthernet0/1", "interface GigabitEthernet0/2"),
    ):
        with pytest.raises(ConfigError):
            check_acl_flows("ios", bad, json.dumps(FLOWS), interface="GigabitEthernet0/1")


@pytest.mark.parametrize(
    "flows",
    [
        "not json",
        "{}",
        "[]",
        json.dumps([dict(FLOWS[0], extra="not allowed")]),
        json.dumps([dict(FLOWS[0], **{"source-port": True})]),
        json.dumps([dict(FLOWS[0], **{"destination-port": 0})]),
        json.dumps([dict(FLOWS[0], protocol="icmp")]),
        json.dumps([dict(FLOWS[0], direction="incoming")]),
        json.dumps([dict(FLOWS[0], acl="UNKNOWN")]),
        json.dumps([dict(FLOWS[0], source="not-an-address")]),
        json.dumps([dict(FLOWS[0], source="2001:db8::1")]),
        json.dumps([dict(FLOWS[0], source="192.0.2.1/24")]),
        json.dumps([dict(FLOWS[6], source="2001:db8:1::53%eth0")]),
        json.dumps([dict(FLOWS[0], expected="accept")]),
        json.dumps([dict(FLOWS[0], **{"destination-port": 65536})]),
        json.dumps([dict(FLOWS[0], **{"source-port": 1.0})]),
        json.dumps(FLOWS).replace('"WEB4"', '"WEB4", "acl": "WEB4"', 1),
    ],
)
def test_rejects_malformed_or_unsupported_flow_inputs(flows):
    with pytest.raises(ConfigError):
        check_acl_flows("ios", config("ios"), flows)


@pytest.mark.parametrize(
    "selector,allowed",
    [
        ("eq 1001", {1001}),
        ("range 1001 1003", {1001, 1002, 1003}),
    ],
)
def test_both_transport_ports_must_match_the_same_rule(selector, allowed):
    candidate = config("ios").replace(
        "udp host 192.0.2.53 any range", f"udp host 192.0.2.53 {selector} any range"
    )
    cases = [
        dict(
            FLOWS[1],
            **{
                "source-port": src,
                "destination-port": dst,
                "expected": "permit" if src in allowed and dst == 5300 else "deny",
            },
        )
        for src in range(1000, 1005)
        for dst in (5299, 5300)
    ]
    result = check_acl_flows("ios", candidate, json.dumps(cases), "GigabitEthernet0/1")
    assert result["passed_known_checks"]
    assert {row["sequence"] for row in result["results"]} == {20, 90}


def test_rejects_acl_options_outside_known_flow_subset():
    unsupported = config("ios").replace("eq 443", "eq 443 established", 1)
    with pytest.raises(ConfigError):
        check_acl_flows("ios", unsupported, json.dumps(FLOWS))


def test_command_returns_success_for_matches_and_failure_for_mismatch_without_echoing_input(
    monkeypatch, capsys, tmp_path
):
    configuration = tmp_path / "config.cfg"
    flows = tmp_path / "flows.json"
    configuration.write_text(config("ios"), encoding="utf-8")
    flows.write_text(json.dumps(FLOWS), encoding="utf-8")

    def invoke():
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "rosetta",
                "check-acl",
                "ios",
                str(configuration),
                "--flows",
                str(flows),
                "--interface",
                "GigabitEthernet0/1",
            ],
        )
        main()

    invoke()
    report = json.loads(capsys.readouterr().out)
    assert report["passed_known_checks"] and not report["forwarding_verified"]

    changed = [dict(FLOWS[0], expected="deny")]
    flows.write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        invoke()
    assert exc.value.code == 1
    output = capsys.readouterr().out
    report = json.loads(output)
    assert not report["passed_known_checks"] and not report["results"][0]["matched"]
    assert "192.0.2.53" not in output and "198.51.100.10" not in output


def test_command_reports_invalid_input_as_exit_two_without_echoing_private_data(
    monkeypatch, capsys, tmp_path
):
    configuration = tmp_path / "config.cfg"
    flows = tmp_path / "flows.json"
    configuration.write_text(config("ios"), encoding="utf-8")
    flows.write_text('{"private-address":"192.0.2.53"}', encoding="utf-8")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "check-acl",
            "ios",
            str(configuration),
            "--flows",
            str(flows),
            "--interface",
            "GigabitEthernet0/1",
        ],
    )
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    assert "192.0.2.53" not in capsys.readouterr().err
