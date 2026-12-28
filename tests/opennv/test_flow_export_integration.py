"""Verify the combination of flow configuration, typed ACLs and interfaces."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.references import check_references

RESEARCH = Path(__file__).parents[2] / "fixtures/research"


def source(platform, case_id):
    examples = json.loads((RESEARCH / (platform + ".json")).read_text())
    return next(row["native"] for row in examples if row["id"] == case_id)


def test_managed_policy_children_share_one_parent():
    original = "policy\n app-visibility\n flow-visibility\n flow-visibility-ipv6"
    data = parse("iosxe_sdwan", original)
    assert data[ROOT]["flow-export"]["visibility"] == {"ipv4": True, "ipv6": True}
    rendered = translate("iosxe_sdwan", data)
    assert rendered.splitlines().count("policy") == 1
    assert parse("iosxe_sdwan", rendered) == data
    assert (
        "flow-export-manager-delivery-review-required"
        in check_device("iosxe_sdwan", original).candidate.issues
    )
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", "policy\n")
    with pytest.raises(ConfigError):
        translate("iosxe", data)


def test_flexible_export_check_reports_missing_references_independently():
    def part(kind):
        return source("iosxe", "iosxe-netflow-" + kind)

    monitor = part("monitor")
    port = part("interface-attach")
    assert {i.code for i in check_references(parse("iosxe", monitor))} == {
        "flow-monitor-record",
        "flow-monitor-exporter",
    }
    assert {i.code for i in check_references(parse("iosxe", port))} == {"flow-interface-monitor"}
    assert {i.code for i in check_references(parse("iosxe", part("exporter")))} == {
        "flow-exporter-source"
    }
    whole = (
        "interface Loopback0\n ip address 192.0.2.1 255.255.255.255\n"
        + part("record")
        + part("exporter")
        + monitor
        + port
    )
    data = parse("iosxe", whole)
    assert check_references(data) == ()
    native = translate("iosxe", data)
    assert (
        native.index("flow record") < native.index("flow monitor") < native.index("ip flow monitor")
    )
    assert parse("iosxe", native) == data
    result = check_device("iosxe", whole, readback=native)
    assert result.candidate.round_trip and not result.passed_offline_checks


@pytest.mark.parametrize(
    "platform,case_id",
    [
        ("ios", "ios-netflow-interface-attach"),
        ("iosxe", "iosxe-netflow-ipfix"),
        ("iosxr", "iosxr-netflow-exporter-sampler"),
        ("nxos", "nxos-netflow-monitor-attach"),
        ("eos", "eos-ipfix-sampled-tracker"),
        ("eos", "eos-ipfix-hardware-tracker"),
        ("vyos", "vyos-more-flow-export-version"),
        ("iosxe_sdwan", "iosxe-sdwan-flow-visibility-dual"),
    ],
)
def test_export_paths_are_bound_to_their_source_and_preserve_attachments(platform, case_id):
    native = source(platform, case_id)
    data = parse(platform, native)
    restored = translate(platform, data)
    assert parse(platform, restored) == data
    result = check_device(platform, native, readback=restored)
    assert result.candidate.round_trip
    assert "flow-export-collector-and-resource-review-required" in result.candidate.issues
    assert not result.passed_offline_checks
    with pytest.raises(ConfigError):
        translate("ios" if platform != "ios" else "iosxe", data)
