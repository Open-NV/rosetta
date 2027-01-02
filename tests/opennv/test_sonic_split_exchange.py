"""Regression controls for the SONiC split-mode BGP exchange."""

from unittest.mock import Mock

import pytest

from lab.eos.ipv6 import peer_worker as v6
from lab.eos.peer import peer_worker as v4
from lab.sonic.split.startup import peer, run
from opennv_rosetta import ConfigError, sonic_frr_bgp, sonic_split


def test_change_only_attaches_filters_to_same_pair_of_sessions():
    original, filtered = run.exchange_inputs().values()
    assert original.keys() == filtered.keys()
    for name in original:
        if name != "bgpd.conf":
            assert original[name] == filtered[name]
    for files in (original, filtered):
        assert sonic_split.render(sonic_split.parse(files)) == files
    assert filtered["bgpd.conf"].count(" prefix-list ") == 12
    assert "prefix-list" not in original["bgpd.conf"]
    assert (
        "".join(
            line
            for line in filtered["bgpd.conf"].splitlines(keepends=True)
            if " prefix-list " not in line
        )
        == original["bgpd.conf"]
    )


@pytest.mark.parametrize("withdraw", [False, True])
def test_peers_send_both_routes_in_each_family(withdraw):
    sessions = {4: Mock(), 6: Mock()}
    peer.send(sessions, withdraw)
    for version, sock in sessions.items():
        prefixes = []
        for call in sock.sendall.call_args_list:
            frame = call.args[0]
            assert frame[18] == 2
            removed, added = (
                v4.parse_update(frame[19:])
                if version == 4
                else v6.parse_ipv6_update(frame[19:], "2001:db8:12::1")
            )
            assert not (added if withdraw else removed)
            prefixes.extend(removed if withdraw else added)
        assert tuple(prefixes) == peer.REMOTE[version]


@pytest.mark.parametrize("version", [4, 6])
def test_received_prefixes_come_from_wire_and_unknown_exports_fail(version):
    def frame(prefix, withdraw):
        if version == 6:
            return v6.ipv6_update((prefix,), next_hop="2001:db8:12::2", withdraw=withdraw)
        return (
            v4.make_withdrawal(prefix) if withdraw else v4.make_update(prefix, next_hop="192.0.2.2")
        )

    routes = set()
    for prefix in peer.LOCAL[version]:
        peer.update(routes, version, (2, frame(prefix, False)[19:]))
    assert routes == set(peer.LOCAL[version])
    peer.update(routes, version, (2, frame(peer.LOCAL[version][1], True)[19:]))
    assert routes == {peer.LOCAL[version][0]}
    with pytest.raises(ValueError):
        peer.update(routes, version, (2, frame(peer.REMOTE[version][0], False)[19:]))
    with pytest.raises(ValueError):
        peer.update(routes, version, (3, b""))


def test_network_order_on_readback_does_not_mask_a_changed_policy():
    inputs = run.exchange_inputs()["changed"]
    expected = {key: inputs[key] for key in ("config_db.json", "bgpd.conf")}
    received = expected["bgpd.conf"].replace(
        "  network 203.0.113.0/24\n  network 192.0.2.0/30",
        "  network 192.0.2.0/30\n  network 203.0.113.0/24",
    )

    def compare(text):
        return sonic_split.check(
            expected,
            startup=expected,
            running={**expected, "bgpd.conf": text},
            daemons="zebra bgpd mgmtd",
        )["issues"]

    assert received != expected["bgpd.conf"]
    assert compare(received) == []
    assert compare(received.replace("permit 198.51.100.0/25", "deny 198.51.100.0/25")) == [
        "running-bgpd.conf-different"
    ]


def test_conflicting_bgp_and_rip_definitions_fail_even_after_structured_edit():
    files = run.exchange_inputs()["changed"]
    files["bgpd.conf"] = files["bgpd.conf"].replace("IN4", "PARTNER-IN")
    with pytest.raises(ConfigError):
        sonic_split.parse(files)
    files["bgpd.conf"] = files["bgpd.conf"].replace(
        "seq 10 permit 198.51.100.0/25\nip prefix-list PARTNER-IN seq 20 deny 0.0.0.0/0 le 32",
        "seq 10 permit 198.51.100.0/24",
    )
    models = sonic_split.parse(files)
    assert sonic_split.parse(sonic_split.render(models)) == models
    filters = models["bgpd.conf"][sonic_frr_bgp.ROOT]["prefix-list"]
    common = next(item for item in filters if item["name"] == "PARTNER-IN")
    common["entry"][0]["action"] = "deny"
    with pytest.raises(ConfigError):
        sonic_split.render(models)
