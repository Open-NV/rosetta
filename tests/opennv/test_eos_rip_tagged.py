"""Pinned, isolated trials with different local unit and wire VLAN numbers."""

import hashlib
import json
import struct
from pathlib import Path

import pytest

from lab.eos.campaign.run import CampaignError
from lab.eos.rip.tagged import run, worker
from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.references import check_references
from opennv_rosetta.render import normalized

CASES = Path(__file__).resolve().parents[2] / "fixtures/captures/eos/rip-tagged"
REVIEW = "eos-rip-vrf-route-readiness-review-required"


def capture(number):
    path = f"trial-{number}/observations.json" if number == 7 else f"trial-{number}.json"
    data = json.loads((CASES / path).read_text())
    assert data["worker_sha256"] == hashlib.sha256(run.worker_source()).hexdigest()
    assert (
        data["candidate_sha256"] == hashlib.sha256(run.candidate(number == 3).encode()).hexdigest()
    )
    assert data["network"] == "none" and data["profile"] == "cEOSarm-lab 4.35.8M"
    return data


def check_readback(observed, candidate, default=False):
    raw = "\n".join(observed["lines"]) + "\n"
    assert observed["unmatched"] == 0 and observed == run.readback(raw, default)
    native = parse("eos", raw)
    assert not check_references(native)
    assert normalized(native) == normalized(parse("eos", candidate))
    assert normalized(parse("eos", translate("eos", native))) == normalized(native)
    return raw


def test_vrf_readback_alone_did_not_establish_a_working_route():
    first, second = capture(1), capture(2)
    assert not first["complete"] and not second["complete"]
    for result in (first, second):
        assert result["stages"] == [{"stage": "baseline", "traffic": {"arp": [False, False]}}]
    for read in (first["readback"], second["before_global"]):
        raw = check_readback(read, run.candidate())
        assert len(read["lines"]) == 25
        assert REVIEW in check_device("eos", raw).candidate.issues
    assert second["readiness"] == second["global_readiness"] == [[]] * 8
    check_readback(second["readback"], "ip routing\n" + run.candidate())


@pytest.mark.parametrize("number", [3, 7])
def test_seven_stages_require_matching_forwarding_and_routes(number):
    data = capture(number)
    default = number == 3
    assert data["complete"] and data["vrf"] == ("default" if default else "PARTNER")
    candidate = run.candidate(True) if default else "ip routing\n" + run.candidate()
    raw = check_readback(data["readback"], candidate, default)
    assert (REVIEW in check_device("eos", raw).candidate.issues) is (not default)
    if not default:
        assert data["global_first"] and data["ready_before_binding"]
        assert data["port_state"] == {
            port: {"up": True, "vrf": True, "forwarding": True, "disabled": False}
            for port in ("Ethernet2.17", "Ethernet3")
        }
    assert data["readiness"][-1] == [run.TRANSIT, run.LAN]
    expected = [False, False, True, True, False, True, False]
    assert [s["stage"] for s in data["stages"]] == [
        "baseline",
        "wrong-tag",
        "learned",
        "wrong-tag-withdrawal",
        "withdrawn",
        "restored",
        "cleanup",
    ]
    for i, (row, active) in enumerate(zip(data["stages"], expected, strict=True)):
        assert row["matched"] and run.passed(row, i)
        if not default:
            assert row["default"] == {}
        traffic = row["traffic"]
        assert traffic.keys() == run.COUNTERS
        assert all(type(n) is int and n >= 0 for n in traffic.values())
        assert traffic["connected"] == traffic["reverse"] == traffic["sent"] == 5
        assert traffic["permit"] == (5 if active else 0) and not traffic["deny"]
        assert run.DENY not in row["partner"]
        if active:
            assert row["partner"][run.PERMIT] == {
                "interface": "Ethernet2.17",
                "origin": "RIP",
                "via": "192.0.2.1",
            }
        for prefix, name in ((run.LAN, "Ethernet3"), (run.TRANSIT, "Ethernet2.17")):
            assert row["partner"][prefix] == {"origin": "connected", "interface": name}
    assert sum(r["traffic"]["exports"] for r in data["stages"]) == 5


