"""Offline contract checks for the fixed C8000V EPC wire peer."""

from lab.c8000v import epc_peer as peer


class FakeEndpoints:
    def __init__(self, stack=None):
        self.sent = []
        self.received = set()
        self.counts = [0] * 20
        self.duplicates = False

    def send(self, phase, family, case, attempt):
        self.sent.append((phase, family, case, attempt))
        self.received.add((family, case, attempt))
        index = peer.acl_portable_peer.CASES.index(case)
        self.counts[index] += 1

    def listen(self, seconds, phase):
        pass


def test_contract_and_point_specific_match_case():
    assert peer.POINTS == ("IN1", "OUT2", "REV2")
    assert peer.GROUPS == ("warm", "control", "match")
    assert peer.matching_case("IN1") == "udp-5305"
    assert peer.matching_case("OUT2") == "udp-5305"
    assert peer.matching_case("REV2") == "reverse"


def test_match_and_control_probe_counts_and_phases():
    for point in peer.POINTS:
        match = FakeEndpoints()
        peer.send_group(match, point, "match")
        assert len(match.sent) == 3
        assert {row[0] for row in match.sent} == {f"epc-{point}-match"}
        assert {row[2] for row in match.sent} == {peer.matching_case(point)}

        control = FakeEndpoints()
        peer.send_group(control, point, "control")
        assert len(control.sent) == 4
        assert all(row[0] == f"epc-{point}-control" for row in control.sent)
        assert {row[2] for row in control.sent} == {
            "udp-5305",
            "wrong-source",
            "reverse",
        } - {peer.matching_case(point)}
        assert all(row[3] in (1, 2) for row in control.sent)


def test_warm_observes_forward_and_reverse():
    endpoint = FakeEndpoints()
    peer.send_group(endpoint, "REV2", "warm")
    assert {(row[0], row[2]) for row in endpoint.sent} == {
        ("epc-REV2-warm", "udp-5305"),
        ("epc-REV2-warm", "reverse"),
    }


def test_main_prints_six_count_fields(monkeypatch, capsys):
    monkeypatch.setattr(peer, "Endpoints", FakeEndpoints)
    monkeypatch.setattr(peer.sys, "argv", ["epc_peer.py", "IN1", "match"])
    assert peer.main() == 0
    assert capsys.readouterr().out.strip() == "wire|IN1|match|3|0|0|0"


def test_main_rejects_bad_argument_count_or_values(monkeypatch):
    monkeypatch.setattr(peer.sys, "argv", ["epc_peer.py", "IN1"])
    assert peer.main() == 2
    monkeypatch.setattr(peer.sys, "argv", ["epc_peer.py", "IN3", "match"])
    assert peer.main() == 2
