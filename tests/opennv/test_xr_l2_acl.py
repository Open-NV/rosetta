"""Public API coverage for IOS XR Layer 2 IP ACL attachments."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate

V6 = """ipv6 access-list EDGE
 30 deny icmpv6 any any router-advertisement
 40 permit ipv6 any any
!
"""
V4 = """ipv4 access-list EDGE4
 10 deny ipv4 host 192.0.2.9 any
 20 permit ipv4 any any
!
"""
MAC = """ethernet-services access-list EDGEMAC
 10 permit host 0200.0000.0001 any
 90 deny any any
!
"""


def model(native):
    return parse("iosxr", native)


def test_public_bridge_main_port_ipv6_read_render_and_required_reference():
    native = (
        V6
        + "interface HundredGigE 0/0/0/23\n"
        + " l2transport\n !\n ipv6 access-group EDGE ingress\n!\n"
    )
    parsed = model(native)
    interface = parsed[ROOT]["interfaces"]["interface"][0]
    assert interface["config"]["xr-l2transport"] is True
    assert interface["config"]["access-group"] == [
        {"family": "ipv6", "direction": "in", "platform": "iosxr", "name": "EDGE"}
    ]
    acl = parsed[ROOT]["access-lists"]["cli-acl"][0]
    assert acl["name"] == "EDGE" and acl["platform"] == "iosxr"
    assert acl["family"] == "ipv6"
    rendered = translate("iosxr", parsed)
    assert parse("iosxr", rendered) == parsed
    assert "ipv6 access-group EDGE ingress" in rendered
    audit = check_device("iosxr", native.replace(V6, ""))
    assert audit.candidate.round_trip
    assert [item.code for item in audit.candidate.unresolved] == ["interface-acl"]
    assert not audit.passed_offline_checks


def test_compact_l2transport_header_and_existing_acl_forms():
    native = (
        V4
        + V6
        + MAC
        + "interface HundredGigE0/0/0/23 l2transport\n"
        + " ipv4 access-group EDGE4 ingress\n"
        + " ipv6 access-group EDGE ingress\n"
        + " ethernet-services access-group EDGEMAC ingress\n"
        + "!\n"
    )
    parsed = model(native)
    interface = parsed[ROOT]["interfaces"]["interface"][0]
    assert interface["config"]["xr-l2transport"] is True
    assert len(interface["config"]["access-group"]) == 2
    assert parse("iosxr", translate("iosxr", parsed)) == parsed


@pytest.mark.parametrize(
    "native",
    [
        "interface HundredGigE0/0/0/23 l2transport\n l2transport\n ipv6 access-group EDGE ingress\n",
        "interface HundredGigE0/0/0/23\n l2transport\n l2transport\n ipv6 access-group EDGE ingress\n",
        "ipv6 access-list EDGE\n 10 permit ipv6 any any\n"
        "interface HundredGigE0/0/0/23.10 l2transport\n ipv6 access-group EDGE ingress\n",
        "ipv6 access-list EDGE\n 10 permit ipv6 any any\n"
        "interface Serial0/0/0/0 l2transport\n ipv6 access-group EDGE ingress\n",
    ],
)
def test_invalid_l2_attachment_shapes_are_rejected(native):
    with pytest.raises(ConfigError):
        model(native)


@pytest.mark.parametrize("direction", ["ingress", "egress"])
@pytest.mark.parametrize("interface", ["HundredGigE0/0/0/23", "Bundle-Ether12"])
def test_physical_and_bundle_ports_support_both_directions(interface, direction):
    native = (
        V6 + f"interface {interface} l2transport\n" + f" ipv6 access-group EDGE {direction}\n!\n"
    )
    parsed = model(native)
    output = translate("iosxr", parsed)
    assert parse("iosxr", output) == parsed
    assert f"ipv6 access-group EDGE {direction}" in output


def test_direction_changed_readback_is_reported_as_mismatch():
    native = V6 + "interface HundredGigE0/0/0/23 l2transport\n ipv6 access-group EDGE ingress\n"
    readback = native.replace("EDGE ingress", "EDGE egress")
    audit = check_device("iosxr", native, readback=readback)
    assert audit.candidate.round_trip and audit.readback.round_trip
    assert audit.comparison == "different"


@pytest.mark.parametrize(
    "native",
    [
        V6 + "interface HundredGigE0/0/0/23 l2transport\n ipv6 access-group EDGE ingress\n"
        " ipv6 access-group OTHER ingress\n",
        V4 + "interface HundredGigE0/0/0/23 l2transport\n ipv4 access-group EDGE4 ingress\n"
        " ipv4 access-group EDGE4 ingress\n",
    ],
)
def test_duplicate_family_direction_bindings_are_rejected(native):
    with pytest.raises(ConfigError):
        model(native)


def test_routed_and_l2_transport_attachment_cannot_be_mixed():
    native = (
        V6
        + "interface HundredGigE0/0/0/23\n"
        + " ipv4 address 192.0.2.1 255.255.255.0\n"
        + " l2transport\n ipv6 access-group EDGE ingress\n"
    )
    with pytest.raises(ConfigError):
        model(native)


def test_l2_acl_model_cannot_be_translated_to_another_platform():
    parsed = model(
        V6 + "interface HundredGigE0/0/0/23 l2transport\n ipv6 access-group EDGE ingress\n"
    )
    with pytest.raises(ConfigError):
        translate("iosxe", parsed)


def test_hardware_and_direction_review_issues_are_specific():
    ingress = V6 + "interface HundredGigE0/0/0/23 l2transport\n ipv6 access-group EDGE ingress\n"
    ingress_audit = check_device("iosxr", ingress)
    assert "xr-l2-ip-acl-hardware-review-required" in ingress_audit.candidate.issues
    assert "xr-l2-ra-filter-review-required" in ingress_audit.candidate.issues
    assert "xr-l2-egress-acl-release-review-required" not in ingress_audit.candidate.issues

    egress = V6 + "interface HundredGigE0/0/0/23 l2transport\n ipv6 access-group EDGE egress\n"
    egress_audit = check_device("iosxr", egress)
    assert "xr-l2-ip-acl-hardware-review-required" in egress_audit.candidate.issues
    assert "xr-l2-egress-acl-release-review-required" in egress_audit.candidate.issues
    assert "xr-l2-ra-filter-review-required" not in egress_audit.candidate.issues


PORT = "interface HundredGigE0/0/0/23 l2transport\n"
INGRESS = PORT + " ipv6 access-group EDGE ingress\n"
STATS = "hw-module profile stats acl-permit\n"


@pytest.mark.parametrize(
    "earlier,shadow",
    [
        ("10 permit ipv6 any any", True),
        ("10 permit icmp any any", True),
        ("10 permit icmp any any 134", True),
        ("10 permit icmpv6 any any router-advertisement", True),
        ("10 permit icmpv6 host fe80::1 any router-advertisement", False),
        ("10 permit icmp any any 134 0", False),
        ("10 permit icmp any any 133", False),
        ("10 permit ipv6 any any dscp 7", False),
        ("10 permit ipv6 any any fragments", False),
        ("10 remark TRUSTED", False),
    ],
)
def test_earlier_permits_only_shadow_the_full_match_when_unconditional(earlier, shadow):
    text = V6.replace(" 30", f" {earlier}\n 30") + INGRESS
    report = check_device("iosxr", text)
    assert report.candidate.round_trip
    assert ("xr-l2-ra-deny-shadowed-by-permit" in report.candidate.issues) == shadow
    assert "xr-l2-ra-other-ipv6-traffic-review-required" not in report.candidate.issues


@pytest.mark.parametrize(
    "message,limited",
    [
        ("icmp any any 134", False),
        ("icmp any any 134 0", True),
        ("icmpv6 any host ff02::1 router-advertisement", True),
        ("icmpv6 fe80::/10 any router-advertisement", True),
        ("icmpv6 any any router-advertisement log", False),
    ],
)
def test_ra_filter_scope_and_missing_general_permit(message, limited):
    body = f"ipv6 access-list EDGE\n 10 deny {message}\n!\n"
    report = check_device("iosxr", body + INGRESS)
    assert report.candidate.round_trip and not report.passed_offline_checks
    assert ("xr-l2-ra-filter-limited-match-review-required" in report.candidate.issues) == limited
    assert "xr-l2-ra-other-ipv6-traffic-review-required" in report.candidate.issues
    assert "xr-l2-ra-filter-review-required" in report.candidate.issues


def test_review_depends_on_attachment_not_an_acl_elsewhere_in_the_file():
    text = V6 + V4 + PORT + " ipv4 access-group EDGE4 ingress\n"
    assert "xr-l2-ra-filter-review-required" not in check_device("iosxr", text).candidate.issues
    routed = V6 + INGRESS.replace(" l2transport", "")
    report = check_device("iosxr", routed, readback=V6 + INGRESS)
    assert report.comparison == "different"
    assert not any(issue.startswith("xr-l2-") for issue in report.candidate.issues)
    assert "xr-l2-ra-filter-review-required" in report.readback.issues


def test_permit_counters_conflict_with_bridged_ip_filters_only():
    conflict = "xr-l2-ip-acl-permit-statistics-conflict"
    text = V6 + INGRESS + "!\n"
    report = check_device("iosxr", text + STATS, readback=text + "no " + STATS)
    assert report.comparison == "different"
    assert conflict in report.candidate.issues and conflict not in report.readback.issues
    assert not report.candidate.passed and not report.readback.passed
    assert conflict not in check_device("iosxr", text).candidate.issues
    assert (
        conflict
        not in check_device("iosxr", text.replace(" l2transport", "") + STATS).candidate.issues
    )
    combined = STATS + "hw-module profile route scale lpm full-scale\n"
    controls = model(combined)[ROOT]["resource-controls"]
    assert controls["acl-permit-statistics"] is True and controls["lpm-mode"] == "full-scale"
    assert model(translate("iosxr", model(combined))) == model(combined)
    assert model("no " + STATS)[ROOT]["resource-controls"]["acl-permit-statistics"] is False
    with pytest.raises(ConfigError):
        model(STATS + "no " + STATS)


def test_dual_direction_and_three_families_do_not_collapse():
    text = V4 + V6 + MAC + "interface bundle-ether 120\n l2transport\n !\n"
    for group in (
        "ipv4 access-group EDGE4",
        "ipv6 access-group EDGE",
        "ethernet-services access-group EDGEMAC",
    ):
        text += f" {group} ingress\n {group} egress\n"
    data = model(text)
    assert len(data[ROOT]["interfaces"]["interface"][0]["config"]["access-group"]) == 4
    mac = data[ROOT]["mac-acl"]["mac-binding"]
    assert [(r["interface"], r["direction"]) for r in mac] == [
        ("Bundle-Ether120", "in"),
        ("Bundle-Ether120", "out"),
    ]
    output = translate("iosxr", data)
    assert model(output) == data
    assert not check_device("iosxr", text).candidate.unresolved
    assert "ethernet-services access-group EDGEMAC egress" in output
    assert check_device("iosxr", text, readback=output).comparison == "equivalent-model"


@pytest.mark.parametrize(
    "native",
    [
        MAC + "interface HundredGigE0/0/0/23\n ethernet-services access-group EDGEMAC egress\n",
        MAC + PORT + " ethernet-services access-group EDGEMAC egress\n" * 2,
        MAC + PORT + " ethernet-services access-group EDGEMAC out\n",
        V6 + PORT + " ipv6 access-group EDGE in\n",
        V6
        + "interface Bundle-Ether4.100 l2transport\n encapsulation dot1q 100\n ipv6 access-group EDGE ingress\n",
        V6 + "interface BVI1\n l2transport\n ipv6 access-group EDGE ingress\n",
        V6.replace("router-advertisement", "router-solicitation"),
        V6.replace("ipv6 access-list", "ipv4 access-list"),
        V6.replace("router-advertisement", "134"),
        V6.replace("router-advertisement", "router-advertisement 134"),
        V6.replace("router-advertisement", "router-advertisement nd-ns"),
        V6.replace("router-advertisement", ""),
        V6 + INGRESS + "!\ninterface HundredGigE0/0/0/23.100\n encapsulation dot1q 100\n",
    ],
)
def test_unsupported_combinations_do_not_round_trip(native):
    with pytest.raises(ConfigError):
        model(native)


def test_policy_with_real_bridge_membership_preserves_the_guard():
    text = (
        V6
        + INGRESS
        + "!\nl2vpn\n bridge group BUILDING\n  bridge-domain USERS\n   interface HundredGigE0/0/0/23\n"
        "   routed interface BVI10\n!\ninterface BVI10\n ipv4 address 192.0.2.1/24\n"
    )
    value = model(text)
    report = check_device("iosxr", text, readback=translate("iosxr", value))
    assert report.comparison in {"identical", "equivalent-model"}
    assert not report.candidate.unresolved
    assert "xr-l2-ra-filter-review-required" in report.candidate.issues
    assert "xr-ethernet-service-and-peer-review-required" in report.candidate.issues


def test_manual_data_cannot_relabel_an_xr_layer2_binding_or_profile():
    data = model(V6 + INGRESS)
    data[ROOT]["interfaces"]["interface"][0]["config"]["access-group"][0]["platform"] = "iosxe"
    with pytest.raises(ConfigError):
        validate(data)
    data = model(STATS)
    data[ROOT]["resource-controls"]["acl-permit-statistics"] = 1
    with pytest.raises(ConfigError):
        validate(data)


def test_readback_must_keep_rule_order_and_explicit_denial():
    earlier_permit = V6.replace(" 30", " 10 permit ipv6 any any\n 30")
    for change in [
        earlier_permit,
        V6.replace("deny", "permit"),
        V6.replace("any any router", "any host ff02::1 router"),
    ]:
        result = check_device("iosxr", V6 + INGRESS, readback=change + INGRESS)
        assert result.readback.round_trip and result.comparison == "different"
        assert not result.passed_offline_checks
