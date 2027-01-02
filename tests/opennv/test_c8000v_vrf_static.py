"""Check inside routing table selection, shared WAN addresses and observed deliveries."""

import hashlib
import json

import pytest

from lab.c8000v import vrf_static_peer as lab
from lab.c8000v.replay import INPUT, OUTPUT
from lab.c8000v.replay_vrf_static import SOURCE, verify
from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

CASES = {
    row["id"]: row["native"]
    for row in json.loads((SOURCE.parents[2] / "fixtures/research/iosxe.json").read_text())
    if row["id"].startswith("iosxe-vrf-static-")
}
LINES = SOURCE.read_text().splitlines()
HEADER = "\n".join(
    [
        INPUT,
        "configure terminal",
        LINES[0],
        "no logging console",
        *("exit" if line == "!" else line.strip() for line in LINES[1:]),
        "end",
        "terminal length 0",
        OUTPUT,
        "",
    ]
)
BODY = "\n".join(line for line in LINES if line not in {"!", " no shutdown"}) + "\n"


def test_static_and_dynamic_nat_keep_separate_vrf_scopes():
    assert CASES["iosxe-vrf-static-overlap"] == SOURCE.read_text()
    raw = CASES["iosxe-vrf-static-plus-overload"]
    model = parse("iosxe", raw)
    nat = model[ROOT]["nat44"]
    assert [row["vrf"] for row in nat["static-mapping"]] == ["BLUE", "GREEN"]
    assert [row["vrf"] for row in nat["dynamic-mapping"]] == ["BLUE", "GREEN"]
    assert all(row["overload"] for row in nat["dynamic-mapping"])
    assert check_device("iosxe", raw, readback=translate("iosxe", model)).passed_offline_checks
    # A public-address swap changes tenant ownership even with identical private addresses.
    changed = raw.replace(".21 vrf BLUE", ".22 vrf BLUE").replace(".22 vrf GREEN", ".21 vrf GREEN")
    assert check_device("iosxe", raw, readback=changed).comparison == "different"


def test_public_address_reuse_and_repeated_server_in_one_vrf_are_rejected():
    model = parse("iosxe", BODY)
    rows = model[ROOT]["nat44"]["static-mapping"]
    rows[1]["vrf"] = "BLUE"
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    rows[1]["vrf"] = "GREEN"
    rows[1]["global-address"] = rows[0]["global-address"]
    with pytest.raises(ConfigError):
        translate("iosxe", model)


def replay(text):
    capture = text.encode()
    return verify(capture, lab.edge.encode(lab.expected(capture)))


def test_filtered_input_and_readback_agree():
    assert replay(HEADER + BODY) == BODY


@pytest.mark.parametrize(
    "before,after",
    [
        ("dot1Q 20", "dot1Q 10"),
        ("198.51.100.21 vrf BLUE", "198.51.100.21 vrf GREEN"),
        ("192.0.2.21 198.51.100.22", "192.0.2.22 198.51.100.22"),
        ("ip nat inside\n", "ip nat outside\n"),
        (" vrf GREEN\n", "\n"),
        (" global\n", "\n"),
    ],
)
def test_altered_readback_fails_even_when_the_packet_report_is_rebound(before, after):
    assert before in BODY
    with pytest.raises(ConfigError):
        replay(HEADER + BODY.replace(before, after, 1))


def test_swapping_lan_bindings_fails_with_all_original_lines_present():
    swapped = BODY.replace("forwarding BLUE", "forwarding TEMP")
    swapped = swapped.replace("forwarding GREEN", "forwarding BLUE")
    swapped = swapped.replace("forwarding TEMP", "forwarding GREEN")
    assert sorted(BODY.splitlines()) == sorted(swapped.splitlines())
    with pytest.raises(ConfigError):
        replay(HEADER + swapped)


