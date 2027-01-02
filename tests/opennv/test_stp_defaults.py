"""Global edge protection must stay distinct from a local override or a reset."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.model import merge
from opennv_rosetta.openconfig import to_openconfig

PROFILES = ("ios", "iosxe", "nxos", "eos")


def sample(profile, name):
    fixtures = Path(__file__).resolve().parents[2] / "fixtures/research"
    rows = json.loads((fixtures / (profile + ".json")).read_bytes())
    return next(r["native"] for r in rows if r["id"] == profile + "-stp-default-" + name)


@pytest.mark.parametrize(
    "profile,guard,filter_,expected",
    [
        (
            "ios",
            True,
            False,
            "spanning-tree portfast bpduguard default\n"
            "no spanning-tree portfast bpdufilter default\n",
        ),
        (
            "iosxe",
            True,
            True,
            "spanning-tree portfast edge bpduguard default\n"
            "spanning-tree portfast edge bpdufilter default\n",
        ),
        (
            "nxos",
            False,
            True,
            "no spanning-tree port type edge bpduguard default\n"
            "spanning-tree port type edge bpdufilter default\n",
        ),
        (
            "eos",
            True,
            True,
            "spanning-tree edge-port bpduguard default\n"
            "spanning-tree edge-port bpdufilter default\n",
        ),
    ],
)
def test_global_stp_edge_defaults_round_trip(profile, guard, filter_, expected):
    native = expected
    model = parse(profile, native)
    stp = model[ROOT]["system"]["config"]["stp-edge-defaults"]
    assert stp["profile"] == profile
    assert stp["bpdu-guard"] is guard
    assert stp["bpdu-filter"] is filter_
    assert translate(profile, model) == native
    assert parse(profile, translate(profile, model)) == model


def test_iosxe_accepts_and_preserves_unqualified_and_mixed_edge_spelling():
    native = (
        "spanning-tree portfast bpduguard default\nspanning-tree portfast edge bpdufilter default\n"
    )
    model = parse("iosxe", native)
    stp = model[ROOT]["system"]["config"]["stp-edge-defaults"]
    assert stp["bpdu-guard-portfast-edge"] is False
    assert stp["bpdu-filter-portfast-edge"] is True
    assert translate("iosxe", model) == native


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", "spanning-tree edge-port bpduguard default"),
        ("iosxe", "spanning-tree port type edge bpduguard default"),
        ("nxos", "spanning-tree portfast bpduguard default"),
        ("eos", "spanning-tree portfast bpdufilter default"),
        ("iosxe_sdwan", "spanning-tree portfast bpduguard default"),
        ("ios", "spanning-tree portfast bpduguard default extra"),
    ],
)
def test_global_stp_edge_defaults_reject_other_profiles_and_context(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize(
    "stp",
    [
        {"profile": "ios"},
        {"profile": "nxos", "bpdu-guard": True, "bpdu-guard-portfast-edge": True},
        {"profile": "iosxe_sdwan", "bpdu-guard": True},
    ],
)
def test_global_stp_edge_defaults_reject_invalid_shapes(stp):
    with pytest.raises(ConfigError):
        validate({ROOT: {"system": {"config": {"stp-edge-defaults": stp}}}})


@pytest.mark.parametrize("target", ["ios", "iosxe", "nxos", "eos"])
def test_global_stp_edge_defaults_cannot_render_to_another_profile(target):
    model = parse("ios", "spanning-tree portfast bpduguard default")
    if target == "ios":
        assert translate(target, model)
    else:
        with pytest.raises(ConfigError):
            translate(target, model)


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("setting", ["guard", "filter"])
def test_switch_default_requires_role_review_and_preserves_port_exceptions(profile, setting):
    raw = sample(profile, setting + "-exception")
    model = parse(profile, raw)
    default = model[ROOT]["system"]["config"]["stp-edge-defaults"]
    assert default["bpdu-" + setting] is True
    assert ("bpdu-guard" if setting == "filter" else "bpdu-filter") not in default
    assert parse(profile, translate(profile, model)) == model
    report = check_device(profile, raw)
    assert "stp-port-overrides-edge-default-review-required" in report.candidate.issues
    assert "stp-edge-defaults-operational-port-role-review-required" in report.candidate.issues
    assert ("stp-edge-default-filter-topology-review-required" in report.candidate.issues) == (
        setting == "filter"
    )
    with pytest.raises(ConfigError, match="inheritance"):
        to_openconfig(model, platform=profile)
    inherited = sample(profile, "inherited")
    assert (
        "stp-port-overrides-edge-default-review-required"
        not in check_device(profile, inherited).candidate.issues
    )
    assert "spanning-tree bpduguard" not in translate(profile, parse(profile, inherited))


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("setting", ["guard", "filter"])
def test_global_removal_is_intent_not_an_unrelated_port_change(profile, setting):
    head = sample(profile, setting)
    original = parse(profile, head)
    removal = parse(profile, sample(profile, setting + "-reset"))
    assert translate(profile, removal) == "no " + head
    assert merge(original, original) == original
    with pytest.raises(ConfigError):
        merge(removal, original)
    with pytest.raises(ConfigError):
        parse(profile, head + head)
    with pytest.raises(ConfigError):
        parse(profile, head + "no " + head)


@pytest.mark.parametrize("target", ["iosxe_sdwan", "vyos", "iosxr", "sonic"])
def test_unrelated_targets_never_drop_global_defaults(target):
    with pytest.raises(ConfigError):
        translate(target, parse("eos", sample("eos", "guard")))


def test_mixed_profiles_and_ambiguous_qualifiers_do_not_validate():
    source = parse("iosxe", sample("iosxe", "guard"))
    stp = source[ROOT]["system"]["config"]["stp-edge-defaults"]
    del stp["bpdu-guard-portfast-edge"]
    with pytest.raises(ConfigError):
        validate(source)
    for os, foreign in (("ios", "eos"), ("eos", "nxos"), ("ios", "iosxe")):
        original = parse(os, sample(os, "guard-exception"))
        other = parse(foreign, sample(foreign, "guard"))
        original[ROOT]["system"] = other[ROOT]["system"]
        with pytest.raises(ConfigError):
            validate(original)


@pytest.mark.parametrize(
    "profile,mode,spelling",
    [
        (profile, mode, "portfast" if mode == "portfast" else "portfast " + mode)
        for profile in ("ios", "iosxe")
        for mode in ("portfast", "edge", "network", "normal")
    ]
    + [("nxos", "edge", "port type edge"), ("nxos", "network", "port type network")],
)
@pytest.mark.parametrize("enable", [True, False])
def test_default_port_roles_are_separate_from_guard_and_filter(profile, mode, spelling, enable):
    raw = ("" if enable else "no ") + f"spanning-tree {spelling} default\n"
    candidate = parse(profile, raw)
    cfg = candidate[ROOT]["system"]["config"]["stp-edge-defaults"]
    assert cfg == {"profile": profile, "port-role": {"mode": mode, "enabled": enable}}
    assert translate(profile, candidate) == raw
    notes = check_device(profile, raw).candidate.issues
    assert ("stp-default-edge-uplink-and-loop-review-required" in notes) is (
        enable and mode in {"edge", "portfast"}
    )
    assert ("nxos-default-network-bridge-assurance-review-required" in notes) is (
        profile == "nxos" and mode == "network" and enable
    )
    with pytest.raises(ConfigError):
        to_openconfig(candidate, platform=profile)


@pytest.mark.parametrize("profile", ("ios", "iosxe", "nxos"))
def test_switch_wide_edge_role_and_guard_are_independent(profile):
    native = sample(profile, "protected-access")
    role, guard = native.splitlines()
    model = parse(profile, native)
    settings = model[ROOT]["system"]["config"]["stp-edge-defaults"]
    assert settings["bpdu-guard"] is True
    assert settings["port-role"] == {"mode": "edge", "enabled": True}
    assert translate(profile, model) == native
    assert parse(profile, guard + "\n" + role + "\n") == model
    with pytest.raises(ConfigError):
        parse(profile, native + role.replace("edge", "network") + "\n")
    with pytest.raises(ConfigError):
        parse(profile, native + "no " + guard + "\n")


@pytest.mark.parametrize(
    "profile,mode",
    [("eos", "edge"), ("nxos", "normal"), ("nxos", "portfast")],
)
def test_reject_a_role_from_another_switch_profile(profile, mode):
    with pytest.raises(ConfigError):
        validate(
            {
                ROOT: {
                    "system": {
                        "config": {
                            "stp-edge-defaults": {
                                "profile": profile,
                                "port-role": {"mode": mode, "enabled": True},
                            }
                        }
                    }
                }
            }
        )
