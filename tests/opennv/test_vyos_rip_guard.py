"""Offline checks for the passive-interface receive guard trial."""

from __future__ import annotations

import hashlib
import io
import shlex
import zipfile

import pytest

from lab.vyos.rip import probe as base
from lab.vyos.rip_guard import bundle, probe, report

ROOT = bundle.ROOT


def _route(port: str, *, gateway: str | None = None) -> dict[str, str]:
    row = {"dst": probe.LANS[port][2], "dev": probe.LANS[port][0]}
    if gateway is not None:
        row["gateway"] = gateway
    return row


def test_guard_candidate_is_exactly_thirty_unique_commands():
    candidate = (ROOT / "candidate.set").read_text(encoding="ascii")
    rows = [tuple(shlex.split(line)) for line in candidate.splitlines()]

    assert candidate == probe.CANDIDATE
    assert candidate == base.CANDIDATE + probe.GUARDS
    assert len(rows) == len(probe.EXPECTED) == 30
    assert rows == probe.EXPECTED
    assert len(set(rows)) == 30
    assert all(row[0] == "set" for row in rows)


@pytest.mark.parametrize(
    ("routes_for", "reason"),
    [
        (lambda prefix: [], "import_timeout"),
        (
            lambda prefix: [{"dst": prefix, "dev": "eth2", "gateway": "198.51.100.99"}],
            "wrong_next_hop",
        ),
    ],
)
def test_positive_control_rejects_missing_or_wrong_next_hop(monkeypatch, routes_for, reason):
    monkeypatch.setattr(probe, "announce", lambda metric: None)
    monkeypatch.setattr(probe.time, "sleep", lambda _: None)
    monkeypatch.setattr(base, "routes", routes_for)

    with pytest.raises(base.Failed) as failure:
        probe.positive_control()

    assert failure.value.reason == reason


def test_positive_control_requires_both_routes_then_withdrawal(monkeypatch):
    active: set[str] = set()
    announcements: list[int] = []

    def announce(metric):
        announcements.append(metric)
        active.clear()
        if metric == 1:
            active.update(probe.LANS)

    def routes_for(prefix):
        for port in active:
            if probe.LANS[port][2] == prefix:
                return [_route(port, gateway=probe.LANS[port][1])]
        return []

    monkeypatch.setattr(probe, "announce", announce)
    monkeypatch.setattr(probe.time, "sleep", lambda _: None)
    monkeypatch.setattr(base, "routes", routes_for)

    probe.positive_control()

    assert announcements == [1, 16]
    assert active == set()


def test_guard_check_samples_ingress_twelve_times_and_rejects_late_route(monkeypatch):
    announcements: list[int] = []
    samples = 0

    def selected():
        nonlocal samples
        samples += 1
        # The route arrives in the third sampling window, after earlier checks passed.
        if samples == 8:
            return {"eth4"}
        return set()

    monkeypatch.setattr(probe, "announce", announcements.append)
    monkeypatch.setattr(probe, "selected", selected)
    monkeypatch.setattr(probe.time, "sleep", lambda _: None)

    with pytest.raises(base.Failed) as failure:
        probe.check_guards()

    assert failure.value.reason == "denied_route"
    assert samples == 8
    assert announcements == [1, 1, 1]


def test_guard_check_finishes_all_four_announcements_and_twelve_samples(monkeypatch):
    announcements: list[int] = []
    samples: list[set[str]] = []

    monkeypatch.setattr(probe, "announce", announcements.append)
    monkeypatch.setattr(probe, "selected", lambda: samples.append(set()) or set())
    monkeypatch.setattr(probe.time, "sleep", lambda _: None)

    probe.check_guards()

    assert announcements == [1, 1, 1, 1, 16]
    assert len(samples) == 13  # 12 ingress samples and the post-withdrawal check.


def test_preflight_failure_stops_before_configuration_or_peer_setup(monkeypatch):
    def reject_preflight():
        raise base.Failed("preflight")

    monkeypatch.setattr(base, "preflight", reject_preflight)
    monkeypatch.setattr(
        base,
        "configure_and_readback",
        lambda *_: pytest.fail("configuration ran before preflight passed"),
    )
    monkeypatch.setattr(
        probe,
        "local_peer",
        lambda *_: pytest.fail("peer setup ran before preflight passed"),
    )

    with pytest.raises(base.Failed, match="preflight"):
        probe.probe()


def test_archive_is_deterministic_closed_and_contains_only_expected_code():
    first = bundle.archive()
    second = bundle.archive()

    assert first == second
    with zipfile.ZipFile(io.BytesIO(first)) as archive:
        assert archive.namelist() == [member for member, _ in bundle.MEMBERS]
        for member, path in bundle.MEMBERS:
            info = archive.getinfo(member)
            assert info.external_attr >> 16 == 0o600
            assert archive.read(member) == path.read_bytes()


def _progress(tmp_path, code=0, tail=None):
    packed = bundle.archive()
    digest = hashlib.sha256(packed).hexdigest()
    (tmp_path / "probe.py").write_bytes(packed)
    readback = ",".join("0" for _ in probe.EXPECTED)
    if tail is None:
        tail = f"login\nshell\nverified\nstarted\nreadback {readback}\npass\n"
    (tmp_path / "progress").write_text(f"start {digest}\n{tail}", encoding="ascii")
    return digest, readback


