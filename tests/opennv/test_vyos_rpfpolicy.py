"""Reproduce the combined global/port measurement protocol offline."""

from __future__ import annotations

import hashlib
import io
import zipfile
from pathlib import Path

import pytest

from lab.vyos.rpfpolicy import bundle, probe, report
from opennv_rosetta import check_device, parse, translate
from opennv_rosetta.vyos_paths import require_valid

MODES = ("global", "override", "swapped", "off")
COUNTS = (("3003", "3003"), ("3303", "3003"), ("3003", "3303"), ("3333", "3333"))
LAB = Path(__file__).resolve().parents[2] / "lab/vyos/rpfpolicy"


def transcript():
    rows = [
        "start " + hashlib.sha256(bundle.archive()).hexdigest(),
        "login",
        "shell",
        "verified",
        "started",
    ]
    for i, (v4, v6) in enumerate(COUNTS):
        rows.extend(
            [f"readback {i} 32,32,32,32,0,0,16,16,64,64", f"udp {i} 4 {v4}", f"udp {i} 6 {v6}"]
        )
    return "\n".join([*rows, "complete", "exit 0", ""])


def test_plan_is_bound_to_immutable_checked_inputs():
    assert probe.MODES == MODES
    with zipfile.ZipFile(io.BytesIO(bundle.archive())) as data:
        assert data.namelist() == ["__main__.py", "transit.py", "fixed.py"]
        for target, file in bundle.MEMBERS:
            assert data.read(target) == file.read_bytes()
    result, files = report.decode(transcript(), 0)
    assert result["status"] == "matched"
    assert len(result["states"]) == len(files) == 4
    for i, mode in enumerate(MODES):
        candidate = (LAB / f"{mode}.set").read_text("ascii")
        assert probe.candidate(mode) == candidate
        assert len(require_valid(candidate).commands) == 10
        model = parse("vyos", candidate)
        assert parse("vyos", translate("vyos", model)) == model
        assert (
            check_device("vyos", candidate, readback=files[f"{i + 1}-{mode}.set"]).comparison
            == "equivalent-model"
        )
        for j, flow in enumerate(result["states"][i]["flows"]):
            assert flow["family"] == ("ipv4", "ipv6")[j]
            assert [t["received"] for t in flow["tests"]] == list(map(int, COUNTS[i][j]))


@pytest.mark.parametrize("index,delta", [(0, 10), (1, 3), (2, 4), (3, 4)])
def test_each_commit_submits_exactly_the_changed_statements(monkeypatch, index, delta):
    calls = []

    def fake_run(cmd, reason, stdin, timeout):
        calls.append((reason, stdin.decode("ascii").splitlines()))
        return (
            "ROSETTA_SET_OK\nROSETTA_COMMITTED"
            if reason == "configure"
            else probe.candidate(MODES[index])
        )

    monkeypatch.setattr(probe.transit, "run", fake_run)
    assert probe.transit.configure(index, modes=probe.MODES, inputs=probe.candidate) == ",".join(
        ["0"] * 10
    )
    assert [x[0] for x in calls] == ["configure", "show"]
    actual = [
        line.removesuffix(" || exit 21")
        for line in calls[0][1]
        if line.startswith("set ") and line.endswith(" || exit 21")
    ]
    before = probe.candidate(MODES[index - 1]).splitlines() if index else []
    assert len(actual) == delta
    assert actual == [
        line for line in probe.candidate(MODES[index]).splitlines() if line not in before
    ]


@pytest.mark.parametrize("i,af", [(i, af) for i in range(4) for af in (4, 6)])
def test_each_family_mismatch_stays_visible(i, af):
    token = f"udp {i} {af} "
    result, files = report.decode(
        transcript().replace(token + COUNTS[i][int(af == 6)], token + "0000"), 0
    )
    assert result["status"] == "mismatch"
    assert len(files) == 4
    assert all(t["received"] == 0 for t in result["states"][i]["flows"][int(af == 6)]["tests"])


@pytest.mark.parametrize("bad", ["", "disable", "strict", "any"])
def test_global_scope_is_checked_even_when_interface_matches(bad):
    lines = probe.candidate("swapped").splitlines()
    lines[6] = lines[6].replace("loose", bad)
    with pytest.raises(probe.transit.Failed):
        probe.encode_readback(lines, "swapped")


def test_wrong_order_boot_exit_and_overlong_values_rejected():
    good = transcript()
    for before, after in [
        ("udp 1 6", "udp 2 4"),
        ("exit 0", "exit 1"),
        ("complete\n", ""),
        ("32,32", "32"),
        ("16,16", "16,128"),
        ("start ", "start 0"),
    ]:
        with pytest.raises(ValueError):
            report.decode(good.replace(before, after), 0)
