"""Check EOS receive settings, tagged link selection and independent endpoint changes."""

from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.macsec_pair import check_macsec_pair
from opennv_rosetta.openconfig import to_openconfig

BASE = Path(__file__).parents[2] / "fixtures/devices/macsec"
A, B = [(BASE / f"eos-vlan-{side}.cfg").read_text() for side in "ab"]
PROFILE = "mac security\n profile WAN-A\n  "
WINDOW = "replay protection window 100"
DISABLED = "replay protection disabled"


def policy(text):
    return parse("eos", text)[ROOT]["macsec"]["policy"][0]["config"]


@pytest.mark.parametrize("text", [A, B])
def test_keyless_tagged_endpoints(text):
    model = parse("eos", text)
    assert translate("eos", model) == text
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="eos")
    assert policy(text)["eos-mka-rekey-period"] == 600
    assert policy(text)["replay-window"] == 100
    issues = check_device("eos", text).candidate.issues
    assert "eos-macsec-rekey-period-and-peer-review-required" in issues
    assert "eos-tagged-macsec-ceos-4-35-8m-rejection-review-required" in issues


def test_explicit_disabled_is_neither_omitted_nor_zero():
    missing = A.replace("  " + WINDOW + "\n", "")
    zero = A.replace(WINDOW, "replay protection window 0")
    disabled = A.replace(WINDOW, DISABLED)
    assert "eos-replay-disabled" not in policy(missing)
    assert "replay-window" not in policy(missing)
    assert policy(zero)["replay-window"] == 0
    assert "eos-replay-disabled" not in policy(zero)
    assert policy(disabled)["eos-replay-disabled"] is True
    assert "replay-window" not in policy(disabled)
    assert translate("eos", parse("eos", disabled)) == disabled
    report = check_device("eos", disabled, readback=zero)
    assert "eos-macsec-replay-disabled-review-required" in report.candidate.issues
    assert report.comparison != "identical"
    with pytest.raises(ConfigError):
        merge(parse("eos", PROFILE + DISABLED), parse("eos", PROFILE + WINDOW))


@pytest.mark.parametrize(
    "command",
    [
        "replay protection window -1",
        "replay protection window 4294967296",
        "replay protection window 10\n  replay protection window 20",
        "replay protection disabled\n  replay protection window 0",
        "replay protection window 1\n  replay protection disabled",
        "mka session rekey-period 29",
        "mka session rekey-period 100001",
        "mka session rekey-period 600\n  mka session rekey-period 60",
        "key PRIVATE_NAME 0 PRIVATE_DATA fallback",
        "replay protection enabled",
    ],
)
def test_unsupported_or_conflicting_commands(command):
    with pytest.raises(ConfigError) as error:
        parse("eos", PROFILE + command)
    assert "PRIVATE" not in str(error.value)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("eos-replay-disabled", False),
        ("eos-replay-disabled", 1),
        ("replay-window", True),
        ("replay-window", 4294967296),
        ("eos-mka-rekey-period", 10),
        ("eos-mka-rekey-period", 100001),
    ],
)
def test_structured_input_uses_same_limits(field, value):
    model = parse("eos", PROFILE + "mka key-server priority 10")
    model[ROOT]["macsec"]["policy"][0]["config"][field] = value
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize(
    "target", ["ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "sonic", "vyos"]
)
@pytest.mark.parametrize(
    "line", [DISABLED, "mka session rekey-period 600", "replay protection window 4294967295"]
)
def test_no_silent_scope_or_range_change(target, line):
    with pytest.raises(ConfigError):
        translate(target, parse("eos", PROFILE + line))


@pytest.mark.parametrize(("target", "maximum"), [("iosxr", 1024), ("nxos", 596000000)])
def test_shared_policy_window_obeys_destination_limit(target, maximum):
    model = parse("eos", PROFILE + f"replay protection window {maximum}")
    assert parse(target, translate(target, model)) == model
    with pytest.raises(ConfigError):
        translate(target, parse("eos", PROFILE + f"replay protection window {maximum + 1}"))


def pair(left=A, right=B):
    return check_macsec_pair("eos", left, "eos", right)


def test_pair_uses_on_wire_vlan_not_local_subinterface_numbers():
    result = pair()
    assert result.passed_pair_checks and not result.issues
    assert "eos-tagged-macsec-ceos-4-35-8m-rejection-review-required" in result.reviews
    for side in ("left", "right"):
        assert f"{side}-eos-vlan-macsec-platform-and-tag-review-required" in result.reviews
    assert "macsec-vlan-tag-mismatch" in pair(right=B.replace("vlan 20", "vlan 10")).issues
    physical = (
        B[B.index("mac security") : B.index("interface Ethernet3/1")]
        + "interface Ethernet3/1\n mac security profile WAN-B\n"
    )
    assert "macsec-different-attachment-scopes" in pair(right=physical).issues
    assert (
        "left-eos-macsec-parent-missing-routed-mode-or-shutdown"
        in pair(A.replace("no shutdown", "shutdown", 1)).issues
    )
    assert not pair(A.replace(" no switchport\n", "")).passed_pair_checks
    assert not pair(A.replace(" encapsulation dot1q vlan 20\n", "")).passed_pair_checks
    assert not pair(
        A.replace("interface Ethernet1\n no switchport\n no shutdown\n!\n", "")
    ).passed_pair_checks
    assert not pair(
        A.replace(
            " mac security profile WAN-A\n no shutdown", " mac security profile WAN-A\n shutdown"
        )
    ).passed_pair_checks


def test_pair_reports_directional_policies_without_exposing_names():
    report = pair(A.replace(WINDOW, DISABLED), B.replace("period 600", "period 60"))
    assert "left-eos-replay-protection-disabled" in report.reviews
    assert "eos-mka-rekey-period-differs" in report.reviews
    assert "WAN-A" not in str(report) and "Ethernet" not in str(report)
    missing = pair(right=B.replace("  mka session rekey-period 600\n", ""))
    assert "eos-mka-rekey-period-not-explicit-on-both" in missing.reviews
    assert (
        "replay-window-differs-by-direction"
        in pair(A.replace(WINDOW, "replay protection window 0")).reviews
    )
