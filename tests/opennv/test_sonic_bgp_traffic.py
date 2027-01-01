"""Offline protocol checks for the small SONiC BGP forwarding probe."""

from lab.sonic.bgp_startup import traffic


def test_payload_round_trip_keeps_probe_identity():
    raw = traffic.payload("restored", 6, "allowed", 7, "abc123")

    assert traffic.parse_payload(raw) == ("restored", 6, "allowed", "abc123", 7)


def test_payloads_are_unique_across_probe_dimensions():
    probes = {
        traffic.payload(stage, family, kind, seq, "n")
        for stage in ("advertised", "withdrawn")
        for family in (4, 6)
        for kind in ("control", "allowed", "blocked")
        for seq in range(traffic.COUNT)
    }

    assert len(probes) == 2 * 2 * 3 * traffic.COUNT


def test_parser_rejects_malformed_or_unrelated_datagrams():
    assert traffic.parse_payload(b"not-a-probe") is None
    assert traffic.parse_payload(b"sonic-bgp:stage:nope:allowed:n:0") is None


def test_probe_matrix_targets_peer_and_both_policy_prefixes():
    assert traffic.DESTS[4] == {
        "control": "192.0.2.102",
        "allowed": "203.0.113.7",
        "blocked": "203.0.113.135",
    }
    assert traffic.DESTS[6] == {
        "control": "2001:db8:1::2",
        "allowed": "2001:db8:110::7",
        "blocked": "2001:db8:111::7",
    }
