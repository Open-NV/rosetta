"""Profile-specific aging and reviewed unicast discard are distinct from port membership."""

from copy import deepcopy

import pytest

from opennv_rosetta import (
    ROOT,
    ConfigError,
    check_device,
    mac_aging,
    merge,
    parse,
    static_fdb,
    translate,
    validate,
)

PROFILES = ("ios", "iosxe", "nxos", "eos")
TIMER = "mac address-table aging-time "
MAC = "0200.0000.0240"
DROP = f"mac address-table static {MAC} vlan 240 drop\n"


@pytest.mark.parametrize("profile", PROFILES)
def test_global_aging_boundaries_and_omission(profile):
    low, high = (120, 918000) if profile == "nxos" else (10, 1000000)
    for seconds in (0, low, 300, high):
        raw = f"{TIMER}{seconds}\n"
        model = parse(profile, raw)
        assert model == {ROOT: {"mac-aging": {"profile": profile, "global-seconds": seconds}}}
        assert parse(profile, translate(profile, model)) == model
        review = check_device(profile, raw).candidate
        assert review.round_trip and not review.passed
        assert ("mac-aging-disabled" in review.issues) == (seconds == 0)
        with pytest.raises(ConfigError):
            translate("eos" if profile != "eos" else "iosxe", model)
    for bad in (low - 1, high + 1, -1, "01", "00", "3.1", "0" * 5000, "1" * 5500, ""):
        with pytest.raises(ConfigError):
            parse(profile, f"{TIMER}{bad}\n")
    assert "mac-aging" not in parse(profile, "hostname lab\n")[ROOT]


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_per_vlan_timers_require_references_but_never_create_a_vlan(profile):
    raw = TIMER + "600\n" + TIMER + "0 vlan 4094\n" + TIMER + "10 vlan 1\n"
    candidate = parse(profile, raw)
    assert candidate[ROOT] == {
        "mac-aging": {
            "profile": profile,
            "global-seconds": 600,
            "vlan-timer": [{"vlan": 1, "seconds": 10}, {"vlan": 4094, "seconds": 0}],
        }
    }
    assert parse(profile, translate(profile, candidate)) == candidate
    audit = check_device(profile, raw).candidate
    assert {"mac-aging-vlan"} == {i.code for i in audit.unresolved}
    assert not check_device(profile, "vlan 4094\nvlan 1\n" + raw).candidate.unresolved
    with pytest.raises(ConfigError):
        merge(candidate, parse(profile, TIMER + "20 vlan 1\n"))


def test_xe_routed_timer_is_not_a_global_or_vlan_override():
    native = TIMER + "120 routed-mac\n" + TIMER + "0\n" + TIMER + "300 vlan 20\n"
    c = parse("iosxe", native)
    assert c[ROOT]["mac-aging"] == {
        "profile": "iosxe",
        "global-seconds": 0,
        "routed-seconds": 120,
        "vlan-timer": [{"vlan": 20, "seconds": 300}],
    }
    assert parse("iosxe", translate("iosxe", c)) == c
    for other in ("ios", "iosxe_sdwan", "nxos", "eos", "iosxr", "vyos", "sonic"):
        with pytest.raises(ConfigError):
            parse(other, TIMER + "120 routed-mac\n")


@pytest.mark.parametrize("profile", PROFILES)
def test_reset_duplicate_and_scope_errors_fail_closed(profile):
    for raw in (
        "no " + TIMER.strip(),
        "default " + TIMER.strip(),
        TIMER + "300\n" + TIMER + "300",
        TIMER + "300 vlan 0",
        TIMER + "300 vlan 4095",
        TIMER + "300 vlan 01",
        TIMER + "300 vlan 120\n" + TIMER + "0 vlan 120",
        TIMER + "300 vlan 119-122",
        TIMER + "120 routed-mac\n" + TIMER + "360 routed-mac",
        TIMER + "120 routed-mac vlan 101",
        "interface Ethernet1\n " + TIMER + "200",
    ):
        with pytest.raises(ConfigError):
            parse(profile, raw + "\n")
    if profile in {"nxos", "eos"}:
        with pytest.raises(ConfigError):
            parse(profile, TIMER + "300 vlan 101\n")


@pytest.mark.parametrize(
    "bad",
    [
        {"global-seconds": True},
        {"global-seconds": 1.5},
        {"global-seconds": None},
        {"routed-seconds": "120"},
        {"vlan-timer": []},
        {"vlan-timer": [{"vlan": True, "seconds": 120}]},
        {"vlan-timer": [{"vlan": 1, "seconds": False}]},
        {"global-seconds": 0, "unknown": 1},
        {"vlan-timer": [{"vlan": 220, "seconds": 5}]},
        {},
    ],
)
def test_invalid_model_never_renders(bad):
    data = {"profile": "iosxe", **bad}
    with pytest.raises(ConfigError):
        mac_aging.render("iosxe", data)
    with pytest.raises(ConfigError):
        validate({ROOT: {"mac-aging": data}})


@pytest.mark.parametrize("profile", PROFILES)
def test_vlan_scoped_mac_drop_roundtrips_without_an_interface(profile):
    source = "vlan 240\n" + DROP
    candidate = parse(profile, source)
    entry = candidate[ROOT]["static-fdb"]["entry"][0]
    assert entry == {"mac-address": MAC, "vlan": 240, "drop": True}
    assert "interfaces" not in candidate[ROOT]
    assert parse(profile, translate(profile, candidate)) == candidate
    review = check_device(profile, source).candidate
    assert review.round_trip and not review.passed
    assert "static-mac-drop-traffic-impact-review-required" in review.issues
    for bad in (
        {"drop": False},
        {"drop": 1},
        {"drop": True, "interface": "Ethernet1"},
        {},
        {"drop": None},
    ):
        mutated = deepcopy(candidate)
        row = mutated[ROOT]["static-fdb"]["entry"][0]
        row.pop("drop")
        row.update(bad)
        with pytest.raises(ConfigError):
            translate(profile, mutated)
        with pytest.raises(ConfigError):
            static_fdb.from_candidate(mutated[ROOT]["static-fdb"])


@pytest.mark.parametrize("profile", PROFILES)
def test_drop_key_and_scope_conflicts(profile):
    src = "vlan 240\n" + DROP
    for bad in (
        DROP,
        src + DROP,
        src + DROP.replace("drop", "interface Ethernet1"),
        src.replace(MAC, "0100.5e00.0001"),
        src.replace(MAC, "0000.0000.0000"),
        src.replace(MAC, "ffff.ffff.ffff"),
        src.replace(" drop", " drop interface Ethernet1"),
        src.replace("vlan 240\n", "vlan 2\n"),
        "vlan 240\nno " + DROP,
        "interface Ethernet1\n " + DROP,
    ):
        with pytest.raises(ConfigError):
            parse(profile, bad)
    second = "vlan 241\n" + DROP.replace("vlan 240", "vlan 241")
    model = parse(profile, src + second)
    assert len(model[ROOT]["static-fdb"]["entry"]) == 2
    assert parse(profile, translate(profile, model)) == model
    with pytest.raises(ConfigError):
        merge(model, parse(profile, src))


@pytest.mark.parametrize("profile", ["iosxe_sdwan", "iosxr", "sonic", "vyos"])
def test_drop_not_shared_with_other_profiles(profile):
    with pytest.raises(ConfigError):
        parse(profile, "vlan 240\n" + DROP)
