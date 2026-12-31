"""Exercise the dual-stack peer and replay the saved VyOS observations offline."""

import hashlib
import io
import json
import shlex

import pytest

from lab.vyos.bgp_transit import bundle, peer, probe, report
from opennv_rosetta import parse, translate
from opennv_rosetta.bgp_filter_check import check_filters

TRIAL = bundle.ROOT / "fixtures/captures/vyos/bgp-transit/trial-2"


def test_candidate_and_guest_are_reproducible():
    bundle.verify()
    assert bundle.archive() == bundle.archive()
    commands = probe.planned()
    assert len(commands) == len(set(commands)) == 50
    for index, version in ((46, 4), (48, 6)):
        assert commands[index].endswith(" network " + peer.OUTBOUND[version][0])


@pytest.mark.parametrize("version", [4, 6])
def test_peer_requires_permitted_export_then_withdrawal_and_replacement(version):
    allowed, denied = peer.OUTBOUND[version]

    def message(prefix, remove=False):
        if version == 4:
            frame = (
                peer.v4.make_withdrawal(prefix)
                if remove
                else peer.v4.make_update(prefix, asn=peer.v4.REMOTE_AS, next_hop=peer.v4.EOS_IP)
            )
        else:
            frame = peer.v6.ipv6_update([prefix], withdraw=remove, next_hop=peer.v6.EOS_IP)
        return frame[18], frame[19:]

    seen = set()
    peer.receive(version, (4, b""), seen, False)
    peer.receive(version, message(allowed), seen, False)
    assert seen == {allowed}
    for update, withdrawing in (
        (message(denied), False),
        (message(denied, True), True),
        (message(allowed, True), False),
        (message(allowed), True),
        ((3, b""), False),
    ):
        with pytest.raises(peer.Failure):
            peer.receive(version, update, seen, withdrawing)
        assert seen == {allowed}
    peer.receive(version, message(allowed, True), seen, True)
    assert not seen
    with pytest.raises(peer.Failure):
        peer.receive(version, message(allowed, True), seen, True)
    peer.receive(version, message(allowed), seen, False)
    assert seen == {allowed}


@pytest.mark.parametrize("version,via", [(4, "192.0.2.102"), (6, "2001:db8:1::2")])
def test_routing_table_and_forwarding_table_must_agree(version, via):
    permitted, denied = peer.INBOUND[version]
    local = peer.OUTBOUND[version]
    table = {"routes": {prefix: [{}] for prefix in (permitted, *local)}}
    routes = [{"dst": permitted, "gateway": via, "dev": "eth0"}]
    routes.extend({"dst": p, "type": "blackhole"} for p in local)
    expected = ["1011", "peer", "absent", "blackhole", "blackhole"]
    assert probe.summarize(version, table, routes) == expected
    for alternative in (
        routes[1:],
        [*routes, routes[0]],
        [*routes, {"dst": denied, "type": "blackhole"}],
        [routes[0] | {"dev": "eth1"}, *routes[1:]],
    ):
        assert probe.summarize(version, table, alternative) != expected
    table["routes"][denied] = [{}]
    assert probe.summarize(version, table, routes)[0] == "1111"


def test_guest_rejects_work_outside_its_namespace(monkeypatch):
    for role in (["peer"], ["receive", "before"], ["send", "before"]):
        monkeypatch.setattr(probe.sys, "argv", ["local", *role])
        assert probe.main() == 2


def test_stopped_trial_preserves_only_its_confirmed_configuration():
    prior = TRIAL.with_name("trial-1")
    info = json.loads((prior / "provenance.json").read_text())
    for name, digest in info["artifacts"].items():
        assert hashlib.sha256((prior / name).read_bytes()).hexdigest() == digest
    events = (prior / "progress.txt").read_text()
    assert events.splitlines()[0] == "start " + info["guest_sha256"]
    assert events.endswith("step endpoints\nfail peer-updates\n")
    assert not (prior / "observations.json").exists()
    reads = (line for line in events.splitlines() if line.startswith("read "))
    assert report.decode_readback(reads, "initial") == (prior / "initial.set").read_text()
    with pytest.raises(ValueError, match="peer-before"):
        report.replay(
            events.replace(info["guest_sha256"], hashlib.sha256(bundle.archive()).hexdigest())
        )


