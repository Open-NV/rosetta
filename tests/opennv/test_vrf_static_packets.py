"""Packet and replay checks for the isolated two-VLAN static NAT exchange."""

import socket

import pytest

from lab.c8000v import edge_peer as edge
from lab.c8000v import vrf_pat_peer
from lab.c8000v import vrf_static_peer as peer


def _view(frame):
    """Return the Ethernet, IPv4 and UDP fields from an untagged or tagged frame."""
    tagged = frame[12:14] == b"\x81\x00"
    offset = 18 if tagged else 14
    return {
        "dst_mac": frame[:6],
        "src_mac": frame[6:12],
        "vlan": int.from_bytes(frame[14:16], "big") & 0x0FFF if tagged else None,
        "src_ip": socket.inet_ntoa(frame[offset + 12 : offset + 16]),
        "dst_ip": socket.inet_ntoa(frame[offset + 16 : offset + 20]),
        "sport": int.from_bytes(frame[offset + 20 : offset + 22], "big"),
        "dport": int.from_bytes(frame[offset + 22 : offset + 24], "big"),
    }


@pytest.mark.parametrize("vlan", (10, 20))
@pytest.mark.parametrize("inbound", (False, True))
def test_static_peer_frames_have_expected_effective_headers(vlan, inbound):
    incoming = peer.frame(vlan, inbound, routed=False)
    routed = peer.frame(vlan, inbound, routed=True)
    before, after = _view(incoming), _view(routed)
    client_mac = vrf_pat_peer.MAC[vlan]
    lan_router = edge.ROUTER_MAC[edge.INSIDE]
    wan_router = edge.ROUTER_MAC[edge.OUTSIDE]

    assert before["vlan"] == (None if inbound else vlan)
    assert after["vlan"] == (vlan if inbound else None)
    assert (before["src_mac"], before["dst_mac"]) == (
        (edge.HOST_MAC[edge.REMOTE], wan_router) if inbound else (client_mac, lan_router)
    )
    assert (after["src_mac"], after["dst_mac"]) == (
        (lan_router, client_mac) if inbound else (wan_router, edge.HOST_MAC[edge.REMOTE])
    )
    assert (before["src_ip"], before["dst_ip"], before["sport"], before["dport"]) == (
        (edge.REMOTE, peer.PUBLIC[vlan], 9500, 45000)
        if inbound
        else ("192.0.2.21", edge.REMOTE, 45000, 9500)
    )
    assert (after["src_ip"], after["dst_ip"], after["sport"], after["dport"]) == (
        (edge.REMOTE, "192.0.2.21", 9500, 45000)
        if inbound
        else (peer.PUBLIC[vlan], edge.REMOTE, 45000, 9500)
    )
    side = vrf_pat_peer.LAN if inbound else vrf_pat_peer.WAN
    assert len(vrf_pat_peer.digest(side, routed)) == 64


@pytest.mark.parametrize("vlan", (10, 20))
@pytest.mark.parametrize("inbound", (False, True))
def test_routed_frames_reject_corrupt_ip_or_transport_checksums(vlan, inbound):
    side = vrf_pat_peer.LAN if inbound else vrf_pat_peer.WAN
    packet = bytearray(peer.frame(vlan, inbound, routed=True))
    assert vrf_pat_peer.digest(side, bytes(packet))

    # Alter an IPv4 address without updating the header and UDP checksums.
    packet[30] ^= 1
    with pytest.raises(ValueError):
        vrf_pat_peer.digest(side, bytes(packet))


def test_static_peer_replay_accepts_its_canonical_evidence():
    capture = b"static VRF readback fixture"
    report = peer.expected(capture)
    raw = edge.encode(report)

    assert peer.replay(raw, capture) == report


@pytest.mark.parametrize("mutation", ("capture", "missing", "digest", "address", "tag"))
def test_static_peer_replay_rejects_inconsistent_evidence(mutation):
    capture = b"static VRF readback fixture"
    report = peer.expected(capture)
    if mutation == "capture":
        altered_capture = capture + b" changed"
        raw = edge.encode(report)
    else:
        altered_capture = capture
        if mutation == "missing":
            report["observed"].pop()
        elif mutation == "digest":
            report["observed"][0]["sha256"] = "0" * 64
        elif mutation == "address":
            report["observed"][0]["address"] = "198.51.100.99"
        elif mutation == "tag":
            report["observed"][0]["vlan"] = 20
        raw = edge.encode(report)

    with pytest.raises(ValueError):
        peer.replay(raw, altered_capture)
