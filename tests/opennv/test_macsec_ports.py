"""Conservative MACsec attachment and cross-platform mapping checks."""

import pytest

from opennv_rosetta import ConfigError, parse, translate


@pytest.mark.parametrize(
    "interface",
    [
        "port-channel12",
        "Port-Channel11.12",
        "Ethernet1/1.10",
        "Vlan41",
        "Loopback100",
        "mgmt0",
        "Eth1/3/1.125",
    ],
)
def test_nxos_macsec_binding_rejects_unsupported_logical_interface(interface):
    native = f"interface {interface}\n macsec keychain LAB-MKA policy LAB-POLICY\n"
    with pytest.raises(ConfigError):
        parse("nxos", native)


def test_nxos_physical_macsec_binding_round_trips():
    native = "interface Ethernet1/1\n macsec keychain LAB-MKA policy LAB-POLICY\n"
    assert parse("nxos", translate("nxos", parse("nxos", native))) == parse("nxos", native)


def test_nxos_feature_gate_is_not_inferred_from_binding():
    native = "interface Ethernet1/1\n macsec keychain LAB-MKA policy LAB-POLICY\n"
    rendered = translate("nxos", parse("nxos", native))
    assert "feature macsec" not in rendered


def test_nonrepresentable_xr_fallback_fails_closed_on_nxos():
    native = (
        "macsec-policy LAB-POLICY\n cipher-suite GCM-AES-128\n!\n"
        "interface HundredGigE0/0/0/1\n"
        " macsec psk-keychain PRIMARY fallback-key-chain BACKUP policy LAB-POLICY\n"
    )
    with pytest.raises(ConfigError, match="physical Ethernet|without information loss"):
        translate("nxos", parse("iosxr", native))


@pytest.mark.parametrize(
    ("platform", "native"),
    [
        (
            "eos",
            "forwarding profile LAB-MACSEC-FWD\n macsec tagged forward\n exit\nexit\n"
            "interface Ethernet1/1\n l2-protocol forwarding profile LAB-MACSEC-FWD",
        ),
        (
            "sonic",
            '{"MACSEC_PROFILE":{"LAB":{"cipher_suite":"GCM-AES-128",'
            '"primary_cak":"LAB_PLACEHOLDER","primary_ckn":"LAB_PLACEHOLDER"}}}',
        ),
    ],
)
def test_unmodeled_hardware_profiles_fail_closed(platform, native):
    with pytest.raises(ConfigError):
        parse(platform, native)


@pytest.mark.parametrize("name", ["Ethernet1/12", "Eth1/1/2", "ethernet12/20"])
def test_nxos_port_grammar_including_breakout(name):
    source = f"interface {name}\n macsec keychain LAB-MKA policy LAB-POLICY\n"
    assert parse("nxos", translate("nxos", parse("nxos", source))) == parse("nxos", source)


def test_preconstructed_candidate_cannot_bypass_nxos_port_check():
    from opennv_rosetta import ROOT

    candidate = parse("nxos", "interface Ethernet1/1\n macsec keychain LAB-MKA policy LAB-POLICY\n")
    interface = candidate[ROOT]["interfaces"]["interface"][0]
    interface["name"] = interface["config"]["name"] = "port-channel9"
    with pytest.raises(ConfigError, match="physical Ethernet"):
        translate("nxos", candidate)
