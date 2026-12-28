"""Tests for the profile-scoped MPLS/LDP projection."""

import pytest

from opennv_rosetta import parse, translate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.mpls import Projection, interface_lines, render, validate
from opennv_rosetta.native import inspect


def project(profile, text):
    projection = Projection(profile)
    for statement in inspect(profile, text).statements:
        projection.consume(statement)
    return projection.data()


@pytest.mark.parametrize(
    "profile,text,expected",
    [
        (
            "ios",
            "mpls ip\nmpls label protocol ldp\nmpls ldp router-id Loopback0 force\ninterface GigabitEthernet0/0\n mpls ip\n",
            {
                "forwarding": True,
                "label-protocol": "ldp",
                "router-id": "Loopback0",
                "router-id-force": True,
                "interface": [{"name": "GigabitEthernet0/0", "mpls-forwarding": True}],
            },
        ),
        (
            "iosxe",
            "ip cef\nmpls ip\nmpls label protocol ldp\nmpls ldp router-id Loopback0 force\ninterface GigabitEthernet0/0/0\n mpls ip\n",
            {
                "cef-enabled": True,
                "forwarding": True,
                "label-protocol": "ldp",
                "router-id": "Loopback0",
                "router-id-force": True,
                "interface": [{"name": "GigabitEthernet0/0/0", "mpls-forwarding": True}],
            },
        ),
        (
            "eos",
            "mpls ip\nmpls ldp\n neighbor 192.0.2.2 targeted\n",
            {
                "forwarding": True,
                "ldp-enabled": True,
                "targeted-neighbor": [{"address": "192.0.2.2"}],
            },
        ),
        (
            "iosxr",
            "mpls ldp\n router-id 192.0.2.1\n interface TenGigE0/0/0/2\n  address-family ipv4\n   discovery transport-address 192.0.2.1\n  !\n !\n!\n",
            {
                "ldp-enabled": True,
                "router-id": "192.0.2.1",
                "interface": [
                    {
                        "name": "TenGigE0/0/0/2",
                        "ldp-enabled": True,
                        "transport-address": "192.0.2.1",
                    }
                ],
            },
        ),
        (
            "iosxr",
            "mpls ldp\n vrf LAB-TRANSPORT\n  router-id 192.0.2.11\n !\n!\n",
            {
                "ldp-enabled": True,
                "ldp-vrf": [{"name": "LAB-TRANSPORT", "router-id": "192.0.2.11"}],
            },
        ),
        (
            "nxos",
            "install feature-set mpls\nfeature-set mpls\nfeature mpls static\nfeature mpls ldp\nmpls ldp configuration\n  router-id loopback0 force\n",
            {
                "nxos-feature-set-installed": True,
                "nxos-feature-set-enabled": True,
                "nxos-static-enabled": True,
                "ldp-enabled": True,
                "router-id": "loopback0",
                "router-id-force": True,
            },
        ),
        (
            "vyos",
            "set protocols mpls interface eth1\nset protocols mpls ldp router-id 192.0.2.60\nset protocols mpls ldp discovery transport-ipv4-address 192.0.2.60\nset protocols mpls ldp interface eth1\nset protocols mpls ldp targeted-neighbor ipv4 address 192.0.2.61\nset protocols mpls ldp targeted-neighbor ipv4 enable\nset protocols mpls ldp targeted-neighbor ipv4 hello-interval 5\nset protocols mpls ldp targeted-neighbor ipv4 hello-holdtime 15\n",
            {
                "router-id": "192.0.2.60",
                "transport-address": "192.0.2.60",
                "interface": [{"name": "eth1", "mpls-forwarding": True, "ldp-enabled": True}],
                "targeted-neighbor": [{"address": "192.0.2.61"}],
                "targeted-ipv4-enabled": True,
                "targeted-hello-interval": 5,
                "targeted-hello-holdtime": 15,
            },
        ),
    ],
)
def test_documented_profiles_project(profile, text, expected):
    data = project(profile, text)
    assert {k: v for k, v in data.items() if k != "profile"} == expected
    validate(data)
    if profile in {"ios", "iosxe"}:
        assert interface_lines(profile, expected["interface"][0]["name"], data) == ["mpls ip"]
    else:
        assert render(profile, data).endswith("\n")


