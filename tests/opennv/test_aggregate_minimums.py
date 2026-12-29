"""Count members of the intended bundle without predicting operational LACP state."""

import json
from itertools import product
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate

ISSUE = {
    "iosxr": "xr-bundle-minimum-members",
    "sonic": "sonic-portchannel-minimum-members",
    "vyos": "vyos-bond-minimum-members",
}


def candidate(profile, minimum, count, *, mode="active"):
    # The other group has enough ports to meet the first group's entire
    # requirement on its own. Never pool members across both groups.
    groups = ((10, minimum, range(1, count + 1)), (20, 1, range(11, 15)))
    if profile == "sonic":
        db = {"PORTCHANNEL": {}, "PORTCHANNEL_MEMBER": {}}
        for number, limit, members in groups:
            name = f"PortChannel{number}"
            db["PORTCHANNEL"][name] = {"min_links": str(limit)}
            for n in members:
                db["PORTCHANNEL_MEMBER"][f"{name}|Ethernet{4 * n}"] = {}
        return json.dumps(db)
    lines = []
    for number, limit, members in groups:
        if profile == "iosxr":
            lines.extend(
                [f"interface Bundle-Ether{number}", f" bundle minimum-active links {limit}", "!"]
            )
            for n in members:
                lines.extend(
                    [f"interface TenGigE0/0/0/{n}", f" bundle id {number} mode {mode}", "!"]
                )
        else:
            base = f"set interfaces bonding bond{number}"
            lines.extend([f"{base} mode 802.3ad", f"{base} min-links {limit}"])
            lines.extend(f"{base} member interface eth{n}" for n in members)
    return "\n".join(lines) + "\n"


@pytest.mark.parametrize("profile,minimum,count", list(product(ISSUE, range(1, 5), range(1, 5))))
def test_only_declared_members_of_the_target_contribute(profile, minimum, count):
    native = candidate(profile, minimum, count)
    data = parse(profile, native)
    rendered = translate(profile, data)
    assert parse(profile, rendered) == data
    report = check_device(profile, native, readback=rendered)
    assert report.comparison in ("identical", "equivalent-model")
    for side in (report.candidate, report.readback):
        assert side.round_trip
        assert [issue.code for issue in side.unresolved] == (
            [ISSUE[profile]] if count < minimum else []
        )
    if count < minimum:
        assert not report.passed_offline_checks


@pytest.mark.parametrize("profile", ["iosxr", "sonic"])
def test_other_bundle_cannot_satisfy_an_empty_aggregate(profile):
    result = check_device(profile, candidate(profile, 1, 0))
    assert [item.code for item in result.candidate.unresolved] == [ISSUE[profile]]


@pytest.mark.parametrize("mode", ["active", "passive", "on"])
def test_xr_count_does_not_require_one_specific_member_mode(mode):
    result = check_device("iosxr", candidate("iosxr", 2, 2, mode=mode))
    assert not result.candidate.unresolved


@pytest.mark.parametrize("profile", list(ISSUE))
def test_withdrawn_member_is_also_a_device_readback_difference(profile):
    full = candidate(profile, 2, 2)
    less = candidate(profile, 2, 1)
    result = check_device(profile, full, readback=less)
    assert not result.candidate.unresolved
    assert [item.code for item in result.readback.unresolved] == [ISSUE[profile]]
    assert result.comparison == "different" and not result.passed_offline_checks


@pytest.mark.parametrize("count", [1023, 1024])
def test_sonic_schema_ceiling_counts_members_without_implying_hardware_capacity(count):
    db = {
        "PORTCHANNEL": {"PortChannel1": {"min_links": "1024"}},
        "PORTCHANNEL_MEMBER": {f"PortChannel1|Ethernet{i}": {} for i in range(count)},
    }
    checked = check_device("sonic", json.dumps(db)).candidate
    assert checked.round_trip
    assert [i.code for i in checked.unresolved] == ([ISSUE["sonic"]] if count < 1024 else [])


def test_sonic_tagged_route_preserves_the_original_and_completed_dependencies():
    path = Path(__file__).resolve().parents[2] / "fixtures/research/sonic.json"
    cases = {r["id"]: r["native"] for r in json.loads(path.read_text())}
    old = cases["sonic-linked-static-tagged-uplink"]
    new = cases["sonic-lacp-tagged-route"]
    expanded = json.loads(new)
    expanded.pop("PORT")
    expanded.pop("PORTCHANNEL_MEMBER")
    assert expanded == json.loads(old)
    assert [i.code for i in check_device("sonic", old).candidate.unresolved] == [ISSUE["sonic"]]
    assert check_device("sonic", new).passed_offline_checks


def test_xr_configured_count_does_not_certify_a_mixed_mode_bundle():
    sample = candidate("iosxr", 3, 3)
    sample = sample.replace("10 mode active", "10 mode passive", 1).replace(
        "10 mode active", "10 mode on", 1
    )
    report = check_device("iosxr", sample)
    assert report.candidate.round_trip and not report.candidate.unresolved
    assert not report.passed_offline_checks


def test_admin_down_sonic_member_is_still_a_declared_member():
    db = json.loads(candidate("sonic", 2, 2))
    db["PORT"] = {"Ethernet4": {"admin_status": "down"}, "Ethernet8": {"admin_status": "up"}}
    checked = check_device("sonic", json.dumps(db)).candidate
    assert checked.round_trip and not checked.unresolved
    del db["PORTCHANNEL_MEMBER"]["PortChannel10|Ethernet4"]
    assert [i.code for i in check_device("sonic", json.dumps(db)).candidate.unresolved] == [
        ISSUE["sonic"]
    ]


def test_vyos_requires_members_and_does_not_count_an_interface_twice():
    with pytest.raises(ConfigError):
        parse("vyos", candidate("vyos", 1, 0))
    native = candidate("vyos", 2, 1) + "set interfaces ethernet eth1 description Member\n"
    checked = check_device("vyos", native).candidate
    assert checked.round_trip
    assert [i.code for i in checked.unresolved] == [ISSUE["vyos"]]
    zero = check_device("vyos", candidate("vyos", 0, 1)).candidate
    assert zero.round_trip and not zero.unresolved
