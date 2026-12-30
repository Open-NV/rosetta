import pytest

from opennv_rosetta import ConfigError, check_device, merge, parse, translate
from opennv_rosetta.model import ROOT


def native_config(profile, *, option82=True, binding_mac="0000.0000.0020", guard=True):
    option = "ip dhcp snooping information option\n" if option82 and profile == "ios" else ""
    guard_command = (
        "ip verify source port-security" if profile == "ios" else "ip verify source mac-check"
    )
    security = " switchport port-security\n" if profile == "ios" else ""
    guard = f"{security} {guard_command}\n" if guard else ""
    return (
        "vlan 10\n!\nvlan 20\n!\n"
        "ip dhcp snooping\n" + option + "ip dhcp snooping vlan 10,20\n"
        "ip arp inspection vlan 10,20\n"
        "arp access-list DYNAMIC-HOSTS\n"
        " permit ip host 192.0.2.10 mac host 0000.0000.0010\n"
        "arp access-list STATIC-HOSTS\n"
        " permit ip host 192.0.2.20 mac host 0000.0000.0020\n"
        "ip arp inspection filter DYNAMIC-HOSTS vlan 10\n"
        "ip arp inspection filter STATIC-HOSTS vlan 20 static\n"
        f"ip source binding {binding_mac} vlan 20 192.0.2.20 interface GigabitEthernet1/0/2\n"
        "interface GigabitEthernet1/0/48\n"
        " switchport\n switchport mode trunk\n switchport trunk allowed vlan 10,20\n"
        " ip dhcp snooping trust\n ip arp inspection trust\n!\n"
        "interface GigabitEthernet1/0/2\n"
        " switchport\n switchport mode access\n switchport access vlan 20\n" + guard + "!\n"
    )


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_static_and_snooping_arp_filters_and_ip_mac_guard_integrate(profile):
    native = native_config(profile)
    candidate = parse(profile, native)
    device = candidate[ROOT]
    assert device["arp-inspection"]["filter"] == [
        {"name": "DYNAMIC-HOSTS", "vlan": [10]},
        {"name": "STATIC-HOSTS", "vlan": [20], "static": True},
    ]
    assert device["l2-protection"]["interface"][-1]["config"]["guard-mac"] == (
        "port-security" if profile == "ios" else "mac-check"
    )
    rendered = translate(profile, candidate)
    assert parse(profile, rendered) == candidate
    assert merge(candidate, candidate) == candidate

    checked = check_device(profile, native, readback=rendered)
    assert checked.comparison == "equivalent-model"
    assert not checked.passed_offline_checks
    expected = {
        "arp-inspection-host-permits-and-binding-review-required",
        "arp-inspection-static-implicit-deny-review-required",
        "l2-protection-source-mac-platform-review-required",
    }
    if profile == "ios":
        expected.add("l2-protection-option82-server-review-required")
    assert expected <= set(checked.candidate.issues)


def test_ios_mac_guard_requires_option82():
    with pytest.raises(ConfigError, match="Option 82"):
        parse("ios", native_config("ios", option82=False))


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", native_config("ios", binding_mac="0000.0000.00ff")),
        (
            "iosxe",
            native_config("iosxe").replace(
                "ip dhcp snooping vlan 10,20", "ip dhcp snooping vlan 10"
            ),
        ),
        (
            "iosxe",
            native_config("iosxe").replace(
                "ip verify source mac-check", "ip verify source port-security"
            ),
        ),
    ],
)
def test_reject_binding_filter_vlan_and_profile_guard_mismatches(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)


def test_ios_guard_without_port_security_is_rejected():
    with pytest.raises(ConfigError, match="explicit port security"):
        parse("ios", native_config("ios").replace(" switchport port-security\n", ""))


def test_static_filter_without_dhcp_scope_is_valid_but_mixed_filter_needs_each_source():
    static_only = (
        "vlan 20\n!\nip arp inspection vlan 20\n"
        "arp access-list STATIC-HOSTS\n"
        " permit ip host 192.0.2.20 mac host 0000.0000.0020\n"
        "ip arp inspection filter STATIC-HOSTS vlan 20 static\n"
    )
    assert "arp-inspection" in parse("iosxe", static_only)[ROOT]

    mixed_without_dhcp = static_only + (
        "arp access-list DYNAMIC-HOSTS\n"
        " permit ip host 192.0.2.10 mac host 0000.0000.0010\n"
        "ip arp inspection filter DYNAMIC-HOSTS vlan 10\n"
        "ip arp inspection vlan 10\n"
    )
    with pytest.raises(ConfigError):
        parse("iosxe", mixed_without_dhcp)


def test_merge_requires_review_for_arp_and_l2_replacements():
    original = parse("iosxe", native_config("iosxe"))
    changed = parse(
        "iosxe",
        native_config("iosxe")
        .replace("192.0.2.20", "192.0.2.21")
        .replace("0000.0000.0020", "0000.0000.0021"),
    )
    with pytest.raises(ConfigError, match="ARP inspection filters"):
        merge(changed, original)
