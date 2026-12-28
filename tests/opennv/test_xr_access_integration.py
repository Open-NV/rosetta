"""Exercise the documented physical-port fixtures through the public model API."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate

CASES = {
    row["id"]: row["native"]
    for row in json.loads((Path(__file__).parents[2] / "fixtures/hardware/iosxr.json").read_text())
    if row["id"].startswith(
        (
            "iosxr-8000-mab-",
            "iosxr-8000-mstp-",
            "iosxr-asr9k-port-mac-limit",
            "iosxr-asr9k-dai-ipsg",
        )
    )
}
RADIUS = "radius-server host 192.0.2.20 auth-port 1812 acct-port 1813 timeout 3 retransmit 2\n"
PORT = "HundredGigE0/0/0/2"


@pytest.mark.parametrize("identifier", sorted(CASES))
def test_xr_hardware_examples_require_operator_review(identifier):
    text = CASES[identifier]
    modeled = parse("iosxr", text)
    rendered = translate("iosxr", modeled)
    assert parse("iosxr", rendered) == modeled
    assert merge(modeled, modeled) == modeled
    audit = check_device("iosxr", text, readback=rendered)
    assert audit.candidate.round_trip and not audit.passed_offline_checks
    if "-mab-" in identifier:
        assert "dot1x-aaa-and-access-policy-review-required" in audit.candidate.issues
        assert {i.code for i in audit.candidate.unresolved} == {"xr-mab-radius-server"}
        assert rendered.count("interface " + PORT + "\n") == 1
    elif "-mstp-" in identifier:
        assert "xr-mstp-topology-and-recovery-review-required" in audit.candidate.issues
        assert {i.code for i in audit.candidate.unresolved} == {"xr-mstp-interface"}
    elif "-dai-ipsg" in identifier:
        assert "xr-attachment-binding-and-filter-review-required" in audit.candidate.issues
    else:
        assert "xr-mac-limit-action-and-recovery-review-required" in audit.candidate.issues
    for target in ("iosxe", "nxos", "eos", "iosxe_sdwan"):
        with pytest.raises(ConfigError):
            translate(target, modeled)


def test_radius_profile_and_interface_stay_together():
    text = (
        RADIUS
        + CASES["iosxr-8000-mab-single-host"].replace(
            f"interface {PORT}\n", f"interface {PORT}\n description LAB-EDGE\n"
        )
        + CASES["iosxr-8000-mstp-edge-bpduguard"]
    )
    model = parse("iosxr", text)
    assert model[ROOT]["xr-mab"]["dot1x-profile"][0]["interface"] == [PORT]
    output = translate("iosxr", model)
    assert parse("iosxr", output) == model
    assert output.splitlines().count("interface " + PORT) == 1
    assert output.index("dot1x profile LAB-MAB") < output.index("interface " + PORT)
    check = check_device("iosxr", output)
    assert not check.candidate.unresolved
    assert not check.passed_offline_checks


@pytest.mark.parametrize(
    "first,second",
    [
        ("iosxr-asr9k-port-mac-limit", "iosxr-asr9k-port-mac-limit-shutdown"),
        ("iosxr-asr9k-dai-ipsg", "iosxr-asr9k-dai-ipsg-source-only"),
        ("iosxr-8000-mstp-edge-bpduguard", "iosxr-8000-mstp-edge-bpduguard-root"),
        ("iosxr-8000-mab-single-host", "iosxr-8000-mab-single-host-reauth"),
    ],
)
def test_existing_access_protections_cannot_be_changed_by_silent_merge(first, second):
    with pytest.raises(ConfigError):
        merge(parse("iosxr", CASES[second]), parse("iosxr", CASES[first]))


@pytest.mark.parametrize("timer", ["060", "0600", "0", "1" * 5000, "６０"])
def test_mab_timer_rejects_noncanonical_or_excessive_digits(timer):
    source = CASES["iosxr-8000-mab-single-host"].replace("time 3600", "time " + timer)
    with pytest.raises(ConfigError):
        parse("iosxr", source)


def test_two_disjoint_authentication_profiles_stay_on_their_assigned_ports():
    a = CASES["iosxr-8000-mab-single-host"]
    b = CASES["iosxr-8000-mab-multi-auth"].split("\n", 1)[1]
    with pytest.raises(ConfigError):
        parse("iosxr", a + b)
    model = parse("iosxr", a + b.replace(PORT, "HundredGigE0/0/0/3"))
    assert len(model[ROOT]["xr-mab"]["dot1x-profile"]) == 2
    assert parse("iosxr", translate("iosxr", model)) == model
