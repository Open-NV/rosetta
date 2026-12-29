from types import SimpleNamespace

import pytest

from opennv_rosetta.ios_cgn import Projection, render, validate
from opennv_rosetta.model import ConfigError


def statement(command, *parents):
    return SimpleNamespace(command=command, parents=parents)


def test_global_cgn_mode_is_consumed_once_and_rendered_atomically():
    projection = Projection("iosxe")
    assert projection.consume(statement("ip nat settings mode cgn"))
    data = projection.data()
    assert data == {"profile": "iosxe", "mode": "cgn"}
    assert render("iosxe", data) == "ip nat settings mode cgn\n"


def test_projection_does_not_claim_other_commands_or_empty_state():
    projection = Projection("iosxe")
    assert (
        projection.consume(
            statement("ip nat pool LAB 198.51.100.1 198.51.100.2 netmask 255.255.255.0")
        )
        is False
    )
    assert projection.data() is None


@pytest.mark.parametrize(
    "command",
    [
        "ip nat settings mode invalid",
        "ip nat settings mode cgn overload",
        "ip nat settings mode",
        "ip nat settings mode CGN",
    ],
)
def test_other_nat_modes_and_extensions_are_rejected(command):
    with pytest.raises(ConfigError):
        Projection("iosxe").consume(statement(command))


def test_cgn_mode_must_be_global_and_must_not_repeat():
    with pytest.raises(ConfigError, match="scope"):
        Projection("iosxe").consume(statement("ip nat settings mode cgn", "router bgp 64512"))
    projection = Projection("iosxe")
    assert projection.consume(statement("ip nat settings mode cgn"))
    with pytest.raises(ConfigError, match="Repeated"):
        projection.consume(statement("ip nat settings mode cgn"))


@pytest.mark.parametrize("profile", ["ios", "iosxe_sdwan", "nxos", None])
def test_projection_is_autonomous_ios_xe_only(profile):
    with pytest.raises(ConfigError):
        Projection(profile)


@pytest.mark.parametrize(
    "data",
    [
        None,
        {},
        {"profile": "ios"},
        {"profile": "iosxe", "enabled": True},
        {"profile": []},
        {"profile": "iosxe"},
        {"profile": "iosxe", "mode": "disabled"},
    ],
)
def test_model_injection_is_exact_and_profile_bound(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_renderer_refuses_profile_change():
    with pytest.raises(ConfigError):
        render("ios", {"profile": "iosxe"})


@pytest.mark.parametrize("mode", ["cgn", "default"])
def test_iosxe_modes_have_explicit_ownership_and_require_review(mode):
    from opennv_rosetta import ROOT, check_device, merge, parse, translate

    text = f"ip nat settings mode {mode}\n"
    model = parse("iosxe", text)
    assert model == {ROOT: {"ios-cgn": {"profile": "iosxe", "mode": mode}}}
    assert translate("iosxe", model) == text
    for wrong in ("iosxe_sdwan", "ios", "nxos", "iosxr", "eos", "vyos", "sonic"):
        with pytest.raises(ConfigError):
            translate(wrong, model)
    check = check_device("iosxe", text, readback=text)
    assert "iosxe-cgn-mode-transition-and-outside-mapping-review-required" in check.candidate.issues
    assert not check.passed_offline_checks
    other = "cgn" if mode == "default" else "default"
    with pytest.raises(ConfigError):
        merge(model, parse("iosxe", f"ip nat settings mode {other}\n"))
    with pytest.raises(ConfigError):
        parse("iosxe", text + f"ip nat settings mode {other}\n")
