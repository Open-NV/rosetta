"""GENEVE control scopes on Nexus hardware."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate
from opennv_rosetta.nxos_geneve import Projection, validate


@pytest.mark.parametrize("state", [True, False])
@pytest.mark.parametrize("scope", ["global", "analytics"])
def test_scope_and_explicit_negation(state, scope):
    header = "analytics\n " if scope == "analytics" else ""
    text = header + ("" if state else "no ") + "geneve enable\n"
    data = parse("nxos", text)
    assert data == {ROOT: {"nxos-geneve": {"profile": "nxos", scope + "-enabled": state}}}
    assert translate("nxos", data) == text
    checked = check_device("nxos", text, readback=text)
    assert not checked.passed_offline_checks
    assert "nxos-geneve-hardware-and-command-scope-review-required" in checked.candidate.issues
    assert [issue.code for issue in checked.candidate.unresolved] == (
        ["nxos-geneve-analytics-feature"] if header else []
    )


def test_explicit_feature_and_both_settings_survive_without_inheriting_state():
    text = "feature analytics\ngeneve enable\nanalytics\n no geneve enable\n"
    model = parse("nxos", text)
    assert model[ROOT]["nxos-geneve"] == {
        "profile": "nxos",
        "global-enabled": True,
        "analytics-enabled": False,
    }
    assert not check_device("nxos", text).candidate.unresolved
    assert parse("nxos", translate("nxos", model)) == model
    with pytest.raises(ConfigError):
        merge(model, parse("nxos", "no geneve enable\n"))


@pytest.mark.parametrize(
    "text",
    [
        "analytics",
        "analytics\n unsupported",
        "analytics\n geneve enable\nanalytics\n no geneve enable",
        "geneve enable\nno geneve enable",
        "analytics\n no geneve enable\n geneve enable",
        "interface Ethernet1/1\n geneve enable",
        "geneve enable extra",
        "no analytics\n geneve enable",
    ],
)
def test_invalid_scope_and_repetition(text):
    with pytest.raises(ConfigError):
        parse("nxos", text + "\n")


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"profile": "eos", "global-enabled": True},
        {"profile": "nxos"},
        {"profile": "nxos", "analytics-enabled": 1},
        {"profile": "nxos", "global-enabled": "false"},
        {"profile": "nxos", "global-enabled": True, "vni": 123},
    ],
)
def test_invalid_model(data):
    with pytest.raises(ConfigError):
        validate(data)


@pytest.mark.parametrize("other", ["ios", "iosxe", "iosxr", "iosxe_sdwan", "eos", "sonic", "vyos"])
def test_cannot_translate_nexus_setting_to_a_tunnel(other):
    with pytest.raises(ConfigError):
        Projection(other)
    with pytest.raises(ConfigError):
        translate(other, parse("nxos", "geneve enable\n"))
