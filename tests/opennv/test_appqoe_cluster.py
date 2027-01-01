"""Configuration-only checks of AppQoE service nodes and their controller."""

import json
import sys
from dataclasses import asdict
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate
from opennv_rosetta.appqoe_cluster import PROFILE, check_cluster
from opennv_rosetta.cli import main
from opennv_rosetta.references import check_references

BASE = Path(__file__).parents[2]
EXAMPLES = BASE / "examples/appqoe"
CASES = {path.stem: path.read_text() for path in EXAMPLES.glob("*.cfg")}
CTRL = CASES["controller"]
NODE = CASES["external-node"]
SECOND = CASES["external-node-b"]
LOCAL = CASES["integrated"]
V6 = CASES["controller-v6"]


@pytest.mark.parametrize("name", CASES)
def test_saved_examples_have_no_dangling_references_or_cross_platform_rendering(name):
    cases = json.loads((BASE / "fixtures/research/iosxe_sdwan.json").read_bytes())
    text = CASES[name]
    assert next(r["native"] for r in cases if r["id"] == "iosxe-sdwan-appqoe-" + name) == text
    model = parse(PROFILE, text)
    assert not check_references(model)
    assert parse(PROFILE, translate(PROFILE, model)) == model
    assert not check_device(PROFILE, text).passed_offline_checks
    for target in ("iosxe", "ios", "iosxr", "nxos", "eos", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            translate(target, model)


def test_integrated_mode_preserves_unqualified_group_headers_and_one_overlay():
    combined = LOCAL.replace("sdwan\n", "sdwan\n omp\n  no shutdown\n")
    tree = parse(PROFILE, combined)
    app = tree[ROOT]["managed-services"]["appqoe"]
    assert app["controller-group"]["unqualified"] == [None]
    assert app["node-group"][0]["unqualified"] == [None]
    assert app["service-interface"] == [{"name": "VirtualPortGroup2", "enabled": True}]
    assert app["http-connect"] == {"enabled": True, "server-port": [80, 8080, 8088]}
    native = translate(PROFILE, tree)
    assert native.splitlines().count("sdwan") == 1
    assert native.splitlines().count("interface VirtualPortGroup2") == 1
    assert "service-insertion appnav-controller-group ACG-LOCAL" in native.splitlines()
    assert parse(PROFILE, native) == tree
    assert (
        "managed-appqoe-integrated-controller-address-unresolved"
        in check_device(
            PROFILE, combined.replace("appnav-controller 192.0.2.1", "appnav-controller 192.0.2.3")
        ).candidate.issues
    )


def test_ipv4_example_group_names_must_match_the_references_in_the_context():
    # Mirror the discrepancy in the published example with synthetic addresses.
    text = CTRL.replace("appqoe ACG-EDGE", "appqoe Test-ACgroup").replace(
        "appqoe SNG-APPQOE", "appqoe Test-SNGroup"
    )
    issues = check_references(parse(PROFILE, text))
    assert {i.code for i in issues} == {"appqoe-controller-group", "appqoe-service-node-group"}
    assert "Test-" not in repr(issues)
    assert "appqoe-unresolved-local-reference" in check_cluster(text, [NODE, SECOND]).issues


def test_external_cluster_validation_matches_ethernet_addresses_in_either_order():
    for controller, nodes in [(CTRL, [SECOND, NODE]), (V6, [CASES["external-node-v6"]])]:
        report = check_cluster(controller, nodes)
        assert report.passed_cluster_checks
        assert report.configured_nodes == report.matched_nodes == len(nodes)
        assert "appqoe-manager-deployment-and-live-optimization-review-required" in report.reviews
        assert "192.0.2." not in json.dumps(asdict(report))


@pytest.mark.parametrize(
    "old,new,issue",
    [
        ("site-id 42", "site-id 43", "appqoe-cluster-site-mismatch"),
        ("system-ip 198.51.100.111", "system-ip 198.51.100.112", "appqoe-duplicate-system-ip"),
        (
            " service-node 198.51.100.2",
            " service-node 198.51.100.1",
            "appqoe-node-local-handoff-unresolved",
        ),
        (
            " service-node 198.51.100.2",
            " service-node 198.51.100.255",
            "appqoe-node-local-handoff-unresolved",
        ),
        (
            " service-node 198.51.100.2",
            " service-node 203.0.113.1",
            "appqoe-node-local-handoff-unresolved",
        ),
        (
            " service-node 198.51.100.2",
            " service-node 192.0.2.11",
            "appqoe-private-service-address-reused-on-ethernet",
        ),
        ("192.0.2.11", "192.0.2.18", "appqoe-node-ethernet-address-unresolved"),
        ("GigabitEthernet2", "Loopback2", "appqoe-node-ethernet-address-unresolved"),
        (" no shutdown", " shutdown", "appqoe-node-ethernet-address-unresolved"),
        (
            " service-insertion appqoe",
            " no service-insertion appqoe",
            "appqoe-node-local-handoff-incomplete",
        ),
        (" device-role service-node\n", "", "appqoe-invalid-or-incomplete-input"),
        (
            "platform resource service-plane-heavy",
            "",
            "managed-appqoe-service-plane-resources-unconfirmed",
        ),
        (
            "sdwan appqoe tcpopt enable",
            "no sdwan appqoe tcpopt enable",
            "appqoe-node-tcp-optimization-unconfirmed",
        ),
    ],
)
def test_node_drift_is_redacted(old, new, issue):
    assert old in NODE
    report = check_cluster(CTRL, [NODE.replace(old, new), SECOND])
    assert not report.passed_cluster_checks and issue in report.issues
    assert all(
        value not in repr(report) for value in ("198.51.", "192.0.", "VirtualPortGroup", "SNG-")
    )


@pytest.mark.parametrize(
    "old,new,issue",
    [
        (
            "appnav-controller 192.0.2.1",
            "appnav-controller 192.0.2.5",
            "managed-appqoe-controller-interface-unresolved",
        ),
        (" vrf 200", " vrf 512", "managed-appqoe-dedicated-service-vpn-required"),
        ("vrf definition 200\n", "", "appqoe-unresolved-local-reference"),
        (" enable\n", "", "appqoe-enabled-external-controller-required"),
        (
            " service-node 192.0.2.11",
            " node-discovery enable\n service-node 192.0.2.11",
            "appqoe-static-node-list-required",
        ),
        (
            "service-node 192.0.2.12",
            "service-node 2001:db8::12",
            "managed-appqoe-incompatible-cluster-endpoints",
        ),
        (
            "service-node 192.0.2.12",
            "service-node 192.0.2.1",
            "managed-appqoe-incompatible-cluster-endpoints",
        ),
    ],
)
def test_controller_drift_blocks_an_otherwise_matching_site(old, new, issue):
    assert old in CTRL
    report = check_cluster(CTRL.replace(old, new), [NODE, SECOND])
    assert issue in report.issues and not report.passed_cluster_checks


def test_duplicate_or_missing_service_nodes_cannot_be_hidden_by_a_count():
    assert "appqoe-configured-node-missing" in check_cluster(CTRL, [NODE]).issues
    assert "appqoe-duplicate-node-address" in check_cluster(CTRL, [NODE, NODE]).issues
    assert not check_cluster(LOCAL, [NODE]).passed_cluster_checks
    for nodes in ([], [NODE] * 65):
        with pytest.raises(ConfigError):
            check_cluster(CTRL, nodes)


def test_control_family_is_distinct_from_traffic_family():
    node = CASES["external-node-v6"]
    assert check_cluster(V6, [node]).passed_cluster_checks
    local = V6.replace("cluster-type service-controller", "cluster-type integrated-service-node")
    assert (
        "managed-appqoe-ipv6-control-requires-external-nodes"
        in check_device(PROFILE, local).candidate.issues
    )


def test_limits_on_service_group_members_and_preservation_of_order():
    header = "service-insertion service-node-group appqoe SNG-APPQOE\n"
    entries = [f"192.0.2.{n}" for n in range(64, 0, -1)]
    source = header + "".join(f" service-node {address}\n" for address in entries)
    tree = parse(PROFILE, source)
    assert tree[ROOT]["managed-services"]["appqoe"]["node-group"][0]["service-node"] == entries
    assert parse(PROFILE, translate(PROFILE, tree)) == tree
    with pytest.raises(ConfigError):
        parse(PROFILE, source + " service-node 192.0.2.65\n")
    with pytest.raises(ConfigError):
        parse(PROFILE, source + header.replace("APPQOE", "APPQOE1") + " service-node 192.0.2.65\n")


@pytest.mark.parametrize(
    "source",
    [
        LOCAL.replace("service-node 192.0.2.2", "service-node 192.0.2.2\n service-node 192.0.2.3"),
        LOCAL.replace(
            "service-node-group SNG-APPQOE\n cluster-type",
            "service-node-group MISSING\n cluster-type",
        ),
        LOCAL.replace("VirtualPortGroup2", "GigabitEthernet2"),
        NODE.replace("198.51.100.2\n!", "224.1.1.1\n!"),
        CTRL.replace("service-node 192.0.2.11", "service-node 192.0.2.12"),
        CTRL.replace(
            "appnav-controller 192.0.2.1",
            "appnav-controller 192.0.2.1\n appnav-controller 192.0.2.2",
        ),
        CTRL.replace("description External", "device-role service-node\n description External"),
        CTRL.replace("cluster-type service-controller", "cluster-type bad"),
        CTRL + "service-insertion service-context appqoe/1\n enable\n",
        "service-insertion service-node-group UNBOUND\n service-node 192.0.2.3\n",
        "sdwan\n appqoe\n",
        "sdwan appqoe\n",
        "platform resource service-plane-heavy\n",
    ],
)
def test_malformed_or_unowned_configuration_fails_closed(source):
    with pytest.raises(ConfigError):
        parse(PROFILE, source)


def test_invalid_structured_addresses_bindings_and_merges_raise_before_render():
    for key, value in (
        ("controller", "bad\n shutdown"),
        ("description", "two\nlines"),
        ("vrf", "200\n!"),
    ):
        tree = parse(PROFILE, CTRL)
        tree[ROOT]["managed-services"]["appqoe"]["controller-group"][key] = value
        with pytest.raises(ConfigError):
            translate(PROFILE, tree)
    tree = parse(PROFILE, LOCAL)
    tree[ROOT]["managed-services"]["appqoe"]["service-interface"][0]["name"] = "VirtualPortGroup3"
    with pytest.raises(ConfigError):
        translate(PROFILE, tree)
    with pytest.raises(ConfigError):
        merge(parse(PROFILE, CTRL), parse(PROFILE, CTRL.replace("192.0.2.12", "192.0.2.13")))


def test_cli_reports_missing_node_without_identifying_data(monkeypatch, capsys):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "check-appqoe",
            str(EXAMPLES / "controller.cfg"),
            str(EXAMPLES / "external-node.cfg"),
        ],
    )
    with pytest.raises(SystemExit) as result:
        main()
    assert result.value.code == 1
    out = capsys.readouterr().out
    assert not json.loads(out)["passed_cluster_checks"]
    assert "192.0." not in out and "controller.cfg" not in out