def test_eos_targeted_neighbor_is_only_consumed_under_ldp_context():
    assert project("eos", "neighbor 192.0.2.2 targeted\n") is None
    assert project("eos", "mpls ldp\n neighbor 192.0.2.2 targeted\n")["targeted-neighbor"] == [
        {"address": "192.0.2.2"}
    ]
    rendered = render(
        "eos",
        {"profile": "eos", "ldp-enabled": True, "targeted-neighbor": [{"address": "192.0.2.2"}]},
    )
    assert rendered == "mpls ldp\n neighbor 192.0.2.2 targeted\n"
    assert project("eos", rendered)["targeted-neighbor"] == [{"address": "192.0.2.2"}]


def test_translation_and_cross_profile_data_fail_closed():
    data = {"profile": "ios", "forwarding": True}
    with pytest.raises(ConfigError):
        render("eos", data)
    with pytest.raises(ConfigError):
        validate({"profile": "ios", "targeted-neighbor": [{"address": "192.0.2.2"}]})
    with pytest.raises(ConfigError):
        validate({"profile": "vyos", "targeted-hello-interval": 0})
    with pytest.raises(ConfigError):
        validate(
            {"profile": "iosxr", "interface": [{"name": "Te0/0/0/0", "mpls-forwarding": True}]}
        )


def test_vyos_render_keeps_global_targeted_settings_separate_from_neighbor():
    data = {
        "profile": "vyos",
        "targeted-neighbor": [{"address": "192.0.2.61"}],
        "targeted-ipv4-enabled": True,
        "targeted-hello-interval": 5,
        "targeted-hello-holdtime": 15,
    }
    native = render("vyos", data)
    assert "set protocols mpls ldp targeted-neighbor ipv4 enable\n" in native
    assert "set protocols mpls ldp targeted-neighbor ipv4 address '192.0.2.61'\n" in native
    assert project("vyos", native) == data


@pytest.mark.parametrize(
    "profile,text",
    [
        ("ios", "interface GigabitEthernet0/0\n mpls ip\n mpls ip\n"),
        ("vyos", "set protocols mpls interface eth1\nset protocols mpls interface eth1\n"),
    ],
)
def test_duplicate_interface_mpls_statements_fail_closed(profile, text):
    projection = Projection(profile)
    with pytest.raises(ConfigError):
        for statement in inspect(profile, text).statements:
            projection.consume(statement)


def test_xr_address_family_header_is_consumed_only_with_transport_address():
    projection = Projection("iosxr")
    for statement in inspect(
        "iosxr", "mpls ldp\n interface TenGigE0/0/0/2\n  address-family ipv4\n"
    ).statements:
        projection.consume(statement)
    with pytest.raises(ConfigError):
        projection.data()
    assert project(
        "iosxr",
        "mpls ldp\n interface TenGigE0/0/0/2\n  address-family ipv4\n   discovery transport-address 192.0.2.1\n",
    )["interface"] == [
        {
            "name": "TenGigE0/0/0/2",
            "ldp-enabled": True,
            "transport-address": "192.0.2.1",
        }
    ]


def test_nxos_install_command_does_not_imply_feature_activation():
    data = project("nxos", "install feature-set mpls\n")
    assert data == {"profile": "nxos", "nxos-feature-set-installed": True}
    assert render("nxos", data) == "install feature-set mpls\n"
    both_ldp_forms = project(
        "nxos", "feature mpls ldp\nmpls ldp configuration\n  router-id loopback0 force\n"
    )
    assert both_ldp_forms["ldp-enabled"] is True
    assert render("nxos", both_ldp_forms).count("feature mpls ldp") == 1


