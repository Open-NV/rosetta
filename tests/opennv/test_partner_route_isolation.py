"""Even with all dependencies resolved, VRF, object and distance changes matter."""

from pathlib import Path

import pytest

from opennv_rosetta import ROOT, check_device, parse, translate
from opennv_rosetta.references import check_references
from opennv_rosetta.render import normalized

CASES = Path(__file__).parents[2] / "fixtures/devices/wan-tracking"
AUTONOMOUS = ("ios", "iosxe")
MANAGED = "iosxe_sdwan"


def fixture(profile):
    return (CASES / f"{profile}.cfg").read_text(encoding="ascii")


@pytest.mark.parametrize("profile", (*AUTONOMOUS, MANAGED))
def test_overlapping_extranets_keep_distinct_next_hops_and_objects(profile):
    native = fixture(profile)
    model = parse(profile, native)
    assert not check_references(model)
    rendered = translate(profile, model)
    assert normalized(parse(profile, rendered)) == normalized(model)
    result = check_device(profile, native, readback=rendered)
    assert result.comparison == "equivalent-model"
    assert not result.passed_offline_checks
    routes = model[ROOT]["routing"]["vrf-static-route"]
    assert {r["prefix"] for r in routes} == {"203.0.113.0/24"}
    by_key = {(r["vrf"], r["next-hop"]): r for r in routes}
    assert len(by_key) == len(routes)
    if profile == MANAGED:
        assert len(routes) == 2
        first = by_key["101", "192.0.2.2"]
        second = by_key["202", "192.0.2.2"]
        assert first["track"] == 101 and "tracker" not in first
        assert second["tracker"] == "REMOTE" and "track" not in second
        assert second["distance"] == 10
        return
    assert len(routes) == 4
    objects = model[ROOT]["active-probes"]
    mapping = {t["id"]: t["operation-id"] for t in objects["track"]}
    assert mapping == {101: 1200, 202: 1201}
    probes = {p["id"]: p for p in objects["operation"]}
    for i, track in enumerate((101, 202)):
        name = f"PARTNER{track}"
        first = by_key[name, "192.0.2.2"]
        alternate = by_key[name, "198.51.100.2"]
        assert first["track"] == track and first["distance"] == 5
        assert "track" not in alternate and alternate["distance"] == 210 + i
        probe = probes[mapping[track]]
        assert probe["vrf"] == name
        assert probe["target"] == "192.0.2.2" and "schedule" not in probe
    assert probes[1200]["source-interface"] == "GigabitEthernet1"
    assert probes[1201]["source-ip"] == "192.0.2.1"


@pytest.mark.parametrize("profile", AUTONOMOUS)
@pytest.mark.parametrize("change", ["swap-objects", "remove-backup", "distance", "source", "vrf"])
def test_change_is_visible_even_when_references_resolve(profile, change):
    native = fixture(profile)
    if change == "swap-objects":
        other = (
            native.replace("5 track 101", "5 track X")
            .replace("5 track 202", "5 track 101")
            .replace("5 track X", "5 track 202")
        )
    elif change == "remove-backup":
        other = (
            "\n".join(line for line in native.splitlines() if not line.endswith("198.51.100.2 210"))
            + "\n"
        )
    elif change == "distance":
        other = native.replace("198.51.100.2 211", "198.51.100.2 4")
    elif change == "source":
        other = native.replace(
            "source-interface GigabitEthernet1", "source-interface GigabitEthernet3"
        )
    else:
        other = native.replace("\n vrf PARTNER202\n", "\n vrf PARTNER101\n")
    assert not check_references(parse(profile, other))
    check = check_device(profile, native, readback=other)
    assert check.comparison == "different" and not check.passed_offline_checks
    assert check.readback is not None and check.readback.round_trip
    if change in {"swap-objects", "vrf"}:
        assert "tracked-route-and-probe-vrf-review-required" in check.readback.issues
    if change == "source":
        assert "probe-source-interface-vrf-review-required" in check.readback.issues


def test_managed_swapped_trackers_preserve_syntax_but_change_vpn_intent():
    native = fixture(MANAGED)
    altered = (
        native.replace(" track 101\n", " TEMP\n")
        .replace(" 10 track name REMOTE\n", " track 101\n")
        .replace(" TEMP\n", " 10 track name REMOTE\n")
    )
    assert not check_references(parse(MANAGED, altered))
    check = check_device(MANAGED, native, readback=altered)
    assert check.comparison == "different"
    assert not check.passed_offline_checks


@pytest.mark.parametrize("profile", AUTONOMOUS)
@pytest.mark.parametrize("binding", ["both", "wrong-partner", "wrong-address", "global"])
def test_numeric_source_must_be_owned_in_the_same_vrf(profile, binding):
    text = fixture(profile)
    if binding == "wrong-partner":
        # Leave the overlapping address on PARTNER101 only.
        text = text.replace(
            "forwarding PARTNER202\n ip address 192.0.2.1",
            "forwarding PARTNER202\n ip address 192.0.2.5",
        )
    if binding == "wrong-address":
        text = text.replace("source-ip 192.0.2.1", "source-ip 192.0.2.2")
    if binding == "global":
        text = text.replace("source-ip 192.0.2.1\n vrf PARTNER202", "source-ip 192.0.2.1")
    check = check_device(profile, text).candidate
    assert check.round_trip and not check.unresolved
    code = "probe-source-ip-in-routing-context-unconfirmed"
    assert (code in check.issues) == (binding != "both")


@pytest.mark.parametrize("profile", AUTONOMOUS)
@pytest.mark.parametrize("source", ["192.0.2.1", "192.0.2.2"])
def test_global_probe_needs_a_local_address_in_the_global_table(profile, source):
    text = (
        "interface GigabitEthernet1\n ip address 192.0.2.1 255.255.255.252\n"
        f"!\nip sla 1210\n icmp-echo 192.0.2.6 source-ip {source}\n"
    )
    check = check_device(profile, text).candidate
    assert check.round_trip and not check.unresolved
    assert ("probe-source-ip-in-routing-context-unconfirmed" in check.issues) == (
        source != "192.0.2.1"
    )


@pytest.mark.parametrize("profile", [*AUTONOMOUS, MANAGED])
def test_swapped_interface_trackers_across_vrfs_request_review(profile):
    from tools.tracking_scale import generate

    text = generate(profile, 1)
    changed = text.replace(" track 1\n", " track 2\n")
    result = check_device(profile, text, readback=changed)
    assert result.comparison == "different"
    code = "tracked-route-and-interface-vrf-review-required"
    assert result.candidate.round_trip and code not in result.candidate.issues
    assert result.readback.round_trip and not result.readback.unresolved
    assert code in result.readback.issues
