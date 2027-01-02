"""Pin VLAN isolation to the original CLI and the BGP messages seen by the peer."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.eos.campaign.run import CampaignError
from lab.eos.vxlan import evpn_guest as guest
from lab.eos.vxlan import evpn_probe as lab
from lab.eos.vxlan import evpn_wire as bgp
from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.render import normalized

BASE = Path(__file__).resolve().parents[2]
CAPTURES = BASE / "fixtures/captures/eos/evpn-tenants"
CASES = {
    r["id"]: r["native"]
    for r in json.loads((BASE / "fixtures/research/eos.json").read_text())
    if r["id"].startswith("eos-evpn-")
}


def read_trial(number):
    directory = CAPTURES / f"trial-{number}"
    meta = json.loads((directory / "provenance.json").read_text())
    capture = (directory / "observed.cfg").read_bytes()
    raw = (directory / "exchange.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == meta["observations_sha256"]
    assert hashlib.sha256(capture).hexdigest() == meta["readback_sha256"]
    assert len(capture.splitlines()) == meta["selected_lines"]
    assert meta["resources"]["network"] == "none" and meta["removed"]
    assert meta["runner_exit"] == 0 and meta["result"] == "matched"
    return capture.decode(), json.loads(raw)


@pytest.mark.parametrize(
    "number,case,counts",
    [
        (1, "eos-evpn-tenant-targets", [0, 0, 6, 3, 6, 0]),
        (2, "eos-evpn-multiple-targets", [0, 0, 6, 3, 6, 0, 3, 0]),
    ],
)
def test_live_route_target_direction_and_tunnel_delivery(number, case, counts):
    multiple = number == 2
    candidate = lab.candidate(multiple)
    assert candidate == CASES[case]
    saved, report = read_trial(number)
    lab.verify(saved, report, multiple)
    # EOS prints physical ports before the loopback. Compare by interface name.
    assert normalized(parse("eos", saved)) == normalized(parse("eos", candidate))
    assert [len(row["observed"]) for row in report["rounds"]] == counts
    paths = [
        {(vlan, hop, vni) for vlan, _, hop, vni, _ in row["observed"]} for row in report["rounds"]
    ]
    assert paths[2] == {(120, "192.0.2.102", 10120), (130, "192.0.2.100", 10130)}
    assert paths[3] == {(130, "192.0.2.100", 10130)}
    assert paths[4] == {(120, "192.0.2.100", 10120), (130, "192.0.2.100", 10130)}
    if multiple:
        assert paths[6] == {(120, "192.0.2.102", 10120)}
    for vlan, encoded in report["exported"].items():
        route = bgp.parse_mac_update(bytes.fromhex(encoded))
        assert route["rd"] == f"192.0.2.20:{vlan}"
        assert route["mac"].hex() == "020000001201"
        assert route["next_hop"] == "192.0.2.20"
        assert route["vni"] == 10000 + int(vlan)
        targets = ["64512:20" + vlan]
        if multiple and vlan == "130":
            targets.append("64512:30130")
        assert route["targets"] == targets


def test_lab_uses_only_bgp_for_remote_learning():
    for multiple in (True, False):
        raw = lab.candidate(multiple)
        commands = list(lab.commands(raw))
        assert not any("flood" in text for text, _ in commands)
        assert ("no bgp default ipv4-unicast", "fabric-bgp") in commands
        assert ("neighbor 192.0.2.102 activate", "fabric-af") in commands
        for v, mode in [(120, "fabric-mac"), (130, "fabric-mac130")]:
            assert (f"route-target import 64512:10{v}", mode) in commands
            assert (f"route-target export 64512:20{v}", mode) in commands
        assert (("route-target import 64512:30120", "fabric-mac") in commands) == multiple
        data = parse("eos", raw)
        assert data[ROOT]["routing"]["bgp"]["evpn"]["evpn-peer"][0]["address"] == "192.0.2.102"
        with pytest.raises(ConfigError):
            translate("nxos", data)


def test_remote_next_hops_are_changed_by_explicit_mac_updates():
    for phase, targets in (
        ("export-only", ["64512:20120", "64512:20130"]),
        ("learned", ["64512:10120", "64512:10130"]),
        ("extra-targets", ["64512:30120", "64512:30130"]),
    ):
        announcements = [bgp.parse_mac_update(raw[19:]) for raw in guest.updates(phase)[-2:]]
        assert [r["targets"] for r in announcements] == [[t] for t in targets]
        assert [r["vni"] for r in announcements] == [10120, 10130]
        assert {r["mac"].hex() for r in announcements} == {"020000001202"}
    assert bgp.parse_mac_update(guest.updates("move-120")[0][19:])["next_hop"] == "192.0.2.100"


@pytest.mark.parametrize(
    "fault",
    [
        "cross-tenant",
        "wrong-vni",
        "extra-delivery",
        "old-frame",
        "missing",
        "changed-update",
        "export-swapped",
        "missing-export",
        "stale-target",
        "bad-readback",
    ],
)
def test_lost_or_leaked_delivery_cannot_pass_replay(fault):
    saved, report = read_trial(1)
    rounds = report["rounds"]
    if fault == "cross-tenant":
        rounds[2]["observed"][0][2] = "192.0.2.100"
    elif fault == "wrong-vni":
        rounds[2]["observed"][0][3] = 10130
    elif fault == "extra-delivery":
        rounds[3]["observed"].append(rounds[2]["observed"][0])
    elif fault == "old-frame":
        rounds[4]["observed"][-1][-1] = rounds[2]["observed"][-1][-1]
    elif fault == "missing":
        rounds.pop()
    elif fault == "changed-update":
        rounds[1]["updates"] = rounds[2]["updates"]
    elif fault == "export-swapped":
        report["exported"]["120"] = report["exported"]["130"]
    elif fault == "missing-export":
        del report["exported"]["130"]
    elif fault == "stale-target":
        saved = saved.replace("route-target import 64512:10120", "route-target import 64512:20120")
        report["readback_sha256"] = hashlib.sha256(saved.encode()).hexdigest()
    else:
        saved += "\n"
    with pytest.raises((ValueError, CampaignError)):
        lab.verify(saved, report)


def test_additional_route_target_changes_the_comparison():
    raw = lab.candidate(True)
    changed = raw.replace("route-target import 64512:30120", "route-target export 64512:30120")
    assert check_device("eos", raw, readback=changed).comparison == "different"
    with pytest.raises(CampaignError):
        lab.extract(changed, True)
    with pytest.raises(CampaignError):
        lab.extract(
            raw.replace(" vxlan udp-port", " vxlan flood vtep 192.0.2.102\n vxlan udp-port"), True
        )
