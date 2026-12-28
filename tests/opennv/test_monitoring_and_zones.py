"""Integration across YANG, native syntax, rendering, references and device checks."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.references import check_references

ROOT_DIR = Path(__file__).resolve().parents[2]
PROM = "set service monitoring prometheus "
NODE = PROM + "node-exporter "
EVENT = "set service monitoring network-event event "
MEMORY = "memory free low-watermark processor "


def case(platform, key):
    rows = json.loads((ROOT_DIR / f"fixtures/research/{platform}.json").read_text())
    return next(row["native"] for row in rows if row["id"] == key)


def check(platform, native):
    model = parse(platform, native)
    rendered = translate(platform, model)
    assert parse(platform, rendered) == model
    assert merge(model, model) == model
    result = check_device(platform, native, readback=rendered)
    assert result.candidate.round_trip
    assert not result.passed_offline_checks
    return result.candidate


@pytest.mark.parametrize(
    "profile,key",
    [
        ("ios", "ios-rmon-absolute-threshold"),
        ("iosxe", "iosxe-rmon-local-error-log"),
        ("nxos", "nxos-rmon-local-error-log"),
        ("iosxr", "iosxr-ipsla-two-operation-timeout-trigger"),
        ("iosxe_sdwan", "iosxe-sdwan-low-watermark-70694"),
        ("vyos", "vyos-monitoring-host-textfile"),
        ("vyos", "vyos-monitoring-frr-peers"),
        ("vyos", "vyos-monitoring-frr-routing"),
        ("vyos", "vyos-monitoring-events"),
        ("vyos", "vyos-monitoring-vpp-stats"),
        ("vyos", "vyos-monitoring-tenant"),
        ("eos", "eos-ip-counters-layer3-out"),
        ("ios", "ios-zbf-ethernet-membership"),
        ("iosxe", "iosxe-zbf-tagged-membership"),
        ("iosxe_sdwan", "iosxe-sdwan-zone-pair-prerequisites"),
    ],
)
def test_profile_binding_and_explicit_review(profile, key):
    native = case(profile, key)
    report = check(profile, native)
    assert report.issues
    for target in {"ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr", "eos", "sonic", "vyos"} - {
        profile
    }:
        with pytest.raises(ConfigError):
            translate(target, parse(profile, native))


@pytest.mark.parametrize(
    "bad",
    [
        "0",
        "65536",
        "999999999999999999999999999",
        "-1",
        "123 444",
        "1.5",
        "0091",
    ],
)
def test_port_bounds(bad):
    with pytest.raises(ConfigError):
        parse("vyos", NODE + "port " + bad + "\n")


@pytest.mark.parametrize(
    "tail",
    [
        "node-exporter listen-address 192.0.2.300",
        "node-exporter listen-address fe80::1%eth0",
        "node-exporter listen-address 192.0.2.1/24",
        "node-exporter port 9100\n" + NODE + "port 9101",
        "node-exporter listen-address ::1\n" + NODE + "listen-address 0::1",
        "node-exporter vrf BAD/NAME",
        "node-exporter collectors textfile /untrusted",
        "node-exporter collectors anything",
        "node-exporter collector pim",
        "node-exporter stat-group nat44",
        "node-exporter port 9342\n" + PROM + "frr-exporter collector pim",
        "node-exporter port 9342\n"
        + NODE
        + "listen-address ::\n"
        + PROM
        + "frr-exporter listen-address 192.0.2.2",
        "frr-exporter listen-address 0.0.0.0\n" + PROM + "frr-exporter listen-address 0.0.0.0",
        "frr-exporter collector bgp peer-description wrong",
        "frr-exporter collector ospf-instance 0",
        "frr-exporter collector ospf-instance 65536",
        "frr-exporter collector bgp peer-group\n" + PROM + "frr-exporter collector bgp peer-group",
        "vpp-exporter listen-address 127.0.0.1",
        "vpp-exporter stat-group all",
        "vpp-exporter stat-group nodes\n" + PROM + "vpp-exporter stat-group nodes",
    ],
)
def test_exporter_malformed_scope_and_collisions(tail):
    with pytest.raises(ConfigError):
        parse("vyos", PROM + tail + "\n")


def test_vyos_prometheus_ownership_and_separate_blackbox_module():
    plan = case("vyos", "vyos-more-icmp-module") + case("vyos", "vyos-monitoring-tenant")
    m = parse("vyos", plan)
    assert "blackbox-module" in m[ROOT]["active-probes"]
    assert "blackbox-exporter" not in m[ROOT]["vyos-monitoring"]
    result = check("vyos", plan)
    assert not result.unresolved
    assert "vyos-exporter-listener-ownership-unverified" not in result.issues
    assert not check_references(m)
    unknown = parse("vyos", NODE + "vrf METRICS\n")
    assert [x.code for x in check_references(unknown)] == ["vyos-exporter-vrf"]
    assert not check_references(unknown, implicit_vrfs=("METRICS",))
    assert (
        "vyos-exporter-wildcard-listener-review-required"
        in check("vyos", NODE + "port 9101\n").issues
    )
    assert (
        "vyos-exporter-listener-ownership-unverified"
        in check("vyos", NODE + "listen-address 192.0.2.12\n").issues
    )


@pytest.mark.parametrize("tail", ["link\n" + EVENT + "link", "link script", "shell", "addr rule"])
def test_no_implicit_event_actions(tail):
    with pytest.raises(ConfigError):
        parse("vyos", EVENT + tail + "\n")


def test_loopback_lab_plan_is_scoped_and_quote_equivalent():
    text = (ROOT_DIR / "fixtures/captures/vyos/monitoring/candidate.set").read_text()
    model = parse("vyos", text)
    quoted = text.replace("127.0.0.1", "'127.0.0.1'").replace("9102", "'9102'")
    assert parse("vyos", quoted) == model
    assert model[ROOT]["vyos-monitoring"]["node-exporter"] == {
        "listen-address": ["127.0.0.1"],
        "port": 9102,
    }
    assert "vyos-exporter-wildcard-listener-review-required" not in check("vyos", text).issues


@pytest.mark.parametrize("value", ["0", "1", "65536", "4294967295"])
def test_processor_low_watermark_preserves_explicit_zero_and_maximum(value):
    text = MEMORY + value + "\n"
    m = parse("iosxe_sdwan", text)
    assert translate("iosxe_sdwan", m) == text
    assert m[ROOT]["system"]["config"]["sdwan-low-watermark"] == int(value)
    with pytest.raises(ConfigError):
        parse("iosxe", text)
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", text + text)


@pytest.mark.parametrize(
    "value", ["-1", "042", "4294967296", "42949672950", "absent", "80 percent"]
)
def test_invalid_processor_threshold(value):
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", MEMORY + value + "\n")


@pytest.mark.parametrize("os", ["ios", "iosxe", "nxos"])
def test_alarm_references_both_edges_and_local_log_only(os):
    alarm = "rmon alarm 20 1.3.6.1.2.1.2.2.1.10.1 60 delta rising-threshold 1000000 1 falling-threshold 0 2 owner LAB\n"
    checked = check(os, alarm)
    assert [issue.code for issue in checked.unresolved] == [
        "rmon-falling-event",
        "rmon-rising-event",
    ]
    assert not check(os, alarm + "rmon event 2 log\nrmon event 1 log\n").unresolved
    with pytest.raises(ConfigError):
        parse(os, alarm.replace("1.3.6.", "1." + "9" * 100 + "."))
    with pytest.raises(ConfigError):
        parse(os, alarm + "rmon event 2 trap\n")


def test_xr_ip_sla_parent_and_trigger_references():
    cfg = case("iosxr", "iosxr-ipsla-two-operation-timeout-trigger")
    assert translate("iosxr", parse("iosxr", cfg)).splitlines().count("ipsla") == 1
    assert not check("iosxr", cfg).unresolved
    partial = case("iosxr", "iosxr-ipsla-reaction-trigger-target")
    assert [x.code for x in check("iosxr", partial).unresolved] == [
        "xr-reaction-operation",
        "xr-reaction-target-operation",
    ]
    partial = case("iosxr", "iosxr-ipsla-threshold-reaction")
    assert [x.code for x in check("iosxr", partial).unresolved] == [
        "xr-reaction-operation",
        "xr-reaction-trigger",
    ]
    for bad in (partial.removeprefix("ipsla "), "ipsla\n " + partial.replace("\n", "\n ")):
        with pytest.raises(ConfigError):
            parse("iosxr", bad)


def test_eos_campaign_has_distinct_explicit_global_counter_steps():
    from lab.eos.campaign.run import filter_readback, get_case_set

    _, cases, markers = get_case_set("eos-counters-v1")
    assert markers == ("hardware counter feature ip",)
    assert len(cases) == 2
    for item, direction in zip(cases, ("in", "out"), strict=True):
        command = f"hardware counter feature ip {direction} layer3"
        assert [s["command"] for s in item["steps"]] == ["configure", command]
        assert item["expected"] == [command]
        assert filter_readback(command + "\n", [command])[0] == [command]
        assert not filter_readback("interface Ethernet1\n   " + command + "\n", [command])[0]
        report = check("eos", command + "\n")
        assert ("eos-egress-counter-dedicated-arp-review-required" in report.issues) == (
            direction == "out"
        )


@pytest.mark.parametrize(
    "native",
    [
        "interface GigabitEthernet1\n zone-member security self\n",
        "interface GigabitEthernet1\n zone-member security A\n zone-member security B\n",
        "interface GigabitEthernet1\n switchport mode access\n zone-member security A\n",
        "interface GigabitEthernet1\n zone-member security A\ninterface GigabitEthernet2\n vrf forwarding RED\n zone-member security A\n",
        "zone security A\n zone-member security B\n",
    ],
)
def test_bad_zone_membership(native):
    with pytest.raises(ConfigError):
        parse("iosxe", native)


def test_zone_attachment_order_membership_and_management_mode():
    cfg = case("iosxe", "iosxe-zbf-tagged-membership")
    m = parse("iosxe", cfg)
    assert not check_references(m)
    rendered = translate("iosxe", m)
    assert rendered.index("zone security INSIDE") < rendered.index("zone-member security INSIDE")
    assert [
        r.code
        for r in check_references(
            parse("iosxe", "interface GigabitEthernet1\n zone-member security LOST\n")
        )
    ] == ["zone-member-declaration"]
    assert "match protocol https" in translate(
        "iosxe", parse("iosxe", case("iosxe", "iosxe-firewall-zone-pair"))
    )
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", cfg)
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", "zone security A\n vpn 512\n")
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", "zone security A\n vpn 1\nzone security B\n vpn 1\n")
    native = "zone security A\n vpn 0\nzone security B\n vpn 1\n"
    assert [r.code for r in check("iosxe_sdwan", native).unresolved] == ["managed-zone-service-vpn"]
    m[ROOT]["interfaces"]["interface"][0]["config"]["zone-member"]["profile"] = "ios"
    with pytest.raises(ConfigError):
        validate(m)


@pytest.mark.parametrize("side", ["source INSIDE", "destination OUTSIDE"])
def test_application_aware_match_excluded_on_self_zone(side):
    native = case("iosxe", "iosxe-firewall-zone-pair")
    with pytest.raises(ConfigError):
        parse("iosxe", native.replace(side, side.split()[0] + " self"))
    with pytest.raises(ConfigError):
        parse("iosxe", native.replace("match protocol https", "match protocol gtp"))


def test_reaction_activation_is_never_inferred():
    from opennv_rosetta import xr_reactions

    text = case("iosxr", "iosxr-ipsla-threshold-reaction").split("  threshold type")[0]
    model = parse("iosxr", text)
    assert "xr-ipsla-threshold-type-unverified" in check("iosxr", text).issues
    assert "threshold type" not in translate("iosxr", model)
    settings = model[ROOT]["xr-reactions"]
    settings["operation"][0]["reaction"][0]["action"] = [{}]
    with pytest.raises(ConfigError):
        xr_reactions.validate(settings)


def test_eos_routed_counters_unavailable_on_virtual_image():
    from hashlib import sha256

    from lab.eos.campaign.validate_report import validate_report

    folder = ROOT_DIR / "fixtures/captures/eos/counters"
    path = folder / "trial-1.json"
    provenance = json.loads((folder / "provenance.json").read_text())
    assert len(validate_report(path)) == 2
    assert provenance["case_set_id"] == "eos-counters-v1"
    assert sha256(path.read_bytes()).hexdigest() == provenance["report_sha256"]
    assert (
        sha256((ROOT_DIR / "lab/eos/campaign/counters-v1.json").read_bytes()).hexdigest()
        == provenance["case_set_sha256"]
    )
    assert provenance["archive_checksum_verified"] is True
    assert provenance["network_mode"] == "none"
    assert provenance["tag"] == "opennv-rosetta-eos:4.35.8M"
    archive = json.loads((folder.parent / "mlag/provenance.json").read_text())
    assert archive["archive_sha512"] == provenance["archive_sha512"]
    report = json.loads(path.read_text())
    assert report["overall_status"] == "mismatches" and not report["raw_cli_output_retained"]
    for record in report["cases"]:
        assert record["status"] == "cli_rejected"
        assert record["commands"][1]["cli_reason"] == "unavailable_command"
        assert record["commands"][1]["attempts"] == 3
