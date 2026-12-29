"""Replay prefix cap actions with independently selected scopes, directions and units."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import (
    PLATFORMS,
    ROOT,
    ConfigError,
    check_device,
    merge,
    parse,
    translate,
    validate,
)

ROUTER = "router bgp 64512\n"
GLOBAL = ROUTER + " neighbor 192.0.2.2 remote-as 64513\n neighbor 192.0.2.2 "
SUBMODE = ROUTER + " neighbor 192.0.2.2\n  remote-as 64513\n"
FAMILY = "  address-family ipv4 unicast\n   "
LIMITS = {"iosxe": "discard-extra", "iosxr": "discard-extra-paths", "nxos": "discard"}
XR_TIMER = "prefix-limit-restart-seconds"
DISCARD_REVIEW = "bgp-prefix-discard-release-and-route-recovery-review-required"


def limit(profile, value):
    prefix = GLOBAL if profile in ("ios", "iosxe") else SUBMODE + FAMILY
    return prefix + "maximum-prefix " + value + "\n"


def neighbor(model):
    return model[ROOT]["routing"]["bgp"]["neighbor"][0]


def options(model, *, family=False):
    row = neighbor(model)
    if family:
        row = row["neighbor-afi-safi"][0]
    return row["config"]["peer-controls"]


@pytest.mark.parametrize("profile,keyword", LIMITS.items())
@pytest.mark.parametrize("percentage", ["", " 1", " 75", " 100"])
def test_discard_and_threshold_are_separate(profile, keyword, percentage):
    native = limit(profile, "150" + percentage + " " + keyword)
    model = parse(profile, native)
    expected = {"maximum-prefix": 150, "discard-excess": True, "profile": profile}
    if percentage:
        expected["threshold-percent"] = int(percentage)
    assert options(model, family=profile != "iosxe") == expected
    rendered = translate(profile, model)
    assert native.splitlines()[-1].strip() in rendered
    assert parse(profile, rendered) == model
    review = check_device(profile, native, readback=rendered)
    assert review.comparison == "equivalent-model"
    assert DISCARD_REVIEW in review.candidate.issues and DISCARD_REVIEW in review.readback.issues
    assert not review.passed_offline_checks
    for other in set(PLATFORMS) - {profile}:
        with pytest.raises(ConfigError):
            translate(other, model)


@pytest.mark.parametrize("profile", ["iosxe", "ios", "iosxr", "nxos", "iosxe_sdwan"])
@pytest.mark.parametrize("action", [*LIMITS.values(), "discard-excess", "discard-extra-path"])
def test_native_discard_spelling_is_bound_to_its_profile(profile, action):
    if LIMITS.get(profile) == action:
        assert parse(profile, limit(profile, "3 " + action))
        return
    command = limit(profile, "3 " + action)
    if profile == "iosxe_sdwan":
        command = (
            ROUTER + " address-family ipv4 unicast\n  neighbor LAB-A maximum-prefix 3 " + action
        )
    with pytest.raises(ConfigError):
        parse(profile, command)


@pytest.mark.parametrize("profile,keyword", LIMITS.items())
@pytest.mark.parametrize("extra", ["warning-only", "restart 5", "discard", "90", "discard-extra"])
def test_multiple_overflow_actions_are_ambiguous(profile, keyword, extra):
    with pytest.raises(ConfigError):
        parse(profile, limit(profile, f"500 {keyword} {extra}"))


@pytest.mark.parametrize("profile,keyword", LIMITS.items())
@pytest.mark.parametrize(
    "bad",
    [
        {"discard-excess": False},
        {"discard-excess": 1},
        {"restart-minutes": 30},
        {"restart-seconds": 30},
        {"warning-only": True},
        {"warning-only": False},
        {"maximum-prefix-out": 5},
        {XR_TIMER: 100},
    ],
)
def test_yang_edits_cannot_smuggle_another_action(profile, keyword, bad):
    original = parse(profile, limit(profile, "100 " + keyword))
    options(original, family=profile != "iosxe").update(bad)
    with pytest.raises(ConfigError):
        validate(original)
    with pytest.raises(ConfigError):
        translate(profile, original)


@pytest.mark.parametrize("profile,keyword", LIMITS.items())
def test_merge_replaces_whole_overflow_action_in_either_direction(profile, keyword):
    first = parse(profile, limit(profile, "500 85 " + keyword))
    second = parse(profile, limit(profile, "200 restart 40"))
    plain = parse(profile, limit(profile, "500"))
    assert merge(second, first) == second
    assert merge(first, second) == first
    assert merge(plain, first) == plain
    assert options(first, family=profile != "iosxe")["discard-excess"] is True


def test_autonomous_address_family_and_vrf_retain_scopes():
    document = (
        ROUTER
        + " neighbor 192.0.2.2 remote-as 64513\n"
        + " address-family ipv4 unicast\n  neighbor 192.0.2.2 activate\n"
        + "  neighbor 192.0.2.2 maximum-prefix 500 90 discard-extra\n exit-address-family\n"
        + " address-family ipv4 vrf LAB-BLUE\n  neighbor 192.0.2.2 remote-as 64514\n"
        + "  neighbor 192.0.2.2 activate\n  neighbor 192.0.2.2 maximum-prefix 300 restart 5\n"
    )
    current = parse("iosxe", document)
    edited = document.replace("500 90 discard-extra", "800")
    result = merge(parse("iosxe", edited), current)
    assert result == parse("iosxe", edited)
    assert DISCARD_REVIEW in check_device("iosxe", document).candidate.issues
    assert DISCARD_REVIEW not in check_device("iosxe", edited).candidate.issues
    other = edited.replace("300 restart 5", "200 discard-extra")
    assert DISCARD_REVIEW in check_device("iosxe", other).candidate.issues
    assert parse("iosxe", translate("iosxe", result)) == result
    for profile in ("ios", "iosxe_sdwan"):
        with pytest.raises(ConfigError):
            parse(profile, document)


@pytest.mark.parametrize("seconds", [1, 59, 60, 91, 4545, 65535])
def test_xr_neighbor_seconds_do_not_change_the_family_minutes(seconds):
    timer = f"  maximum-prefix-restart-time {seconds}\n"
    document = SUBMODE + timer + FAMILY + "maximum-prefix 300 90 restart 3\n"
    model = parse("iosxr", document)
    assert options(model) == {"profile": "iosxr", XR_TIMER: seconds}
    family = options(model, family=True)
    assert family["restart-minutes"] == 3 and XR_TIMER not in family
    text = translate("iosxr", model)
    assert timer in text and "maximum-prefix 300 90 restart 3" in text
    assert parse("iosxr", text) == model
    assert (
        "iosxr-neighbor-prefix-restart-timer-review-required"
        in check_device("iosxr", document).candidate.issues
    )
    delta = parse("iosxr", limit("iosxr", "305 discard-extra-paths"))
    updated = merge(delta, model)
    assert options(updated) == options(model)
    assert options(updated, family=True) == options(delta, family=True)
    changed = merge(parse("iosxr", SUBMODE + "  maximum-prefix-restart-time 37\n"), model)
    assert options(changed)[XR_TIMER] == 37 and options(changed, family=True) == family
    with pytest.raises(ConfigError):
        translate("nxos", model)


@pytest.mark.parametrize("value", ["0", "01", "65536", "-1", "1.5", "30 minutes", "1 1", ""])
def test_xr_session_timer_requires_bounded_seconds(value):
    with pytest.raises(ConfigError):
        parse("iosxr", SUBMODE + "  maximum-prefix-restart-time " + value + "\n")


@pytest.mark.parametrize(
    "profile,prefix",
    [
        ("iosxr", ROUTER + " "),
        ("iosxr", SUBMODE + FAMILY),
        ("iosxr", SUBMODE + "  maximum-prefix-restart-time 90\n  "),
        ("nxos", SUBMODE + "  "),
        ("iosxe", GLOBAL),
        ("ios", GLOBAL),
        ("eos", GLOBAL),
    ],
)
def test_neighbor_restart_timer_scope_is_not_interchangeable(profile, prefix):
    with pytest.raises(ConfigError):
        parse(profile, prefix + "maximum-prefix-restart-time 90\n")


@pytest.mark.parametrize("amount", [1, 50, 75, 100])
def test_eos_percentage_does_not_alias_count_or_lose_weight(amount):
    base = GLOBAL + f"maximum-routes 400 warning-limit {amount}"
    old = parse("eos", base + "\n neighbor 192.0.2.2 weight 120\n")
    new = parse("eos", base + " percent\n")
    assert options(old)["threshold-routes"] == options(new)["threshold-percent"] == amount
    assert check_device("eos", base, readback=base + " percent").comparison == "different"
    changed = merge(new, old)
    assert options(changed) == dict(options(new), weight=120)
    assert base.splitlines()[-1] + " percent\n" in translate("eos", changed)
    assert merge(old, changed) == old


@pytest.mark.parametrize(
    "suffix",
    ["50%", "50 warning-only percent", "01 percent", "0 percent", "101 percent", "45 pct", "401"],
)
def test_eos_unsupported_or_ambiguous_unit(suffix):
    with pytest.raises(ConfigError):
        parse("eos", GLOBAL + f"maximum-routes 400 warning-limit {suffix}\n")


def vyos(family, rows):
    address = "192.0.2.8" if family == "ipv4-unicast" else "2001:db8:120::8"
    peer = f"set protocols bgp neighbor {address}"
    return (
        "set protocols bgp system-as 64512\n"
        + f"{peer} remote-as 64513\n"
        + "".join(f"{peer} address-family {family} {line}\n" for line in rows)
    )


@pytest.mark.parametrize("family", ["ipv4-unicast", "ipv6-unicast"])
@pytest.mark.parametrize("value", [1, 51, 4294967295])
def test_vyos_merge_keeps_the_other_direction(family, value):
    outbound = vyos(family, [f"maximum-prefix-out {value}"])
    incoming = parse("vyos", vyos(family, ["maximum-prefix 400"]))
    outgoing = parse("vyos", outbound)
    assert options(outgoing, family=True) == {"profile": "vyos", "maximum-prefix-out": value}
    both = merge(outgoing, incoming)
    assert both == merge(incoming, outgoing)
    assert options(both, family=True)["maximum-prefix"] == 400
    assert parse("vyos", translate("vyos", both)) == both
    edited = merge(parse("vyos", vyos(family, ["maximum-prefix 20"])), both)
    assert options(edited, family=True)["maximum-prefix-out"] == value
    assert (
        "vyos-bgp-outbound-prefix-limit-and-advertisement-review-required"
        in check_device("vyos", outbound).candidate.issues
    )
    for profile in set(PLATFORMS) - {"vyos"}:
        with pytest.raises(ConfigError):
            translate(profile, outgoing)


@pytest.mark.parametrize(
    "values",
    [
        ["0"],
        ["01"],
        ["-1"],
        ["4294967296"],
        ["3", "3"],
        ["5", "6"],
        ["1 restart 3"],
        ["5 75"],
        ["7 warning-only"],
    ],
)
def test_vyos_outbound_needs_one_positive_count(values):
    with pytest.raises(ConfigError):
        parse("vyos", vyos("ipv4-unicast", ["maximum-prefix-out " + value for value in values]))


def test_live_candidate_replay_checks_multiple_peers():
    native = (Path(__file__).parents[2] / "lab/c8000v/bgp-limits.cfg").read_text()
    model = parse("iosxe", native)
    assert len(model[ROOT]["routing"]["bgp"]["neighbor"]) == 9
    assert parse("iosxe", translate("iosxe", model)) == model
    assert DISCARD_REVIEW in check_device("iosxe", native).candidate.issues
    assert (
        check_device("iosxe", native, readback=native.replace("64513", "64514", 1)).comparison
        != "identical"
    )


@pytest.mark.parametrize(
    "suffix,key,value", [("2", "threshold-routes", 2), ("50 percent", "threshold-percent", 50)]
)
def test_eos_warning_only_can_follow_an_advance_warning(suffix, key, value):
    line = GLOBAL + f"maximum-routes 3 warning-limit {suffix} warning-only\n"
    data = parse("eos", line)
    assert options(data) == {
        "profile": "eos",
        "maximum-prefix": 3,
        key: value,
        "warning-only": True,
    }
    assert parse("eos", translate("eos", data)) == data
    assert line.splitlines()[-1] in translate("eos", data)
    plain = parse("eos", GLOBAL + "maximum-routes 3\n")
    assert merge(plain, data) == plain
    assert merge(data, plain) == data
    opts = options(data)
    opts.update({"threshold-routes": 2, "threshold-percent": 50})
    with pytest.raises(ConfigError):
        translate("eos", data)


def test_zero_warning_count_and_omission_are_distinct_requests():
    bare = GLOBAL + "maximum-routes 1500\n"
    zero = bare.rstrip() + " warning-limit 0\n"
    check = check_device("eos", zero, readback=bare)
    assert check.comparison == "different"
    assert "eos-bgp-zero-warning-count-readback-review-required" in check.candidate.issues
    assert "eos-bgp-zero-warning-count-readback-review-required" not in check.readback.issues
    assert options(parse("eos", zero))["threshold-routes"] == 0


def test_indexed_limit_trials_use_the_exact_archived_inputs():
    root = Path(__file__).parents[2]
    for profile, names in (
        ("iosxe", ["limits", "limitdefaults"]),
        ("eos", ["hard-1", "count-1", "percent-2", "warning-1", "combined-1", "unlimited-1"]),
    ):
        cases = json.loads((root / f"fixtures/research/{profile}.json").read_text())
        selected = {
            x["id"]: x["native"] for x in cases if x["id"].startswith(profile + "-bgp-cap-trial-")
        }
        assert len(selected) == len(names)
        for name in names:
            path = (
                root / f"lab/c8000v/bgp-{name}.cfg"
                if profile == "iosxe"
                else root / f"fixtures/captures/eos/prefix-limits/{name}/observed.cfg"
            )
            text = selected[profile + "-bgp-cap-trial-" + name]
            assert text == path.read_text()
            audit = check_device(profile, text)
            assert (
                "eos-bgp-unlimited-prefix-capacity-review-required" in audit.candidate.issues
            ) == (name == "unlimited-1")
