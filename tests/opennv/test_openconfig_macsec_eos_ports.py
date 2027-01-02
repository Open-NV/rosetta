"""Physical MACsec policy bindings translate between IOS XE and EOS."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.openconfig import INTERFACES, from_openconfig, to_openconfig
from opennv_rosetta.openconfig_macsec import ROOT as MACSEC

SOURCE = "GigabitEthernet1"
TARGET = "Ethernet2"
POLICY = "mka policy LAB\n macsec-cipher-suite gcm-aes-xpn-256\n key-server priority 32\n"
IOSXE_PORT = "interface GigabitEthernet1\n macsec\n mka policy LAB\n"
EOS_POLICY = (
    "mac security\n profile LAB\n  cipher aes256-gcm-xpn\n  mka key-server priority 32\n !\n!\n"
)
EOS_PORT = "interface Ethernet2\n mac security profile LAB\n"


def _iosxe():
    return POLICY + IOSXE_PORT


def _export(os, text):
    native = parse(os, text)
    before = deepcopy(native)
    model = to_openconfig(native, platform=os)
    assert native == before
    return model


def _eos_model():
    return to_openconfig(parse("eos", EOS_POLICY + EOS_PORT), platform="eos")


@pytest.mark.parametrize("source", ["iosxe", "iosxe_sdwan"])
def test_iosxe_port_binding_maps_to_eos_and_back(source):
    model = _export(source, _iosxe())
    original = deepcopy(model)
    candidate = from_openconfig(model, platform="eos", interface_map={SOURCE: TARGET})
    rendered = translate("eos", candidate)
    assert "profile LAB" in rendered
    assert "cipher aes256-gcm-xpn" in rendered
    assert "mka key-server priority 32" in rendered
    assert f"interface {TARGET}\n mac security profile LAB\n" in rendered
    assert SOURCE not in rendered
    returned = _export("eos", rendered)
    reverse = from_openconfig(returned, platform=source, interface_map={TARGET: SOURCE})
    assert parse(source, translate(source, reverse)) == parse(source, _iosxe())
    checks = check_device("eos", rendered)
    assert "eos-macsec-key-provisioning-and-secured-port-review-required" in checks.candidate.issues
    assert model == original


@pytest.mark.parametrize("target", ["iosxe", "iosxe_sdwan"])
def test_eos_native_policy_and_port_binding_roundtrip(target):
    model = _eos_model()
    candidate = from_openconfig(model, platform=target, interface_map={TARGET: SOURCE})
    rendered = translate(target, candidate)
    assert "macsec-cipher-suite gcm-aes-xpn-256" in rendered
    assert "key-server priority 32" in rendered
    assert parse(target, rendered) == parse(target, _iosxe())
    returned = _export(target, rendered)
    assert returned == _export(target, _iosxe())
    assert returned[INTERFACES]["interface"][0]["name"] == SOURCE


def test_two_physical_ports_share_one_policy_and_preserve_bindings():
    raw = POLICY + IOSXE_PORT + "interface GigabitEthernet2\n macsec\n mka policy LAB\n"
    model = _export("iosxe", raw)
    mapping = {"GigabitEthernet1": "Ethernet2", "GigabitEthernet2": "Ethernet3"}
    native = translate("eos", from_openconfig(model, platform="eos", interface_map=mapping))
    assert native.splitlines().count(" profile LAB") == 1
    assert native.count("mac security profile LAB") == 2
    returned = _export("eos", native)
    assert returned[MACSEC]["mka"] == model[MACSEC]["mka"]
    bindings = returned[MACSEC]["interfaces"]["interface"]
    assert [(row["name"], row["mka"]["config"]["mka-policy"]) for row in bindings] == [
        ("Ethernet2", "LAB"),
        ("Ethernet3", "LAB"),
    ]


@pytest.mark.parametrize("window", [0, 65535])
def test_replay_window_edges_are_rejected_by_eos(window):
    model = _export("iosxe", _iosxe() + f" macsec replay-protection window-size {window}\n")
    with pytest.raises(ConfigError):
        from_openconfig(model, platform="eos", interface_map={SOURCE: TARGET})


def test_eos_requires_explicit_interface_mapping():
    model = _export("iosxe", _iosxe())
    with pytest.raises(ConfigError):
        from_openconfig(model, platform="eos")


@pytest.mark.parametrize(
    "name",
    ["GigabitEthernet1.10", "Port-channel1", "Loopback1", "GigabitEthernet1:1"],
)
def test_eos_rejects_non_physical_source_interface_names(name):
    model = _export("iosxe", _iosxe())
    row = model[MACSEC]["interfaces"]["interface"][0]
    row["config"]["name"] = row["name"] = name
    port = model[INTERFACES]["interface"][0]
    port["config"]["name"] = port["name"] = name
    with pytest.raises(ConfigError):
        from_openconfig(model, platform="eos", interface_map={name: TARGET})


def test_eos_rejects_orphaned_macsec_binding():
    model = _export("iosxe", _iosxe())
    del model[INTERFACES]
    with pytest.raises(ConfigError):
        from_openconfig(model, platform="eos", interface_map={SOURCE: TARGET})


def test_eos_rejects_repeated_or_colliding_interface_maps():
    model = _export("iosxe", _iosxe())
    with pytest.raises(ConfigError):
        from_openconfig(model, platform="eos", interface_map={SOURCE: TARGET, "Ethernet3": TARGET})
    two = _export(
        "iosxe",
        POLICY + IOSXE_PORT + "interface GigabitEthernet2\n macsec\n mka policy LAB\n",
    )
    with pytest.raises(ConfigError):
        from_openconfig(
            two,
            platform="eos",
            interface_map={"GigabitEthernet1": TARGET, "GigabitEthernet2": TARGET},
        )


@pytest.mark.parametrize(
    ("os", "raw"),
    [
        ("eos", "mac security\n profile LAB\n  traffic unprotected allow\n"),
        ("iosxe", POLICY + IOSXE_PORT + " mka pre-shared-key key-chain LAB\n"),
    ],
)
def test_unsupported_profile_options_and_keychain_fail_as_a_whole(os, raw):
    with pytest.raises(ConfigError):
        _export(os, raw)


@pytest.mark.parametrize("name", ["Ethernet0", "Ethernet1/0", "Ethernet2.10", "Management1"])
def test_reject_non_front_panel_destination(name):
    with pytest.raises(ConfigError):
        from_openconfig(_export("iosxe", _iosxe()), platform="eos", interface_map={SOURCE: name})


@pytest.mark.parametrize("profile", ["iosxe", "iosxe_sdwan"])
@pytest.mark.parametrize("kind", ["shared-policy", "distinct-policies"])
def test_cross_platform_examples_verify_every_port(profile, kind):
    def sample(os):
        cases = json.loads(Path(f"fixtures/research/{os}.json").read_bytes())
        key = f"{os.replace('_', '-')}-macsec-{kind}-two-ports"
        return next(row["native"] for row in cases if row["id"] == key)

    mapping = {f"GigabitEthernet{i}": f"Ethernet{i}" for i in (1, 2)}
    model = _export(profile, sample(profile))
    converted = from_openconfig(model, platform="eos", interface_map=mapping)
    assert converted == parse("eos", sample("eos"))
    returned = _export("eos", translate("eos", converted))
    reverse = {v: k for k, v in mapping.items()}
    assert from_openconfig(returned, platform=profile, interface_map=reverse) == parse(
        profile, sample(profile)
    )


def test_port_description_and_shutdown_survive_mapping():
    original = _iosxe() + " description EXTRANET\n shutdown\n"
    result = from_openconfig(
        _export("iosxe", original), platform="eos", interface_map={SOURCE: "Ethernet5/3/1"}
    )
    output = translate("eos", result)
    assert "interface Ethernet5/3/1\n" in output
    assert " description EXTRANET\n" in output
    assert " shutdown\n" in output
    assert " mac security profile LAB\n" in output