def test_integrated_xr_transport_header_round_trips_strictly():
    candidate = (
        "mpls ldp\n interface TenGigE0/0/0/2\n  address-family ipv4\n"
        "   discovery transport-address 192.0.2.1\n  !\n !\n!\n"
    )
    typed = parse("iosxr", candidate)
    assert (
        typed["opennv-rosetta:device"]["mpls"]["interface"][0]["transport-address"] == "192.0.2.1"
    )
    assert parse("iosxr", translate("iosxr", typed)) == typed


def test_integrated_iosxe_cef_and_interface_forwarding_round_trip():
    candidate = "ip cef\nmpls ip\ninterface GigabitEthernet0/0/0\n mpls ip\n"
    typed = parse("iosxe", candidate)
    mpls = typed["opennv-rosetta:device"]["mpls"]
    assert mpls["cef-enabled"] is True
    assert mpls["interface"] == [{"name": "GigabitEthernet0/0/0", "mpls-forwarding": True}]
    assert parse("iosxe", translate("iosxe", typed)) == typed


@pytest.mark.parametrize(
    "profile,text",
    [
        (
            "ios",
            "mpls traffic-eng tunnels\ninterface GigabitEthernet0/0\n mpls traffic-eng tunnels\n",
        ),
        ("iosxe", "segment-routing mpls\nrouter ospf 10\n segment-routing mpls\n"),
        ("eos", "mpls rsvp\n no shutdown\nrouter isis LAB\n segment-routing mpls\n"),
        ("iosxr", "mpls traffic-eng\n interface TenGigE0/0/0/1\n"),
        ("nxos", "feature mpls segment-routing\n"),
    ],
)
def test_other_mpls_families_are_not_claimed(profile, text):
    assert project(profile, text) is None


@pytest.mark.parametrize(
    ("profile", "source"),
    [
        ("ios", "mpls ip\nmpls ip"),
        ("vyos", "set protocols mpls interface 'eth0 bad'"),
        ("iosxr", "mpls ldp\n interface Serial0/0/0/0"),
        ("iosxr", "mpls ldp\n vrf LAB"),
        ("nxos", "mpls ldp configuration"),
        ("eos", "mpls ldp\n no shutdown\n shutdown"),
        ("eos", "mpls ldp\n neighbor 192.0.2.5 targeted\n neighbor 192.0.2.5 targeted"),
    ],
)
def test_duplicate_empty_and_unsafe_native_mpls_forms(profile, source):
    with pytest.raises(ConfigError):
        parse(profile, source)


def test_nxos_configuration_alone_never_enables_a_feature():
    text = "mpls ldp configuration\n  router-id loopback7 force\n"
    assert translate("nxos", parse("nxos", text)) == text


def test_iosxe_forwarding_and_label_id_order():
    text = "interface Loopback1\n ip address 192.0.2.1 255.255.255.255\ninterface GigabitEthernet1\n mpls ip\nip cef\nmpls ip\nmpls ldp router-id Loopback1 force\n"
    model = parse("iosxe", text)
    rendered = translate("iosxe", model)
    assert (
        rendered.index("ip cef")
        < rendered.index("mpls ip")
        < rendered.index("interface GigabitEthernet1")
    )
    assert rendered.index("interface Loopback1") < rendered.index(
        "mpls ldp router-id Loopback1 force"
    )
    assert parse("iosxe", rendered) == model


def test_explicit_ldp_activation_is_independent_of_targeted_neighbor():
    for option, value in (("no shutdown", True), ("shutdown", False)):
        model = parse("eos", f"mpls ldp\n {option}\n neighbor 192.0.2.8 targeted\n")
        assert model["opennv-rosetta:device"]["mpls"]["ldp-admin-enabled"] is value
        assert parse("eos", translate("eos", model)) == model
