from __future__ import annotations

import json

import pytest

from lab.vyos.macsec import probe

COUNTERS = """macsec0: protect on validate strict sc off sa off encrypt on send_sci on
TXSC: 0011223344550001 on SA 0
stats: OutPktsProtected OutPktsEncrypted OutOctetsProtected OutOctetsEncrypted
       8 7 600 540
RXSC: 0011223344660001, state on
stats: InOctetsValidated InOctetsDecrypted InPktsUnchecked InPktsOK
       500 480 0 5
"""


def test_parse_macsec_packet_and_octet_counters():
    assert probe.parse_counters(COUNTERS) == probe.Counters(tx_encrypted=7, rx_decrypted=480)


def test_parse_counters_fails_closed_on_missing_or_malformed_fields():
    with pytest.raises(ValueError):
        probe.parse_counters("macsec0: encrypt on")
    with pytest.raises(ValueError):
        probe.parse_counters(COUNTERS.replace("       8 7 600 540", "       8 x 600 540"))


def test_parse_counter_accepts_iproute2_dash_for_unavailable_siblings():
    output = COUNTERS.replace("       8 7 600 540", "       - 7 - 540")
    assert probe.parse_counters(output) == probe.Counters(tx_encrypted=7, rx_decrypted=480)


def test_active_mka_requires_tx_and_rx_secure_channels():
    assert probe.has_active_mka(COUNTERS)
    assert not probe.has_active_mka(COUNTERS.replace("RXSC:", "RX:"))
    assert not probe.has_active_mka(COUNTERS.replace("state on", "state off"))


def test_peer_macsec_interface_detection_requires_exactly_one():
    rows = [
        {"ifname": "lo", "linkinfo": {"info_kind": "loopback"}},
        {"ifname": "macsec8", "linkinfo": {"info_kind": "macsec"}},
    ]
    assert probe.peer_macsec_name(json.dumps(rows)) == "macsec8"
    with pytest.raises(ValueError):
        probe.peer_macsec_name(json.dumps(rows + [rows[1]]))
    with pytest.raises(ValueError):
        probe.peer_macsec_name("{}")


def test_parse_ping_requires_summary_and_reads_counts():
    assert probe.parse_ping("3 packets transmitted, 3 received, 0% packet loss, time 2ms") == (3, 3)
    with pytest.raises(ValueError):
        probe.parse_ping("ping: connect: Network is unreachable")


def test_vyos_cli_script_is_noninteractive_and_never_saves():
    script = probe._vyos_script("a" * 32, "b" * 64).decode()
    assert "source /opt/vyatta/etc/functions/script-template" in script
    assert "configure || exit 20" in script
    assert "commit || exit 22" in script
    assert "save" not in script
    assert "ROSETTA_INTERNAL_COMMIT_OK" in script
    assert "run show interfaces macsec" not in script
    assert "a" * 32 in script and "b" * 64 in script


def test_peer_supplicant_config_uses_ephemeral_mka_values_without_logging():
    config = probe._wpa_config("c" * 32, "d" * 64).decode()
    assert "macsec_policy=1" in config
    assert "macsec_integ_only=0" in config
    assert "mka_priority=20" in config
    assert "mka_cak=" + "c" * 32 in config
    assert "mka_ckn=" + "d" * 64 in config


def test_marker_contract_is_single_allowlisted_line():
    fields = {
        "ping_tx": 3,
        "ping_rx": 3,
        "tx_encrypted_delta": 9,
        "rx_decrypted_delta": 768,
        "peer_tx_encrypted_delta": 8,
        "peer_rx_decrypted_delta": 740,
    }
    assert probe.marker("PASS", fields) == (
        "ROSETTA_MACSEC_PROBE status=PASS ping_tx=3 ping_rx=3 "
        "tx_encrypted_delta=9 rx_decrypted_delta=768 "
        "peer_tx_encrypted_delta=8 peer_rx_decrypted_delta=740"
    )
    assert probe.marker("FAIL", "mka_timeout") == (
        "ROSETTA_MACSEC_PROBE status=FAIL reason=mka_timeout"
    )
    assert probe.marker("FAIL", "raw-key-value") == (
        "ROSETTA_MACSEC_PROBE status=FAIL reason=internal"
    )
    assert "\n" not in probe.marker("PASS", fields)


def test_failure_enum_is_closed_and_fixed():
    assert probe.FAILURE_REASONS == {
        "preflight_template",
        "preflight_ram",
        "preflight_ip",
        "preflight_ping",
        "preflight_supplicant",
        "preflight_sudo",
        "preflight_eth0",
        "preflight_eth1",
        "preflight_routes",
        "preflight_default",
        "preflight_namespace",
        "preflight_macsec",
        "preflight_peer",
        "preflight",
        "namespace",
        "peer_driver",
        "peer_start",
        "config",
        "commit",
        "warm_no_tx",
        "warm_no_peer_rx",
        "warm_no_peer_tx",
        "warm_no_rx",
        "warm_no_reply",
        "ping_loss",
        "ping_summary",
        "ping_command",
        "mka_timeout",
        "counter_read",
        "ping",
        "counter_validation",
        "cleanup",
        "internal",
    }


