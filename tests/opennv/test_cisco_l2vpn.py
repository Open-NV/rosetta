import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_ethernet_xconnect_round_trip(profile):
    native = "interface GigabitEthernet0/0.120\n encapsulation dot1Q 120\n xconnect 192.0.2.2 120 encapsulation mpls\n"
    tree = parse(profile, native)
    assert tree[ROOT]["cisco-l2vpn"]["xconnect"] == [
        {"interface": "GigabitEthernet0/0.120", "peer": "192.0.2.2", "vc-id": 120}
    ]
    assert parse(profile, translate(profile, tree)) == tree
    report = check_device(profile, native)
    assert report.candidate.round_trip
    assert (
        "mpls-pseudowire-peer-and-l2vpn-service-impact-review-required" in report.candidate.issues
    )


def test_pseudowire_class_and_xconnect_reference_round_trip():
    native = "pseudowire-class LAB-PW\n encapsulation mpls\ninterface GigabitEthernet0/0/1.120\n xconnect 192.0.2.2 120 pw-class LAB-PW\n"
    tree = parse("iosxe", native)
    assert tree[ROOT]["cisco-l2vpn"]["xconnect"][0]["pw-class"] == "LAB-PW"
    assert parse("iosxe", translate("iosxe", tree)) == tree
    with pytest.raises(ConfigError):
        translate(
            "iosxe",
            {
                ROOT: {
                    "cisco-l2vpn": {
                        "profile": "iosxe",
                        "xconnect": [
                            {
                                "interface": "GigabitEthernet0/0/1.120",
                                "peer": "192.0.2.2",
                                "vc-id": 120,
                                "pw-class": "MISSING",
                            }
                        ],
                    }
                }
            },
        )


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_static_vfi_round_trip(profile):
    native = "l2 vfi LAB-VPLS manual\n vpn id 120\n neighbor 192.0.2.2 120 encapsulation mpls\n neighbor 192.0.2.3 120 encapsulation mpls\n!\n"
    tree = parse(profile, native)
    assert tree[ROOT]["cisco-l2vpn"]["vfi"][0] == {
        "name": "LAB-VPLS",
        "vpn-id": 120,
        "peers": [{"address": "192.0.2.2", "vc-id": 120}, {"address": "192.0.2.3", "vc-id": 120}],
    }
    assert parse(profile, translate(profile, tree)) == tree


def test_iosxe_vfi_id_and_bridge_domain_members_are_preserved():
    native = "l2 vfi LAB-VPLS manual\n vpn id 120\n neighbor 192.0.2.2 encapsulation mpls\nbridge-domain 120\n member vfi LAB-VPLS\n member GigabitEthernet0/0/1 service-instance 120\n"
    tree = parse("iosxe", native)
    service = tree[ROOT]["cisco-l2vpn"]
    assert service["vfi"][0]["vpn-id"] == 120
    assert service["bridge-attachment"][0]["members"] == [
        {"interface": "GigabitEthernet0/0/1", "service-instance": 120}
    ]
    assert parse("iosxe", translate("iosxe", tree)) == tree


@pytest.mark.parametrize(
    "native",
    [
        "interface Serial0/0\n xconnect 192.0.2.2 100 encapsulation mpls\n",
        "interface GigabitEthernet0/0.1\n xconnect 192.0.2.2 0 encapsulation mpls\n",
        "l2 vfi BAD manual\n neighbor 192.0.2.2 encapsulation mpls\n",
        "l2 vfi BAD manual\n vpn id 10\n neighbor 192.0.2.2 0 encapsulation mpls\n",
        "l2 vfi BAD manual\n vpn id 10\n neighbor 192.0.2.2 encapsulation l2tpv3\n",
    ],
)
def test_invalid_service_configurations_rejected(native):
    with pytest.raises(ConfigError):
        parse("iosxe", native)


