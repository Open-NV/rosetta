"""MACsec policy and attachment conversions. No device or key material required."""

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.cli import main
from opennv_rosetta.openconfig import INTERFACES, from_openconfig, to_openconfig
from opennv_rosetta.openconfig_macsec import ROOT as MACSEC

CISCO = ("iosxe", "iosxe_sdwan", "nxos", "iosxr")
PORT = "GigabitEthernet1"
XE = "mka policy LAB\n key-server priority 32\ninterface GigabitEthernet1\n macsec\n mka policy LAB\n"


def data(**settings):
    policy = {"name": "LAB", "config": {"name": "LAB", **settings}}
    return {MACSEC: {"mka": {"policies": {"policy": [policy]}}}}


def export(os, text):
    doc = parse(os, text)
    before = deepcopy(doc)
    result = to_openconfig(doc, platform=os)
    assert doc == before
    return result


def roundtrip(source, target, text):
    model = export(source, text)
    before = deepcopy(model)
    native = translate(target, from_openconfig(model, platform=target))
    assert model == before
    assert export(target, native) == model
    return model, native


@pytest.mark.parametrize(
    "suite", ["GCM_AES_128", "GCM_AES_256", "GCM_AES_XPN_128", "GCM_AES_XPN_256"]
)
@pytest.mark.parametrize("target", [*CISCO, "eos"])
def test_exact_cipher_and_priority_across_profiles(suite, target):
    native = f"macsec policy LAB\n cipher-suite {suite.replace('_', '-')}\n key-server-priority 0\n"
    expected = data(**{"macsec-cipher-suite": [suite], "key-server-priority": 0})
    assert export("nxos", native) == expected
    if target == "eos" and "XPN" not in suite:
        with pytest.raises(ConfigError):
            from_openconfig(expected, platform=target)
    else:
        assert roundtrip("nxos", target, native)[0] == expected


@pytest.mark.parametrize("offset", (0, 30, 50))
@pytest.mark.parametrize("policy", ("must-secure", "should-secure"))
def test_offset_and_failure_policy(offset, policy):
    raw = f"macsec-policy LAB\n conf-offset CONF-OFFSET-{offset}\n security-policy {policy}\n"
    doc, target = roundtrip("iosxr", "nxos", raw)
    assert doc == data(
        **{
            "confidentiality-offset": f"{offset}_BYTES",
            "security-policy": policy.upper().replace("-", "_"),
        }
    )
    assert f"security-policy {policy}" in target
    assert export("nxos", "macsec policy LAB\n key-server-priority 255") == data(
        **{"key-server-priority": 255}
    )
    with pytest.raises(ConfigError):
        from_openconfig(doc, platform="iosxe_sdwan")


@pytest.mark.parametrize("seconds", (30, 120, 65535))
def test_rekey_in_seconds(seconds):
    text = f"mac security\n profile LAB\n  mka session rekey-period {seconds}"
    doc, rendered = roundtrip("eos", "iosxe_sdwan", text)
    assert doc == data(**{"sak-rekey-interval": seconds})
    assert f"sak-rekey interval {seconds}" in rendered


@pytest.mark.parametrize("value", (True, False))
def test_managed_explicit_flags(value):
    flags = ("include-icv-indicator", "use-updated-eth-header", "delay-protection")
    raw = "mka policy LAB\n" + "".join(f" {'' if value else 'no '}{flag}\n" for flag in flags)
    doc, _ = roundtrip("iosxe_sdwan", "iosxe_sdwan", raw)
    assert doc == data(**dict.fromkeys(flags, value))
    with pytest.raises(ConfigError):
        from_openconfig(doc, platform="iosxe")


def test_sci_removal_is_distinct_from_explicit_false():
    text = "macsec policy LAB\n no include-sci\n"
    doc, output = roundtrip("nxos", "nxos", text)
    assert " no include-sci\n" in output
    assert doc == data(**{"include-sci": False})
    assert (
        "nxos-macsec-sci-omission-and-peer-review-required"
        in check_device("nxos", text).candidate.issues
    )
    with pytest.raises(ConfigError):
        from_openconfig(doc, platform="eos")
    capture = Path("fixtures/captures/eos/macsec-profile/observations.json")
    for read in ("first", "repeat"):
        raw = json.loads(capture.read_text())["phases"]["sci"][read]["config"]
        positive, target = roundtrip("eos", "nxos", raw)
        assert positive == data(**{"include-sci": True, "key-server-priority": 32})
        assert " include-sci\n" in target


