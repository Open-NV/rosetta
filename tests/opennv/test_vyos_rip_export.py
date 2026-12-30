"""Offline safety and evidence checks for the fixed VyOS export behavior lab."""

from __future__ import annotations

import hashlib
import io
import shutil
import subprocess
import sys
import zipfile

import pytest

from lab.vyos.rip import probe as base
from lab.vyos.rip_export import bundle, probe, report


def _masks(expected):
    return ",".join("0" for _ in expected)


def test_fixed_complementary_candidates_and_closed_archive():
    assert (bundle.ROOT / "candidate.set").read_text(encoding="ascii") == probe.CASE24
    assert len(probe.EXPECTED[0]) == len(probe.EXPECTED[1]) == 19
    assert all("203.0.113.0/24" in case and "198.51.100.128/25" in case for case in probe.CASES)
    assert "203.0.113.0/24" in probe.CASE24
    assert "198.51.100.128/25" in probe.CASE25
    assert "rule 20 action deny" in probe.CASE24
    assert "rule 30 action deny" in probe.CASE25
    assert probe.P24 != probe.P25
    packed = bundle.archive()
    with zipfile.ZipFile(io.BytesIO(packed)) as archive:
        assert archive.namelist() == [member for member, _ in bundle.MEMBERS]
        for member, path in bundle.MEMBERS:
            assert archive.getinfo(member).external_attr >> 16 == 0o600
            assert archive.read(member) == path.read_bytes()


def test_route_requires_static_next_hop_on_eth2(monkeypatch):
    monkeypatch.setattr(
        base, "_json", lambda *args: [{"dst": probe.P24, "gateway": probe.GW, "dev": "eth2"}]
    )
    probe._route(probe.P24)
    monkeypatch.setattr(
        base, "_json", lambda *args: [{"dst": probe.P24, "gateway": probe.GW, "dev": "eth0"}]
    )
    with pytest.raises(base.Failed, match="next_hop"):
        probe._route(probe.P24)


def test_report_accepts_complete_digest_bound_behavior_evidence(tmp_path):
    packed = bundle.archive()
    (tmp_path / "probe.py").write_bytes(packed)
    p24, p25 = _masks(probe.EXPECTED[0]), _masks(probe.EXPECTED[1])
    withdrawn_expected = [
        row
        for row in probe.EXPECTED[1]
        if row != tuple("set protocols static route 198.51.100.128/25 next-hop 192.0.2.14".split())
    ]
    progress = "\n".join(
        (
            "start " + hashlib.sha256(packed).hexdigest(),
            "login",
            "shell",
            "verified",
            "started",
            f"readback 24 {p24}",
            "observed 24 2 3 3 0",
            f"readback 25 {p25}",
            "observed 25 2 3 3 0",
            f"readback WITHDRAW {_masks(withdrawn_expected)}",
            "observed WITHDRAWAL 0 3 3 1",
            "pass",
            "",
        )
    )
    (tmp_path / "progress").write_text(progress, encoding="ascii")
    result, readbacks = report.evidence(tmp_path, 0)
    assert result["status"] == "pass"
    assert set(readbacks) == {"24", "25", "WITHDRAW"}
    assert result["observations"]["WITHDRAWAL"]["withdrawal_poison_updates"] == 1


@pytest.mark.parametrize(
    "bad",
    [
        "observed 24 0 3 3 0",
        "observed 24 2 2 3 0",
        "observed WITHDRAWAL 0 3 3 0",
    ],
)
def test_report_rejects_missing_positive_negative_or_poison_control(tmp_path, bad):
    packed = bundle.archive()
    (tmp_path / "probe.py").write_bytes(packed)
    (tmp_path / "progress").write_text(
        f"start {hashlib.sha256(packed).hexdigest()}\nlogin\nshell\nverified\nstarted\n{bad}\n",
        encoding="ascii",
    )
    with pytest.raises(ValueError):
        report.evidence(tmp_path, 0)