def test_profile_binding_and_interface_reference_are_enforced():
    data = {
        ROOT: {
            "cisco-l2vpn": {
                "profile": "ios",
                "xconnect": [
                    {"interface": "GigabitEthernet0/0.120", "peer": "192.0.2.2", "vc-id": 120}
                ],
            }
        }
    }
    with pytest.raises(ConfigError):
        validate(data)
    with pytest.raises(ConfigError):
        translate(
            "iosxe",
            parse(
                "ios",
                "interface GigabitEthernet0/0.120\n xconnect 192.0.2.2 120 encapsulation mpls\n",
            ),
        )


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "additional",
    [
        "interface GigabitEthernet0/0.120\n encapsulation dot1q 120\n",
        "interface GigabitEthernet0/0.120\n encapsulation dot1q 120\n xconnect 192.0.2.2 121 encapsulation mpls\n",
        "interface GigabitEthernet0/0\n service instance 1 ethernet\n  encapsulation dot1q 120\n  bridge-domain 120\n",
        "interface Gi0/0\n service instance 1 ethernet\n  encapsulation dot1q 120\n  bridge-domain 120\n",
    ],
)
def test_port_mode_xconnect_owns_the_entire_ethernet_parent(profile, additional):
    native = "interface GigabitEthernet0/0\n xconnect 192.0.2.2 120 encapsulation mpls\n"
    with pytest.raises(ConfigError, match="Port-mode Ethernet xconnect"):
        parse(profile, native + additional)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_xconnect_cannot_use_an_explicit_switchport(profile):
    native = (
        "interface GigabitEthernet0/0\n switchport\n xconnect 192.0.2.2 120 encapsulation mpls\n"
    )
    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize(
    "native",
    [
        (
            "l2 vfi TEST manual\n vpn id 1\n bridge-domain 100\n neighbor 192.0.2.2 encapsulation mpls\n"
            "bridge-domain 200\n member vfi TEST\n"
        ),
        (
            "l2 vfi TEST manual\n vpn id 1\n bridge-domain 100\n neighbor 192.0.2.2 encapsulation mpls\n"
            "l2 vfi OTHER manual\n vpn id 2\n bridge-domain 100\n neighbor 192.0.2.3 encapsulation mpls\n"
        ),
        (
            "l2 vfi TEST manual\n vpn id 1\n bridge-domain 100\n neighbor 192.0.2.2 encapsulation mpls\n"
            "l2 vfi OTHER manual\n vpn id 2\n neighbor 192.0.2.3 encapsulation mpls\n"
            "bridge-domain 100\n member vfi OTHER\n"
        ),
    ],
)
def test_vfi_bridge_domains_have_one_consistent_vfi_owner(native):
    with pytest.raises(ConfigError, match="Conflicting VFI bridge-domain binding"):
        parse("iosxe", native)


def test_vfi_only_bridge_uses_canonical_omitted_member_list():
    native = (
        "l2 vfi TEST manual\n vpn id 1\n neighbor 192.0.2.2 encapsulation mpls\n"
        "bridge-domain 100\n member vfi TEST\n"
    )
    tree = parse("iosxe", native)
    assert tree[ROOT]["cisco-l2vpn"]["bridge-attachment"] == [{"id": 100, "vfi": "TEST"}]
    assert parse("iosxe", translate("iosxe", tree)) == tree
    direct_model = {
        ROOT: {
            "cisco-l2vpn": {
                "profile": "iosxe",
                "vfi": [{"name": "TEST", "vpn-id": 1, "peers": [{"address": "192.0.2.2"}]}],
                "bridge-attachment": [{"id": 100, "vfi": "TEST"}],
            }
        }
    }
    assert parse("iosxe", translate("iosxe", direct_model)) == direct_model
    direct_model[ROOT]["cisco-l2vpn"]["bridge-attachment"][0]["members"] = []
    with pytest.raises(ConfigError, match="Omit an empty bridge-domain member list"):
        validate(direct_model)