@pytest.mark.parametrize(("source", "target"), [("iosxe", "iosxe_sdwan"), ("iosxe_sdwan", "iosxe")])
@pytest.mark.parametrize("window", [None, 0, 65535])
def test_explicit_wan_port_and_remapped_policy_reference(source, target, window):
    raw = XE + ("" if window is None else f" macsec replay-protection window-size {window}\n")
    doc, _ = roundtrip(source, target, raw)
    cfg = {"name": PORT, "enable": True}
    if window is not None:
        cfg["replay-protection"] = window
    assert doc[MACSEC]["interfaces"]["interface"] == [
        {"name": PORT, "config": cfg, "mka": {"config": {"mka-policy": "LAB"}}}
    ]
    dest = "TenGigabitEthernet0/0/2"
    candidate = from_openconfig(doc, platform=target, interface_map={PORT: dest})
    translated = translate(target, candidate)
    assert f"interface {dest}\n" in translated
    assert " mka policy LAB\n" in translated
    assert PORT not in translated
    assert parse(target, translated) == candidate
    assert doc[INTERFACES]["interface"][0]["name"] == PORT


@pytest.mark.parametrize(
    ("profile", "text"),
    [
        ("iosxe", XE.replace(" macsec\n", "")),
        ("iosxe", XE.replace(" mka policy LAB\n", " mka policy MISSING\n")),
        ("iosxe", XE + " mka pre-shared-key key-chain LAB-CHAIN\n"),
        ("iosxe", XE + " macsec replay-protection window-size 65536\n"),
        ("iosxe_sdwan", XE + " macsec access-control should-secure\n"),
        ("iosxe_sdwan", "mka policy LAB\n no confidentiality-offset"),
        ("nxos", "macsec policy LAB\n cipher-suite enforce-peer GCM-AES-128"),
        ("nxos", "macsec policy LAB\n window-size 0"),
        ("iosxr", "macsec-policy LAB\n vlan-tags-in-clear 1"),
        ("eos", "mac security\n profile LAB\n  no sci"),
        ("eos", "mac security\n profile LAB\n  traffic unprotected allow"),
        ("eos", "mac security\n profile LAB\n  replay protection disabled"),
        ("eos", "mac security\n profile LAB\n  mka session rekey-period 65536"),
    ],
)
def test_unrepresentable_native_fields_fail_as_a_whole(profile, text):
    model = parse(profile, text)
    with pytest.raises(ConfigError):
        to_openconfig(model, platform=profile)


@pytest.mark.parametrize(
    "field,value",
    [
        ("macsec-cipher-suite", ["GCM_AES_128", "GCM_AES_256"]),
        ("macsec-cipher-suite", []),
        ("macsec-cipher-suite", ["GCM_AES_128", "GCM_AES_128"]),
        ("key-server-priority", True),
        ("key-server-priority", 256),
        ("sak-rekey-interval", 0),
        ("sak-rekey-interval", 29),
        ("sak-rekey-interval", 65536),
        ("sak-rekey-on-live-peer-loss", False),
        ("confidentiality-offset", "10_BYTES"),
        ("security-policy", "IGNORED"),
    ],
)
def test_unsupported_openconfig_fields(field, value):
    with pytest.raises(ConfigError):
        from_openconfig(data(**{field: value}), platform="iosxe_sdwan")


@pytest.mark.parametrize("target", [None, "ios", "eos", "iosxr", "nxos", "sonic", "vyos"])
def test_no_implicit_change_of_port_role(target):
    with pytest.raises(ConfigError):
        from_openconfig(export("iosxe", XE), platform=target)


@pytest.mark.parametrize(
    "problem", ["orphan", "unknown", "disabled", "missing", "state", "keys", "key-chain"]
)
def test_attachment_rejects_incomplete_or_sensitive_input(problem):
    doc = export("iosxe", XE)
    row = doc[MACSEC]["interfaces"]["interface"][0]
    if problem == "orphan":
        del doc[INTERFACES]
    elif problem == "unknown":
        row["mka"]["config"]["mka-policy"] = "UNDECLARED"
    elif problem == "disabled":
        row["config"]["enable"] = False
    elif problem == "missing":
        del row["config"]["enable"]
    elif problem == "state":
        row["state"] = {"enable": True}
    elif problem == "keys":
        row["mka"]["mka-keys"] = {
            "mka-key": [{"id": "LAB", "config": {"id": "LAB", "key-clear-text": "PRIVATE_MARKER"}}]
        }
    else:
        row["mka"]["config"]["key-chain"] = "PRIVATE_MARKER"
    with pytest.raises(ConfigError) as error:
        from_openconfig(doc, platform="iosxe")
    assert "PRIVATE_MARKER" not in str(error.value)


def test_cli_combines_policies_with_unrelated_settings(tmp_path, monkeypatch, capsys):
    original = "hostname edge\nmacsec policy A\n key-server-priority 32\nmacsec policy B\n no include-sci\n"
    source = tmp_path / "source.cfg"
    source.write_text(original)
    monkeypatch.setattr(sys, "argv", ["rosetta", "parse", "nxos", str(source), "--openconfig"])
    main()
    doc = json.loads(capsys.readouterr().out)
    assert [p["name"] for p in doc[MACSEC]["mka"]["policies"]["policy"]] == ["A", "B"]
    path = tmp_path / "input.json"
    path.write_text(json.dumps(doc))
    monkeypatch.setattr(sys, "argv", ["rosetta", "translate", "nxos", str(path), "--openconfig"])
    main()
    assert parse("nxos", capsys.readouterr().out) == parse("nxos", original)
