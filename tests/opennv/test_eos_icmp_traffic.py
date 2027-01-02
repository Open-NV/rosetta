"""Replay the cEOS egress ACL with cold IPv6 neighbors without starting a guest."""

import hashlib
import json
import struct
from ipaddress import IPv6Address
from pathlib import Path

import pytest

from lab.eos.campaign.run import CampaignError
from lab.eos.link import acl_icmp as trial
from lab.eos.link import icmp_frames as peer
from lab.eos.static_paths.traffic import checksum
from opennv_rosetta import ConfigError
from opennv_rosetta.acl_flow_check import check_acl_flows

FOLDER = Path(__file__).resolve().parents[2] / "fixtures/captures/eos/link/acl-icmp"
CAPTURE = FOLDER / "observations.json"
REPORT = json.loads(CAPTURE.read_text())
PHASES = REPORT["phases"]
BOUND = {"restricted", "neighbors", "removed", "explicit-deny", "reapplied"}


def test_provenance_and_complete_campaign():
    provenance = json.loads((FOLDER / "provenance.json").read_text())
    assert provenance["network"] == "none" and provenance["removed"] is True
    assert provenance["capture_sha256"] == hashlib.sha256(CAPTURE.read_bytes()).hexdigest()
    assert REPORT["complete"] is True and REPORT["network_mode"] == "none"
    assert tuple(PHASES) == peer.PHASES
    assert trial.translated() == trial.FIXED
    assert len(peer.PHASES) == 7
    assert len({item["traffic"]["fresh"] for item in PHASES.values()}) == 7


def routed_flows(fresh):
    flows = []
    for name, kind, code in (*peer.CASES, ("new-neighbor", 0, 5300)):
        match = (
            {"protocol": "icmpv6", "icmp-type": kind, "icmp-code": code}
            if kind
            else {"protocol": "udp", "source-port": 41000, "destination-port": code}
        )
        blocked = name in {"echo-reply", "address-unreachable", "udp-denied"}
        flows.append(
            {
                "acl": "WEB6",
                "direction": "egress",
                "expected": "deny" if blocked else "permit",
                "source": "2001:db8:1::53",
                "destination": fresh if name == "new-neighbor" else "2001:db8:2::10",
                **match,
            }
        )
    return flows


@pytest.mark.parametrize("stage,phase", tuple(enumerate(peer.PHASES)))
def test_exact_readback_and_every_transit_decision(stage, phase):
    row = PHASES[phase]
    raw = row["selected"]
    config = raw or "interface Ethernet1\n"
    config = config.replace("interface Ethernet1\n", "interface Ethernet1\n no switchport\n")
    assert trial.selected(config, phase) == raw
    result = row["traffic"]
    trial.validate(result, stage)
    assert result["duplicates"] == result["drops"] == 0
    assert result["solicitations"] == 1
    flows = routed_flows(result["fresh"])
    if phase in BOUND:
        predicted = check_acl_flows("eos", raw, json.dumps(flows), interface="Ethernet1")
        assert predicted["passed_known_checks"]
        assert [item["sequence"] for item in predicted["results"]] == [
            70,
            90,
            30,
            60,
            90,
            10,
            90,
            10,
        ]
    for flow, name in zip(flows, [row[0] for row in peer.CASES] + ["new-neighbor"], strict=True):
        count = 0 if phase in BOUND and flow["expected"] == "deny" else 3
        assert result["counts"][name] == count


def test_local_neighbor_solicitation_observed_even_with_explicit_egress_deny():
    row = PHASES["explicit-deny"]
    query = json.loads((trial.SOURCE / "flows.json").read_text())[5]
    assert query["icmp-type"] == 135
    query.update({"expected": "deny", "destination": "ff02::1:ff00:24"})
    prediction = check_acl_flows("eos", row["selected"], json.dumps([query]), "Ethernet1")
    assert prediction["results"][0]["sequence"] == 40
    assert prediction["passed_known_checks"] and not prediction["forwarding_verified"]
    assert row["traffic"]["solicitations"] == 1
    assert row["traffic"]["counts"]["new-neighbor"] == 3


@pytest.mark.parametrize("name,kind,code", peer.CASES)
def test_wire_selectors_checksums_and_hop_limit(name, kind, code):
    args = (peer.WARM, kind, code, b"test123")
    before = peer.packet(*args, 64, checksum)
    after = peer.packet(*args, 63, checksum)
    assert before[:9] + b"\x3f" + before[10:] == after
    assert before[:2] == b"\x86\xdd"
    assert before[10:26] == IPv6Address("2001:db8:1::53").packed
    assert before[26:42] == IPv6Address("2001:db8:2::10").packed
    assert before[8] == (58 if kind else 17)
    payload = before[42:]
    assert checksum(before[10:42] + struct.pack("!II", len(payload), before[8]) + payload) == 0
    if kind:
        assert payload[:2] == bytes([kind, code])
    else:
        assert struct.unpack("!HH", payload[:4]) == (41000, code)


@pytest.mark.parametrize(
    "before,after",
    [
        (" 2 0", " 2"),
        ("port-unreachable", "1 3"),
        ("neighbor-solicitation", "neighbor-advertisement"),
        ("access-group WEB6 out", "access-group WEB6 in"),
        (" 50 permit", " 50 deny"),
    ],
)
def test_reject_changed_readback(before, after):
    raw = PHASES["neighbors"]["selected"]
    assert before in raw
    raw = raw.replace("Ethernet1\n", "Ethernet1\n no switchport\n")
    with pytest.raises((CampaignError, ConfigError)):
        trial.selected(raw.replace(before, after), "neighbors")
