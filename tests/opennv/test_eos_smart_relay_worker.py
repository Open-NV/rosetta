import importlib.util
import struct
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[2] / "lab/eos/smart_relay/worker.py"
spec = importlib.util.spec_from_file_location("smart_relay_worker", PATH)
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)


def forwarded(xid, *, giaddr=worker.PRIMARY, source=worker.PRIMARY, chaddr=worker.CLIENT_MAC):
    bootp = (
        struct.pack(
            "!BBBBIHH4s4s4s4s16s64s128s",
            1,
            1,
            6,
            0,
            xid,
            0,
            0,
            b"\0" * 4,
            b"\0" * 4,
            b"\0" * 4,
            giaddr,
            chaddr + b"\0" * 10,
            b"\0" * 64,
            b"\0" * 128,
        )
        + worker.MAGIC
        + b"\x35\x01\x01\xff"
    )
    udp = struct.pack("!HHHH", 67, 67, 8 + len(bootp), 0) + bootp
    ip = struct.pack(
        "!BBHHHBBH4s4s",
        0x45,
        0,
        20 + len(udp),
        7,
        0,
        64,
        17,
        0,
        source,
        worker.HELPER_IP,
    )
    ip = ip[:10] + struct.pack("!H", worker.checksum(ip)) + ip[12:]
    return worker.SERVER_MAC + b"\x02\x00\x00\x00\x00\x03" + b"\x08\x00" + ip + udp


def test_discover_is_valid_fixed_client_dhcpv4():
    frame = worker.discover(0x524F5302)
    assert frame[:6] == b"\xff" * 6
    assert frame[6:12] == worker.CLIENT_MAC
    assert frame[12:14] == b"\x08\x00"
    ip = frame[14:]
    assert ip[9] == 17
    assert worker.checksum(ip[:20]) == 0
    assert struct.unpack("!HH", ip[20:24]) == (68, 67)
    bootp = ip[28:]
    assert bootp[0] == 1
    assert len(bootp) >= 300
    assert int.from_bytes(bootp[4:8], "big") == 0x524F5302
    assert int.from_bytes(bootp[8:10], "big") == 0
    assert bootp[28:34] == worker.CLIENT_MAC
    assert bootp[236:240] == worker.MAGIC
    assert bootp[240:244] == b"\x35\x01\x01\xff"


@pytest.mark.parametrize(
    ("giaddr", "expected"),
    [
        (worker.PRIMARY, "primary"),
        (worker.SECONDARY, "secondary"),
        (b"\xcb\x00\x71\x09", "unexpected"),
    ],
)
def test_forwarded_request_classifies_giaddr(giaddr, expected):
    assert (
        worker.parse_forward(
            forwarded(0x524F5301, giaddr=giaddr), b"\x02\x00\x00\x00\x00\x03", 0x524F5301
        )
        == expected
    )


@pytest.mark.parametrize(
    "frame,xid",
    [
        (forwarded(0x524F5300), 0x524F5301),
        (forwarded(0x524F5300, chaddr=b"\x02\x00\x00\x00\x00\x99"), 0x524F5300),
        (b"short", 0x524F5300),
    ],
)
def test_forwarded_request_rejects_nonmatching_identity(frame, xid):
    assert worker.parse_forward(frame, b"\x02\x00\x00\x00\x00\x03", xid) is None


def test_arp_reply_targets_only_the_private_upstream_router():
    router = b"\x02\x01\x02\x03\x04\x05"
    frame = worker.arp_reply(router)
    assert frame[:6] == router
    assert frame[12:14] == b"\x08\x06"
    assert frame[20:22] == b"\0\x02"
    assert frame[28:32] == worker.HELPER_IP
    assert frame[38:42] == worker.UPSTREAM


def test_one_shot_arp_request_asks_for_upstream_gateway():
    local = b"\x02\x01\x02\x03\x04\x05"
    frame = worker.arp_request(local, worker.UPSTREAM)
    assert frame[:6] == b"\xff" * 6
    assert frame[20:22] == b"\0\x01"
    assert frame[22:28] == local
    assert frame[38:42] == worker.UPSTREAM