@pytest.mark.parametrize(
    "fault", [None, "missing", "wrong-tag", "wrong-address", "unassigned", "late"]
)
def test_static_exchange_enforces_delivery_and_silence(monkeypatch, fault):
    links = [object(), object()]
    sent = []
    remaining = iter(lab.probes())

    def send(link, packet):
        sent.append((link, packet))

    def receive(links, seconds, confirmed, *, all_udp=False):
        if not all_udp:
            confirmed.update({0, 10, 20})
            return
        probe = next(remaining, None)
        if probe is None:
            if fault == "late":
                yield lab.peer.LAN, lab.frame(10, True, routed=True)
            return
        phase, vlan, inbound = probe
        assert sent[-1] == (
            links[lab.peer.WAN if inbound else lab.peer.LAN],
            lab.frame(vlan, inbound, routed=False, phase=phase),
        )
        if phase == "control":
            if fault == "unassigned":
                yield lab.peer.LAN, lab.frame(vlan, True, routed=True)
            return
        if fault == "missing":
            return
        if (inbound and fault == "wrong-tag") or (not inbound and fault == "wrong-address"):
            vlan = 30 - vlan
        yield (
            lab.peer.LAN if inbound else lab.peer.WAN,
            lab.frame(vlan, inbound, routed=True, phase=phase),
        )

    monkeypatch.setattr(lab.peer, "send", send)
    monkeypatch.setattr(lab.peer, "receive", receive)
    report = {"observed": []}
    if fault is not None:
        with pytest.raises(ValueError):
            lab.exercise(links, report)
        assert not report.get("complete")
        return
    lab.exercise(links, report)
    assert report["complete"]
    assert report["observed"] == lab.expected(b"sample")["observed"]
    assert report["unmapped"] == "198.51.100.23"


@pytest.mark.parametrize(
    "sample,warning",
    [
        (
            BODY.replace("vrf forwarding GREEN", "vrf forwarding BLUE"),
            "nat44-static-vrf-inside-interface-review-required",
        ),
        (
            BODY.replace("ip nat outside", "ip nat inside"),
            "nat44-static-global-outside-interface-review-required",
        ),
        (
            BODY.replace("198.51.100.21 vrf", "198.51.100.1 vrf"),
            "nat44-static-public-address-overlap-review-required",
        ),
        (
            BODY + "ip nat inside source static tcp 192.0.2.44 443 198.51.100.22 8443\n",
            "nat44-static-public-address-overlap-review-required",
        ),
    ],
)
def test_review_an_inconsistent_candidate_even_if_the_device_echoes_it(sample, warning):
    report = check_device("iosxe", sample, readback=sample)
    assert report.comparison == "identical"
    assert report.candidate.issues == report.readback.issues == (warning,)
    assert not report.passed_offline_checks


@pytest.mark.parametrize(
    "first,last,overlap", [(19, 20, False), (19, 21, True), (22, 27, True), (23, 27, False)]
)
def test_active_dynamic_pool_must_leave_room_for_public_servers(first, last, overlap):
    raw = CASES["iosxe-vrf-static-plus-overload"]
    raw = raw.replace("interface GigabitEthernet2 vrf BLUE", "pool WAN vrf BLUE")
    raw += f"ip nat pool WAN 198.51.100.{first} 198.51.100.{last} prefix-length 24\n"
    result = check_device("iosxe", raw).candidate
    assert not result.unresolved
    assert ("nat44-static-public-address-overlap-review-required" in result.issues) == overlap


def test_recorded_static_vrf_trial_binds_settings_to_eight_deliveries():
    folder = SOURCE.parents[2] / "fixtures/captures/iosxe/c8000v-vrf-static/trial-1"
    meta = json.loads((folder / "provenance.json").read_text())
    assert meta["removed"] and meta["runner_exit"] == 0 and meta["result"] == "matched"
    assert meta["mode"] == "vrf-static" and meta["lan_ctrl_vlan"] == "off"
    assert meta["selected_lines"] == 27
    assert (
        meta["runner_sha256"][meta["candidate"]] == hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    )
    capture = (folder / "filtered.txt").read_bytes()
    traffic = (folder / "vrf-static.json").read_bytes()
    assert hashlib.sha256(capture).hexdigest() == meta["filtered_sha256"]
    assert hashlib.sha256(traffic).hexdigest() == meta["observations_sha256"]
    assert verify(capture, traffic) == (folder / "running-readback.cfg").read_text()
    report = json.loads(traffic)
    assert report["unmapped"] == "198.51.100.23" and report["silent_seconds"] == 3
    assert [row["vlan"] for row in report["observed"]] == [10, 20, 20, 10, 20, 10, 10, 20]
    assert [row["direction"] for row in report["observed"]] == [
        "to-server",
        "to-server",
        "to-client",
        "to-client",
    ] * 2
