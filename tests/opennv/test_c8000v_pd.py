"""The PD replay accepts only complete projections for the pinned command plan."""

import subprocess
import sys
from pathlib import Path

import pytest

from lab.c8000v import replay_pd

ROOT = Path(__file__).resolve().parents[2]


def projection(records=None):
    records = records or {}
    return "".join(
        f"{key}|{records.get(key, ('accepted', '1', '1'))[0]}|"
        f"{records.get(key, ('accepted', '1', '1'))[1]}|"
        f"{records.get(key, ('accepted', '1', '1'))[2]}\n"
        for key, _, _ in replay_pd.rows()
    ).encode("ascii")


def test_replay_counts_exact_matches_and_valid_rejections():
    rows = replay_pd.rows()
    records = {
        "source": ("rejected", "0", "0"),
        "second-source": ("error", "0", "0"),
        "ethernet": ("accepted", "1", "0"),
        "automatic-timed": ("accepted", "0", "0"),
    }
    records.update(
        {
            key: ("parent-rejected", "0", "0")
            for key, parent, _ in rows
            if parent == "ipv6 dhcp pool LAB-MANUAL"
        }
    )
    data = projection(records)
    report = replay_pd.replay(data)
    assert report["counts"].get("matched", 0) == sum(
        1
        for key, parent, _ in rows
        if parent != "ipv6 dhcp pool LAB-MANUAL"
        and key not in {"source", "second-source", "ethernet", "automatic-timed"}
    )
    assert report["counts"]["rejected"] == 1
    assert report["counts"]["error"] == 1
    assert report["counts"]["parent-rejected"] == sum(
        parent == "ipv6 dhcp pool LAB-MANUAL" for _, parent, _ in rows
    )
    assert report["counts"]["changed"] == report["counts"]["missing"] == 1
    assert report["by_id"]["source"] == "rejected"
    assert report["by_id"]["ethernet"] == "changed"


@pytest.mark.parametrize(
    "edit",
    [
        lambda data: data[:-1],
        lambda data: data + data,
        lambda data: data.replace(b"source|", b"unknown|", 1),
        lambda data: b"\n".join(data.splitlines()[1:] + data.splitlines()[:1]) + b"\n",
        lambda data: data.replace(b"|accepted|1|1", b"|rejected|1|1", 1),
        lambda data: data.replace(b"|accepted|1|1", b"|accepted|1|2", 1),
        lambda data: data.replace(b"|accepted|1|1", b"|accepted|1|1|extra", 1),
    ],
)
def test_replay_rejects_malformed_or_contradictory_projection(edit):
    with pytest.raises(ValueError):
        replay_pd.replay(edit(projection()))


def test_parent_rejected_requires_a_parent_context():
    data = projection({"source": ("parent-rejected", "0", "0")})
    with pytest.raises(ValueError):
        replay_pd.replay(data)


def test_parent_rejected_is_consistent_for_every_child():
    data = projection({"manual": ("parent-rejected", "0", "0")})
    with pytest.raises(ValueError):
        replay_pd.replay(data)


def test_cli_prints_only_safe_summary_and_accepts_mismatches(tmp_path):
    report = tmp_path / "pd.psv"
    report.write_bytes(projection({"source": ("rejected", "0", "0")}))
    result = subprocess.run(
        [sys.executable, str(ROOT / "lab/c8000v/replay_pd.py"), str(report)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert "rejected" in result.stdout
    assert "ipv6 local pool" not in result.stdout

    report.write_bytes(b"broken\n")
    result = subprocess.run(
        [sys.executable, str(ROOT / "lab/c8000v/replay_pd.py"), str(report)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "Invalid DHCPv6 PD projection" in result.stderr


def test_batch_pairs_small_job_and_reports_mismatches(tmp_path):
    from lab import batch

    jobs, _ = batch.arguments(["--iosxe", "dhcpv6-pd", "--sonic-ospf-paths", "--plan"])
    waves = batch.waves(jobs, 6.5, 2)
    assert len(waves) == 1
    assert {job.profile for job in waves[0]} == {"c8000v", "sonic-ospf-paths"}
    iosxe = next(job for job in jobs if job.profile == "c8000v")
    target = tmp_path / "captures/c8000v-dhcpv6-pd.psv"
    target.parent.mkdir()
    target.write_bytes(
        projection({"manual": ("accepted", "1", "0"), "zero": ("rejected", "0", "0")})
    )
    assert batch.case_counts(iosxe, tmp_path) == {"passed": 22, "failed": 2}


def test_rewrites_are_precomputed_per_binding_and_never_count_as_exact():
    data = projection(
        {
            "explicit": ("accepted", "id-00000007", "id-00000007"),
            "second-association": ("accepted", "omitted", "omitted"),
            "padded": ("accepted", "1", "id-10"),
        }
    )
    assert replay_pd.replay(data)["counts"] == {"matched": 21, "rewritten": 2, "changed": 1}
    for mutation in (b"id-00000008", b"id-00000007 arbitrary text", b"id-12345678"):
        with pytest.raises(ValueError):
            replay_pd.replay(data.replace(b"id-00000007", mutation))
    with pytest.raises(ValueError):
        replay_pd.replay(data, initial=True)


def test_extended_plan_must_be_complete():
    old = b"\n".join(projection().splitlines()[:16]) + b"\n"
    assert replay_pd.replay(old, initial=True)["counts"] == {"matched": 16}
    with pytest.raises(ValueError):
        replay_pd.replay(old)