def test_saved_transit_results_and_each_native_readback():
    info = json.loads((TRIAL / "provenance.json").read_text())
    for name, digest in info["artifacts"].items():
        assert hashlib.sha256((TRIAL / name).read_bytes()).hexdigest() == digest
    result, reads = report.replay((TRIAL / "progress.txt").read_text())
    assert result == json.loads((TRIAL / "observations.json").read_text())
    assert result["readback_commands"] == {"initial": 50, "removed": 48, "replaced": 50}
    for phase, raw in reads.items():
        assert raw == (TRIAL / (phase + ".set")).read_text()
        model = parse("vyos", raw)
        assert parse("vyos", translate("vyos", model)) == model
    assert parse("vyos", reads["initial"]) == parse("vyos", reads["replaced"])


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("step peer-removed\n", ""),
        ("step commit-removed", "step commit-initial"),
        ("step peer-replaced", "step peer-finish"),
        ("state restored 1011", "state restored 1111"),
        ("counts advertised 8 8 0 8 8 0", "counts advertised 8 8 0 8 8 1"),
        ("counts withdrawn 8 0", "counts withdrawn 8 1"),
        ("counts before 8", "counts before 0"),
        ("read initial ", "read initial 99-0,"),
        ("step cleanup\n", ""),
        ("pass\n", "pass\nextra\n"),
    ],
)
def test_fail_closed_for_incomplete_or_changed_observations(old, new):
    events = (TRIAL / "progress.txt").read_text()
    assert old in events
    with pytest.raises(ValueError):
        report.replay(events.replace(old, new, 1))


@pytest.mark.parametrize("version", [4, 6])
def test_compare_offline_decisions_with_both_ends_of_the_live_peer(version):
    report_data = json.loads((TRIAL / "observations.json").read_text())
    cases = json.loads((bundle.ROOT / f"examples/bgp-routes-ipv{version}.json").read_text())[:4]
    # Exclude precisely the twelve lab-only commands. Keep every device policy line.
    support = {tuple(shlex.split(row)) for row in probe.planned()[38:]}
    for phase, stage in (
        ("initial", "advertised"),
        ("initial", "restored"),
        ("replaced", "replaced"),
    ):
        raw = (TRIAL / (phase + ".set")).read_text()
        policy = [line for line in raw.splitlines() if tuple(shlex.split(line)) not in support]
        assert len(policy) == 38
        checked = check_filters("vyos", parse("vyos", "\n".join(policy) + "\n"), cases)
        assert checked["passed"]
        observed = report_data["stages"][stage][f"ipv{version}"]
        for case, decision in zip(cases, checked["routes"], strict=True):
            prefix = case["prefix"]
            permit = decision["actual"] == "permit"
            if case["direction"] == "import":
                assert (prefix in observed["bgp_routes"]) == permit
                assert observed["forwarding_table"][prefix] == ("peer" if permit else "absent")
                if stage != "replaced":
                    key = "allowed" if permit else "denied"
                    assert observed["udp_received"][key] == (8 if permit else 0)
            else:
                assert prefix in observed["bgp_routes"]
                assert (prefix in observed["received_by_peer"]) == permit


def test_peer_loop_tracks_routes_per_family(monkeypatch, capsys):
    # A packet decoder test alone cannot detect passing the entire routing
    # dictionary instead of its per-family set to receive().
    class Socket:
        def __init__(self, payload):
            self.messages = io.BytesIO(payload)

        def recv(self, size):
            return self.messages.read(size)

    v4 = peer.v4
    v6 = peer.v6
    prefix4 = peer.OUTBOUND[4][0]
    prefix6 = peer.OUTBOUND[6][0]
    announce4 = v4.make_update(prefix4, v4.REMOTE_AS, v4.EOS_IP)
    announce6 = v6.ipv6_update([prefix6], next_hop=v6.EOS_IP)
    a = Socket(announce4 + v4.make_withdrawal(prefix4) + announce4)
    b = Socket(announce6 + v6.ipv6_update([prefix6], withdraw=True) + announce6)
    commands = io.StringIO("remove\nremoved\nreplace\nreplaced\nfinish\n")
    sequence = iter(
        [[a], [b], [commands], [commands], [a, b], [commands], [commands], [b], [a], [commands]]
    )
    monkeypatch.setattr(peer.sys, "stdin", commands)
    monkeypatch.setattr(peer.select, "select", lambda *_: (next(sequence), [], []))
    peer.serve({4: a, 6: b})
    assert capsys.readouterr().out.splitlines() == [
        "before",
        "remove",
        "removed",
        "replace",
        "replaced",
        "finish",
    ]