@pytest.mark.parametrize("number", [3, 7])
def test_subinterface_filter_was_accepted_after_the_traffic_trial(number):
    data = capture(number)
    default = number == 3
    candidate = run.candidate(True) if default else "ip routing\n" + run.candidate()
    assert data["scoped"] == "accepted"
    final = check_readback(
        data["final"], candidate.rstrip("!\n") + "\n " + run.SCOPED + "\n!\n", default
    )
    assert set(data["final"]["lines"]) - set(data["readback"]["lines"]) == {" " + run.SCOPED}
    native = parse("eos", final)
    process = native[ROOT]["rip"]["rip-process"][0]
    assert process["rip-interface"] == [
        {"name": "Ethernet2.17", "distribute-route-map-in": "PARTNER-IN"}
    ]
    assert "eos-rip-interface-filter-lab-mismatch" in check_device("eos", final).candidate.issues


@pytest.mark.parametrize(
    "port", ["Ethernet1.1", "Ethernet2.17", "Ethernet1/3.410", "Ethernet1/2/3.65535"]
)
def test_per_direction_bindings_do_not_move_to_the_parent_or_vlan(port):
    raw = f"""router rip
 distribute-list in route-map IMPORT {port}
 distribute-list out route-map EXPORT {port}
!
"""
    native = parse("eos", raw)
    (scope,) = native[ROOT]["rip"]["rip-process"][0]["rip-interface"]
    assert scope == {
        "name": port,
        "distribute-route-map-in": "IMPORT",
        "distribute-route-map-out": "EXPORT",
    }
    assert parse("eos", translate("eos", native)) == native
    assert "rip-interface" in {v.code for v in check_references(native)}
    with pytest.raises(ConfigError):
        parse("eos", raw + f"router rip\n distribute-list in route-map SECOND {port}")


@pytest.mark.parametrize(
    "name",
    [
        "Ethernet0.2",
        "Ethernet1..1",
        "Ethernet1.01",
        "Ethernet1.0",
        "Ethernet1.65536",
        "Ethernet1.1.2",
        "Ethernet1./3",
        "Ethernet3/0.1",
        "Vlan12.1",
    ],
)
def test_reject_malformed_rip_ports(name):
    with pytest.raises(ConfigError):
        parse("eos", f"router rip\n distribute-list in route-map IMPORT {name}\n")


def test_linux_vlan_offload_metadata_and_explicit_tags_are_equivalent():
    frame = worker.rip_update(1)
    aux = struct.pack(
        "=IIIHHHH",
        worker.TP_STATUS_VLAN_VALID | worker.TP_STATUS_VLAN_TPID_VALID,
        0,
        0,
        0,
        0,
        410,
        0x8100,
    )
    assert (
        worker.decode(frame, [(worker.PACKET, worker.AUXDATA, aux)])
        == worker.decode(worker.tag(frame, 410), [])
        == (410, frame)
    )
    assert worker.decode(frame, []) == (None, frame)
    assert worker.decode(worker.tag(frame, 17), [])[0] == 17
    with pytest.raises(ValueError):
        worker.decode(
            frame, [(worker.PACKET, worker.AUXDATA, aux[:-2] + struct.pack("=H", 0x88A8))]
        )


def test_negative_controls_and_capture_sanitization():
    raw = run.candidate() + "\ninterface Ethernet2\n description PRIVATE\n!\nusername PRIVATE\n"
    sanitized = run.readback(raw)
    assert sanitized["unmatched"] == 1 and "PRIVATE" not in str(sanitized)
    row = capture(3)["stages"][2]
    for key in (
        "wrong_vlan",
        "wrong_l2",
        "duplicates",
        "deny",
        "unexpected_udp520",
        "permit",
        "reverse",
    ):
        assert not run.passed({**row, "traffic": {**row["traffic"], key: 1}}, 2)
    assert not run.passed({**row, "default": row["partner"]}, 2)
    assert not run.passed({**row, "partner": {}}, 2)