@pytest.mark.parametrize(
    "bad",
    [
        "observed 24 2 2 3 0",  # not every observed update passed the deny control
        "observed 24 4 3 3 0",  # positive count cannot exceed valid responses
        "observed 24 2 3 3 1",  # positive cases must not include poison
        "observed WITHDRAWAL 0 3 3 4",  # poison count cannot exceed responses
    ],
)
def test_report_rejects_inconsistent_observation_counters(tmp_path, bad):
    packed = bundle.archive()
    (tmp_path / "probe.py").write_bytes(packed)
    withdrawn = [
        row
        for row in probe.EXPECTED[1]
        if row != tuple("set protocols static route 198.51.100.128/25 next-hop 192.0.2.14".split())
    ]
    stages = [
        f"readback 24 {_masks(probe.EXPECTED[0])}",
        bad if bad.startswith("observed 24") else "observed 24 2 3 3 0",
        f"readback 25 {_masks(probe.EXPECTED[1])}",
        "observed 25 2 3 3 0",
        f"readback WITHDRAW {_masks(withdrawn)}",
        bad if bad.startswith("observed WITHDRAWAL") else "observed WITHDRAWAL 0 3 3 1",
        "pass",
    ]
    (tmp_path / "progress").write_text(
        f"start {hashlib.sha256(packed).hexdigest()}\nlogin\nshell\nverified\nstarted\n"
        + "\n".join(stages)
        + "\n",
        encoding="ascii",
    )
    with pytest.raises(ValueError):
        report.evidence(tmp_path, 0)


def test_drop_in_checks_order_and_bounded_markers():
    source = (bundle.ROOT / "run.tcl").read_text(encoding="ascii")
    assert "ROSETTA_RIP_EXPORT_READBACK_" in source
    assert "ROSETTA_RIP_EXPORT_OBSERVED_" in source
    assert source.count("rip_export_readback ") == 4
    assert source.count("rip_export_observation ") == 4
    assert "ROSETTA_EXIT 0" in source


def test_tcl_drop_in_accepts_only_ordered_synthetic_console(tmp_path):
    expect = shutil.which("expect")
    if not expect:
        pytest.skip("requires Expect for the local text console")
    packed = bundle.archive()
    (tmp_path / "probe.py").write_bytes(packed)
    digest = hashlib.sha256(packed).hexdigest()
    masks24, masks25 = _masks(probe.EXPECTED[0]), _masks(probe.EXPECTED[1])
    withdrawn = [
        row
        for row in probe.EXPECTED[1]
        if row != tuple("set protocols static route 198.51.100.128/25 next-hop 192.0.2.14".split())
    ]
    masks_withdraw = _masks(withdrawn)
    progress = tmp_path / "progress"
    progress.write_text(f"start {digest}\nlogin\nshell\nverified\nstarted\n", encoding="ascii")
    console = tmp_path / "console.py"
    console.write_text(
        "import sys\n"
        "print('ROSETTA_STARTED', flush=True)\n"
        f"print('ROSETTA_RIP_EXPORT_READBACK_24 {masks24}', flush=True)\n"
        "print('ROSETTA_RIP_EXPORT_OBSERVED_24 2 3 3 0', flush=True)\n"
        f"print('ROSETTA_RIP_EXPORT_READBACK_25 {masks25}', flush=True)\n"
        "print('ROSETTA_RIP_EXPORT_OBSERVED_25 2 3 3 0', flush=True)\n"
        f"print('ROSETTA_RIP_EXPORT_READBACK_WITHDRAW {masks_withdraw}', flush=True)\n"
        "print('ROSETTA_RIP_EXPORT_OBSERVED_WITHDRAWAL 0 3 3 1', flush=True)\n"
        "print('ROSETTA_RIP_EXPORT PASS', flush=True)\n"
        "print('ROSETTA_EXIT 0', flush=True)\n",
        encoding="ascii",
    )
    exp = tmp_path / "source.exp"
    exp.write_text(
        "log_user 0\n"
        f"set out [open {{{progress}}} a]\n"
        f"spawn {sys.executable} {{{console}}}\n"
        "expect -re {ROSETTA_STARTED}\n"
        f"source {{{bundle.ROOT / 'run.tcl'}}}\n",
        encoding="ascii",
    )
    completed = subprocess.run([expect, "-f", str(exp)], timeout=10, check=False)
    assert completed.returncode == 0
    result, readbacks = report.evidence(tmp_path, 0)
    assert result["status"] == "pass"
    assert set(readbacks) == {"24", "25", "WITHDRAW"}