def test_client_identity_varies_by_stage():
    identities = [bytes((2, 0, 0, 0, 0xA5, stage + 2)) for stage in range(5)]
    assert len(set(identities)) == 5
    assert all(
        worker.discover(0x524F5300 + stage, 2, identities[stage])[70:76] == identities[stage]
        for stage in range(5)
    )


@pytest.mark.parametrize("stage", [-1, 5, True, "0"])
def test_stage_is_strictly_bounded(stage):
    with pytest.raises(ValueError, match="stage"):
        worker.observe(stage)


def test_probe_rejects_mismatched_retry_and_checks_gateway_separately_from_ip_source():
    xid = 0x524F5300
    frame = forwarded(xid, source=worker.UPSTREAM, giaddr=worker.SECONDARY)
    assert worker.parse_forward(frame, frame[6:12], xid) == "secondary"
    assert worker.parse_forward(frame, frame[6:12], xid, secs=2) is None
    assert worker.parse_forward(frame[:-4], frame[6:12], xid) is None
    modified = frame.replace(worker.MAGIC + b"\x35\x01\x01", worker.MAGIC + b"\x35\x01\x03")
    assert worker.parse_forward(modified, frame[6:12], xid) is None


def test_projection_drops_unrelated_settings_and_never_copies_console_errors():
    from lab.eos.smart_relay import probe

    cli = (
        "hostname PRIVATE\ninterface Ethernet1\n ip address 10.0.0.1/30\n"
        "interface Ethernet2\n description PRIVATE\n no ip dhcp relay all-subnets\n!\n"
        "ip dhcp relay all-subnets default\n"
    )
    assert probe.select_config(cli) == [probe.CLIENT, " no " + probe.SUBNETS, probe.DEFAULT]
    with pytest.raises(probe.CampaignError) as caught:
        probe.select_config("interface Ethernet2\n ip helper-address PRIVATE\n")
    assert "PRIVATE" not in str(caught.value)
    assert probe.status(
        "DHCP Smart Relay is enabled\nInterface: Ethernet2\n DHCP Smart Relay is disabled\nInterface: PRIVATE\n DHCP Smart Relay is enabled"
    ) == {"global": "enabled", "client": "disabled"}


@pytest.mark.parametrize(
    "change", ["partial", "extra", "negative", "unknown", "boolean", "unresolved"]
)
def test_incomplete_or_unexpected_observations_fail_closed(change):
    from lab.eos.smart_relay import probe

    record = {
        "resolved": True,
        "sends": [{"sent": 1, "forwarded": ["primary"]} for _ in range(7)],
        "gateways": {"primary": 7, "secondary": 0, "unexpected": 0},
    }
    assert probe.validate(record) == record
    if change == "partial":
        record["sends"].pop()
    elif change == "extra":
        record["sends"][0]["private"] = "PRIVATE"
    elif change == "negative":
        record["gateways"]["primary"] = -1
    elif change == "unknown":
        record["sends"][0]["forwarded"] = ["PRIVATE"]
    elif change == "boolean":
        record["gateways"]["secondary"] = False
    else:
        record["resolved"] = False
    with pytest.raises(probe.CampaignError):
        probe.validate(record)


def test_preflight_requires_four_disconnected_pairs_even_with_lab_flag(monkeypatch):
    monkeypatch.setenv("ROSETTA_EOS_SMART_RELAY", "1")
    monkeypatch.setattr(Path, "is_file", lambda path: str(path) == "/.dockerenv")
    pairs = {0: "labmgmt0", 1: "labdata0", 2: "labaccess2", 3: "labaccess3"}
    monkeypatch.setattr(worker, "interface_pair", lambda i, name: pairs[i] == name)
    worker.preflight()
    for i, name in list(pairs.items()):
        pairs[i] = "wrong"
        with pytest.raises(ValueError, match="preflight"):
            worker.preflight()
        pairs[i] = name