def test_ambiguous_route_and_cross_vrf_leak_fail_closed():
    def route(name):
        return {"routeType": "connected", "vias": [{"interface": name}]}

    table = {run.LAN: route("Ethernet3"), run.TRANSIT: route(run.SUB)}
    assert set(run.project(table)) == set(table)
    with pytest.raises(CampaignError):
        run.project(table, default=True)
    for bad in (
        [],
        [{"interface": "Ethernet2"}],
        [{"interface": run.SUB, "nexthopAddr": "192.0.2.5"}],
        [{"interface": run.SUB, "nexthopAddr": "192.0.2.1"}] * 2,
    ):
        with pytest.raises(CampaignError):
            run.project({**table, run.PERMIT: {"routeType": "RIP", "vias": bad}})


def test_staged_instance_reported_routing_but_both_ports_disabled_forwarding():
    trial = capture(4)
    assert trial["vrf"] == "PARTNER"
    assert not trial["complete"] and trial["global_first"] and trial["ready_before_binding"]
    assert trial["readiness"] == [[]] * 8
    assert trial["port_state"] == {
        name: {"up": True, "vrf": True, "forwarding": False, "disabled": True}
        for name in ("Ethernet2.17", "Ethernet3")
    }
    assert trial["stages"] == [{"stage": "baseline", "traffic": {"arp": [False, False]}}]
    raw = check_readback(trial["readback"], "ip routing\n" + run.candidate())
    result = check_device("eos", raw, readback=raw)
    assert not result.passed_offline_checks and result.comparison == "identical"
    assert REVIEW in result.candidate.issues and REVIEW in result.readback.issues


def test_tagged_wan_openconfig_view_preserves_unit_and_vrf_in_the_readback():
    from opennv_rosetta.openconfig import (
        INSTANCES,
        INTERFACES,
        VLAN,
        from_openconfig,
        to_openconfig,
    )

    # Only port settings and the declaration are in this view. The full config
    # has RIP and routing policy and must fail rather than lose those settings.
    lines = capture(4)["readback"]["lines"]
    with pytest.raises(ConfigError):
        to_openconfig(parse("eos", "\n".join(lines)), platform="eos")
    port = lines[lines.index("interface Ethernet2.17") : lines.index("interface Ethernet3")]
    raw = lines[0] + "\n!\n" + "\n".join(port) + "\n!\n"
    parsed = parse("eos", raw)
    data = to_openconfig(parsed, platform="eos")
    (unit,) = data[INTERFACES]["interface"][0]["subinterfaces"]["subinterface"]
    assert unit["index"] == 17 and unit[VLAN]["match"]["single-tagged"]["config"]["vlan-id"] == 410
    (vrf,) = data[INSTANCES]["network-instance"]
    assert vrf["name"] == "PARTNER" and vrf["interfaces"]["interface"][0]["id"] == "Ethernet2.17"
    assert from_openconfig(data, platform="eos") == parsed


def test_report_checks_compare_commands_within_their_own_port():
    for n in (1, 2, 3, 4):
        data = capture(n)
        run.require_settings(data["readback"], global_only=n == 3, global_first=n in {2, 4})
    run.require_settings(capture(3)["final"], global_only=True, global_first=False, scoped=True)
    changed = capture(4)["readback"]
    lines = changed["lines"]
    lines.remove(" vrf PARTNER")
    lines.insert(lines.index("interface Ethernet3") + 1, " vrf PARTNER")
    with pytest.raises(CampaignError):
        run.require_settings(changed, global_only=False, global_first=True)
