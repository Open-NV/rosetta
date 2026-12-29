"""Exercise only synthetic, non-secret Catalyst 9500 references."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.macsec_pair import check_macsec_pair


def link(side):
    path = Path(__file__).parents[2] / "fixtures/hardware/iosxe.json"
    return next(
        row["native"]
        for row in json.loads(path.read_bytes())
        if row["id"] == f"iosxe-macsec-fallback-{side}"
    )


def binding(model):
    return model[ROOT]["interfaces"]["interface"][0]["config"]["macsec"]


@pytest.mark.parametrize("action", ["must-secure", "should-secure"])
@pytest.mark.parametrize("backup", [True, False])
def test_xe_port_controls_are_explicit(action, backup):
    native = link("a").replace("must-secure", action)
    if not backup:
        native = native.replace(" fallback key-chain RESERVE-A", "")
    model = parse("iosxe", native)
    fields = binding(model)
    assert fields == {
        "key-chain": "PRIMARY-A",
        "access-control": action,
        "policy": "LAB-STRICT-A",
        "network-link": True,
        "replay-window": 64,
        **({"fallback-key-chain": "RESERVE-A"} if backup else {}),
    }
    rendered = translate("iosxe", model)
    assert (" fallback key-chain RESERVE-A" in rendered) == backup
    assert f" macsec access-control {action}\n" in rendered
    assert parse("iosxe", rendered) == model
    check = check_device("iosxe", native)
    assert (
        "macsec-fallback-port-key-lifetime-and-peer-review-required" in check.candidate.issues
    ) == backup
    if backup:
        assert not check.passed_offline_checks


@pytest.mark.parametrize(
    "variant",
    [
        "PRIMARY-A fallback key-chain PRIMARY-A",
        "PRIMARY-A fallback-key-chain RESERVE-A",
        "PRIMARY-A fallback key-chain",
        "PRIMARY-A fallback key-chain RESERVE-A fallback key-chain OTHER",
        "PRIMARY-A fallback key-chain RESERVE-A\n mka pre-shared-key key-chain OTHER",
    ],
)
def test_reject_ambiguous_or_cross_profile_fallback(variant):
    with pytest.raises(ConfigError):
        parse("iosxe", link("a").replace("PRIMARY-A fallback key-chain RESERVE-A", variant))


@pytest.mark.parametrize(
    "name", ["Loopback9", "Vlan100", "TenGigabitEthernet1/0/11.30", "Port-channel9"]
)
def test_fallback_rejects_logical_ports_in_both_directions(name):
    with pytest.raises(ConfigError):
        parse("iosxe", link("a").replace("TenGigabitEthernet1/0/11", name))
    model = parse("iosxe", link("a"))
    port = model[ROOT]["interfaces"]["interface"][0]
    port["name"] = port["config"]["name"] = name
    with pytest.raises(ConfigError):
        translate("iosxe", model)


def test_no_implicit_or_identical_primary_and_no_managed_mode_leak():
    for primary in [None, "RESERVE-A"]:
        model = parse("iosxe", link("a"))
        fields = binding(model)
        if primary is None:
            del fields["key-chain"]
        else:
            fields["key-chain"] = primary
        with pytest.raises(ConfigError):
            translate("iosxe", model)
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", link("a").replace(" macsec network-link\n", " macsec\n"))
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", parse("iosxe", link("a")))


def test_fallback_comparison_distinguishes_review_from_conflict():
    a, b = link("a"), link("b")
    aligned = check_macsec_pair("iosxe", a, "iosxe", b)
    assert aligned.passed_pair_checks
    assert "fallback-key-coverage-asymmetric" not in aligned.reviews
    assert "left-fallback-eligibility-and-key-lifetime-review-required" in aligned.reviews
    one = check_macsec_pair("iosxe", a, "iosxe", b.replace(" fallback key-chain RESERVE-B", ""))
    assert "fallback-key-coverage-asymmetric" in one.reviews
    conflict = check_macsec_pair("iosxe", a, "iosxe", b.replace("must-secure", "should-secure"))
    assert not conflict.passed_pair_checks and "failure-policy-mismatch" in conflict.issues
    for missing, issue in [
        (" macsec network-link\n", "left-network-link-not-explicit"),
        (
            " mka pre-shared-key key-chain PRIMARY-A fallback key-chain RESERVE-A\n",
            "left-psk-chain-not-explicit",
        ),
    ]:
        incomplete = check_macsec_pair("iosxe", a.replace(missing, ""), "iosxe", b)
        assert not incomplete.passed_pair_checks and issue in incomplete.issues


@pytest.mark.parametrize(
    "platform,prefix,suffix,extra",
    [
        ("iosxe", "mka pre-shared-key key-chain P", "", " fallback key-chain B"),
        ("iosxe_sdwan", "mka pre-shared-key key-chain P", "", " fallback-key-chain B"),
        ("iosxr", "macsec psk-keychain P", " policy LAB", " fallback-key-chain B"),
    ],
)
@pytest.mark.parametrize(
    "first,second", [(True, False), (False, True), (True, True), (False, False)]
)
def test_key_chain_command_cannot_merge_old_fallback(
    platform, prefix, suffix, extra, first, second
):
    port = "TenGigE0/0/0/1" if platform == "iosxr" else "TenGigabitEthernet0/0/1"
    start = f"interface {port}\n"
    if platform != "iosxr":
        start += " mka policy LAB\n"
    commands = [f" {prefix}{extra if included else ''}{suffix}\n" for included in (first, second)]
    for command in commands:
        parse(platform, start + command)
    with pytest.raises(ConfigError, match="Repeated MACsec key-chain"):
        parse(platform, start + "".join(commands))
    response = check_macsec_pair(platform, start + "".join(commands), "iosxe", link("b"))
    assert not response.passed_pair_checks and "left-configuration-invalid" in response.issues
