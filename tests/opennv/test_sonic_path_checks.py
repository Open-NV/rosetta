"""Check pinned SONiC diagnostics and reject unrelated or partial output."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from lab.sonic.path_checks import guest, run

ROOT = Path(__file__).resolve().parents[2]


def test_inputs_match_saved_operational_examples():
    args = run.inputs()
    assert args[:2] == ["-I", "-c"] and args[2] == run.WORKER.read_text()
    commands = {
        c["native"] for c in json.loads((ROOT / "fixtures/operations/sonic.json").read_bytes())
    }
    assert {" ".join(guest.PING), " ".join(guest.TRACE)} <= commands


def test_closed_results():
    assert run.check(run.EXPECTED) == "matched"
    for field in run.EXPECTED:
        result = run.EXPECTED.copy()
        result[field] = "unavailable"
        assert run.check(result) == "partial"
        result[field] = "PRIVATE-CANARY"
        with pytest.raises(ValueError):
            run.check(result)
        del result[field]
        with pytest.raises(ValueError):
            run.check(result)


@pytest.mark.parametrize(
    ("output", "kind", "code", "outcome"),
    [
        ("3 packets transmitted, 3 received, 0% packet loss", "ping", 0, "replies-3"),
        ("3 packets transmitted, 1 received, 66% packet loss", "ping", 0, "unconfirmed"),
        (" 1  192.0.2.1  0.035 ms  0.042 ms  0.032 ms", "trace", 0, "one-hop"),
        (" 1  192.0.2.10  1.0 ms", "trace", 0, "unconfirmed"),
        (" 1  192.0.2.1  1.0 ms !H", "trace", 0, "unconfirmed"),
        (" 1  * * *", "trace", 0, "unconfirmed"),
        ("ping: local error: message too long, mtu=1500", "oversize", 1, "local-mtu-limit"),
        ("ping: local error: message too long, mtu=1400", "oversize", 1, "unconfirmed"),
        ("ping: local error: message too long, mtu: 1500", "oversize", 1, "local-mtu-limit"),
        ("ping: local error: message too long, mtu: 15001", "oversize", 1, "unconfirmed"),
        ("remote error: message too long, mtu=1500", "oversize", 1, "unconfirmed"),
        ("Permission denied", "oversize", 1, "unconfirmed"),
    ],
)
def test_result_parser(monkeypatch, output, kind, code, outcome):
    monkeypatch.setattr(
        guest, "execute", lambda args: SimpleNamespace(stdout=output, returncode=code)
    )
    assert guest.evaluate(guest.TRACE if kind == "trace" else guest.PING, kind, 1500) == outcome


def test_only_disabled_kernel_tunnels_may_coexist_with_loopback():
    lo = {"ifname": "lo", "flags": ["UP"]}
    guest.check_links([lo])
    guest.check_links([lo, {"ifname": "gre0", "flags": []}])
    for dev, flags in (("gre0", ["UP"]), ("eth0", []), ("eth0", ["UP"])):
        with pytest.raises(RuntimeError, match="isolation"):
            guest.check_links([lo, {"ifname": dev, "flags": flags}])
    with pytest.raises(RuntimeError, match="isolation"):
        guest.check_links([])


def test_recorded_trials_keep_missing_program_and_tool_results_separate():
    base = ROOT / "fixtures/captures/sonic/path-checks"
    early, latest = (
        json.loads((base / trial / "provenance.json").read_bytes())
        for trial in ("trial-1", "trial-2")
    )
    for data in (early, latest):
        assert data["image_config_id"] == run.IMAGE
        assert data["status"] == "partial" and data["host_exit_code"] == 1
        assert data["network"] == "none" and data["owned_container_removed"]
        assert not data["config_db_applied"] and not data["transit_forwarding_tested"]
    expected = dict(run.EXPECTED, trace4="unavailable", trace6="unavailable")
    assert latest["guest_sha256"] == run.WORKER_SHA
    assert run.check(latest["observations"]) == "partial"
    assert latest["observations"] == expected
    assert expected.pop("traceroute6") == "one-hop"
    expected.update({"ipv6-1500-1453": "unconfirmed", "ipv6-1400-1353": "unconfirmed"})
    assert early["observations"] == expected