def test_report_recovers_valid_pass_and_failure_evidence(tmp_path):
    _, _ = _progress(tmp_path)

    passed, readback = report.evidence(tmp_path, 0)
    assert passed["status"] == "pass"
    assert passed["schema"] == "opennv-vyos-ripv2-passive-guard/v1"
    assert passed["readback_statements"] == 30
    assert passed["observations"]["guarded_announcements_per_port"] == 4
    assert passed["observations"]["guarded_absence_samples_per_port"] == 12
    assert len(readback.splitlines()) == 30

    digest = hashlib.sha256(bundle.archive()).hexdigest()
    (tmp_path / "progress").write_text(
        f"start {digest}\nlogin\nshell\nverified\nstarted\nfail denied_route\n",
        encoding="ascii",
    )
    failed, no_readback = report.evidence(tmp_path, 1)
    assert failed["status"] == "fail"
    assert failed["reason"] == "denied_route"
    assert failed["observations"] == {}
    assert no_readback is None


@pytest.mark.parametrize(
    ("code", "tail"),
    [
        (0, "login\nshell\nverified\nstarted\npass\n"),
        (0, "login\nshell\nverified\nstarted\nreadback 0\npass\n"),
        (
            0,
            "login\nshell\nverified\nstarted\nreadback "
            + ",".join(["0"] * 30)
            + "\nfail denied_route\n",
        ),
        (1, "login\nstarted\nfail denied_route\n"),
        (1, "login\nshell\nverified\nstarted\nfail not_a_reason\n"),
        (1, "login\nshell\nverified\nstarted\nfail denied_route\npass\n"),
    ],
)
def test_report_rejects_invalid_synthetic_progress(tmp_path, code, tail):
    _progress(tmp_path, code, tail)

    with pytest.raises(ValueError):
        report.evidence(tmp_path, code)


def test_report_rejects_archive_tampering(tmp_path):
    _progress(tmp_path)
    (tmp_path / "probe.py").write_bytes(bundle.archive() + b"tamper")

    with pytest.raises(ValueError, match="archive changed"):
        report.evidence(tmp_path, 0)


def test_report_rejects_candidate_tampering(tmp_path, monkeypatch):
    _progress(tmp_path)
    monkeypatch.setattr(bundle, "ROOT", tmp_path)
    (tmp_path / "candidate.set").write_text("set interfaces ethernet eth0\n", encoding="ascii")

    with pytest.raises(ValueError, match="candidate changed"):
        report.evidence(tmp_path, 0)


def test_rolling_guest_positive_controls_and_guarded_readback():
    import json
    from datetime import datetime

    from lab.vyos.rip.report import ISO, ISO_SHA
    from opennv_rosetta import parse, translate
    from opennv_rosetta.references import check_references

    repo = ROOT.parents[2]
    captured = repo / "fixtures/captures/vyos/rip-guard"
    record = json.loads((captured / "trial.json").read_text())
    assert datetime.fromisoformat(record["observed_utc"]).tzinfo is not None
    assert record["iso"] == {"name": ISO, "sha256": ISO_SHA, "signature_verified": True}
    assert record["container"] == {"cpus": 1, "memory_gib": 3, "network": "none"}
    assert record["archive_sha256"] == hashlib.sha256(bundle.archive()).hexdigest()
    assert (
        record["candidate_sha256"]
        == hashlib.sha256((ROOT / "candidate.set").read_bytes()).hexdigest()
    )
    assert (
        record["status"] == "pass"
        and record["reason"] is None
        and record["last_step"] == "complete"
    )
    assert not any(
        record[key]
        for key in (
            "packet_forwarding_tested",
            "authentication_tested",
            "independent_router_interoperability_tested",
        )
    )
    assert record["observations"] == {
        "accepted_route_via_partner": True,
        "both_passive_routes_selected_before_guard": True,
        "both_passive_routes_withdrawn_before_guard": True,
        "denied_import_absent_in_samples": True,
        "guarded_absence_samples_per_port": 12,
        "guarded_announcements_per_port": 4,
        "namespace_deleted": True,
        "permitted_export_received": True,
        "unexpected_exports_absent_in_observed_updates": True,
        "withdrawn_route_removed": True,
    }
    seen = (captured / "running-readback.set").read_text()
    assert record["readback_statements"] == len(seen.splitlines()) == 30
    assert [tuple(shlex.split(line)) for line in seen.splitlines()] == probe.EXPECTED
    model = parse("vyos", seen)
    assert not check_references(model)
    assert parse("vyos", probe.CANDIDATE) == parse("vyos", translate("vyos", model)) == model
    paired = (repo / "docs/examples/extranet-vyos/vyos.set").read_text()
    assert "timers update '30'" in paired
    assert "timers update '10'" in probe.CANDIDATE
    assert (
        paired.replace("192.0.2.2/30", "192.0.2.1/30").replace(
            "timers update '30'", "timers update '10'"
        )
        == probe.CANDIDATE
    )