def test_failed_preflight_cannot_remove_existing_peer_files(tmp_path, monkeypatch):
    existing = tmp_path / "peer.conf"
    existing.write_text("unrelated")
    monkeypatch.setattr(probe, "PEER_CONF", existing)
    assert probe.probe(object()) == ("FAIL", "preflight")
    assert existing.read_text() == "unrelated"


def test_key_free_candidate_matches_guest_commands():
    from pathlib import Path

    from lab.vyos.macsec.report import FAILURES
    from opennv_rosetta import parse, translate
    from opennv_rosetta.vyos_paths import require_valid

    assert probe.FAILURE_REASONS == FAILURES
    candidate = (
        Path(__file__).parents[2] / "fixtures/captures/vyos/macsec/candidate.set"
    ).read_text()
    script = probe._vyos_script("omit", "omit").decode()
    statements = [
        line.split(" ||")[0] for line in script.splitlines() if line.startswith("set interfaces ")
    ]
    assert [line for line in statements if "omit" not in line] == candidate.splitlines()
    assert len(statements) == 7 and len(require_valid(candidate).commands) == 5
    expected = {
        "name": "macsec0",
        "address": ["192.0.2.1/30"],
        "vyos-macsec": {
            "source-interface": "eth0",
            "cipher": "gcm-aes-128",
            "encrypt": True,
            "mka-priority": 10,
        },
    }
    model = parse("vyos", candidate)
    assert model["opennv-rosetta:device"]["interfaces"]["interface"][0]["config"] == expected
    assert parse("vyos", translate("vyos", model)) == model


def test_preflight_inventory_requires_real_device_kind_or_reserved_name(monkeypatch):
    links = [
        {"ifname": "lo"},
        {"ifname": "eth0"},
        {"ifname": "eth1", "linkinfo": {"info_kind": "virtio"}},
    ]

    def fake(runtime, argv, reason):
        assert argv == ["ip", "-j", "-d", "link", "show"]
        return json.dumps(links)

    monkeypatch.setattr(probe, "_run", fake)
    assert probe._macsec_listing(None) == []
    links.append({"ifname": "protected", "linkinfo": {"info_kind": "macsec"}})
    assert probe._macsec_listing(None) == [links[-1]]
    links[-1] = {"ifname": "macsec0"}
    assert probe._macsec_listing(None) == [links[-1]]
    for invalid in ({}, {"ifname": "eth2", "linkinfo": None}, False, None):
        links[-1] = invalid
        with pytest.raises(probe.ProbeFailure, match="counter_read"):
            probe._macsec_listing(None)


def test_sixth_observation_stopped_at_link_inventory():
    from pathlib import Path

    trial = json.loads(
        (Path(__file__).parents[2] / "fixtures/captures/vyos/macsec/trial-6.json").read_text()
    )
    assert (
        trial["reason"] == "preflight_macsec"
        and trial["status"] == "fail"
        and "counters" not in trial
    )


@pytest.mark.parametrize(
    ("codes", "local", "peer", "expected"),
    [
        ([1, 1, 0], (0, 0), (0, 0), None),
        ([1] * 6, (0, 0), (0, 0), "warm_no_tx"),
        ([1] * 6, (1, 0), (0, 0), "warm_no_peer_rx"),
        ([1] * 6, (1, 0), (0, 1), "warm_no_peer_tx"),
        ([1] * 6, (1, 0), (1, 1), "warm_no_rx"),
        ([1] * 6, (1, 1), (1, 1), "warm_no_reply"),
    ],
)
def test_warmup_separate_from_three_packet_sample(monkeypatch, codes, local, peer, expected):
    from types import SimpleNamespace

    calls = []

    def ping(args, timeout):
        calls.append(args)
        assert args[args.index("-c") + 1] == "1"
        return SimpleNamespace(returncode=codes[len(calls) - 1])

    samples = iter([(0, 0), (0, 0), local, peer])
    monkeypatch.setattr(probe.time, "sleep", lambda delay: None)
    monkeypatch.setattr(probe, "_macsec_stats", lambda *a: ("", probe.Counters(*next(samples))))
    runtime = SimpleNamespace(run=ping)
    if expected:
        with pytest.raises(probe.ProbeFailure, match=expected):
            probe._warm_path(runtime, "macsec1")
    else:
        probe._warm_path(runtime, "macsec1")
    assert len(calls) == len(codes)


@pytest.mark.parametrize(
    ("code", "output", "reason"),
    [
        (2, b"invalid deadline", "ping_command"),
        (1, b"3 packets transmitted, 2 received, 33% packet loss", "ping_loss"),
        (0, b"no summary", "ping_summary"),
        (0, b"3 packets transmitted, 3 received, 0% packet loss", None),
    ],
)
def test_measurement_passes_integer_deadline_and_distinguishes_errors(code, output, reason):
    from types import SimpleNamespace

    def run(args, timeout):
        assert args[args.index("-w") + 1] == "7"
        assert args[args.index("-c") + 1] == "3"
        assert timeout == 8
        return SimpleNamespace(returncode=code, stdout=output)

    runtime = SimpleNamespace(run=run)
    if reason:
        with pytest.raises(probe.ProbeFailure, match=reason):
            probe._measure_path(runtime)
    else:
        assert probe._measure_path(runtime) == (3, 3)