def test_tcl_drop_in_preserves_closed_failure_after_stage_24(tmp_path):
    expect = shutil.which("expect")
    if not expect:
        pytest.skip("requires Expect for the local text console")
    packed = bundle.archive()
    (tmp_path / "probe.py").write_bytes(packed)
    digest = hashlib.sha256(packed).hexdigest()
    (tmp_path / "progress").write_text(
        f"start {digest}\nlogin\nshell\nverified\nstarted\n", encoding="ascii"
    )
    console = tmp_path / "console.py"
    console.write_text(
        "print('ROSETTA_STARTED', flush=True)\n"
        f"print('ROSETTA_RIP_EXPORT_READBACK_24 {_masks(probe.EXPECTED[0])}', flush=True)\n"
        "print('ROSETTA_RIP_EXPORT_OBSERVED_24 2 3 3 0', flush=True)\n"
        "print('ROSETTA_RIP_EXPORT FAIL next_hop', flush=True)\n"
        "print('ROSETTA_EXIT 1', flush=True)\n",
        encoding="ascii",
    )
    progress = tmp_path / "progress"
    exp = tmp_path / "failure.exp"
    exp.write_text(
        "log_user 0\n"
        f"set out [open {{{progress}}} a]\n"
        f"spawn {sys.executable} {{{console}}}\n"
        "expect -re {ROSETTA_STARTED}\n"
        f"source {{{bundle.ROOT / 'run.tcl'}}}\n",
        encoding="ascii",
    )
    completed = subprocess.run([expect, "-f", str(exp)], timeout=10, check=False)
    assert completed.returncode == 1
    result, readbacks = report.evidence(tmp_path, 1)
    assert result["reason"] == "next_hop"
    assert set(readbacks) == {"24"}


def test_export_request_is_a_complete_ripv2_full_table_request():
    from lab.vyos.rip import rip_peer
    from lab.vyos.rip_export import export_peer as peer

    class Listener:
        def sendto(self, data, endpoint):
            assert endpoint == ("192.0.2.1", 520)
            assert rip_peer.parse_rip_packet(data) == (1, [])

    peer._request(Listener())


def test_transition_preserves_queued_poison_and_rejects_recovery():
    from lab.vyos.rip import rip_peer
    from lab.vyos.rip_export import export_peer as peer

    class Queue:
        def __init__(self, metrics):
            self.metrics = list(metrics)

        def setblocking(self, flag):
            pass

        def recvfrom(self, size):
            if not self.metrics:
                raise BlockingIOError
            return rip_peer.rip_packet(2, [(peer.P25, self.metrics.pop(0))]), peer.ROUTER

    assert peer._observe(Queue([1, 1, 16]), "withdraw", 0) == (0, 1, 1, 1)
    with pytest.raises(ValueError, match="unexpected_router_export"):
        peer._observe(Queue([1, 16, 1]), "withdraw", 0)


def test_export_build_adds_only_the_private_observer_to_the_shared_recipe():
    from lab.vyos.rip_export import bundle

    recipe = (bundle.ROOT / "Dockerfile").read_bytes()
    step = b"COPY rip_export/run.tcl /lab/rip_export/run.tcl\n"
    assert recipe.count(step) == 1
    assert recipe.replace(step, b"") == (bundle.ROOT.parent / "Dockerfile").read_bytes()
