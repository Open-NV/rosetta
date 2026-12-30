"""Offline controls for the isolated fixed VyOS static RIP runner."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path

import pytest

from lab.vyos.rip import probe as rip_probe
from lab.vyos.rip_static import bundle, preflight, probe, report


def test_fixed_cases_preflight_and_bundle_are_exact():
    preflight.validate()
    with zipfile.ZipFile(io.BytesIO(bundle.archive())) as archive:
        assert archive.namelist() == ["__main__.py", "base_probe.py"]
        assert archive.read("__main__.py").decode() == Path(probe.__file__).read_text()
    fixture = json.loads(preflight.FIXTURE.read_bytes())
    cases = {row["id"]: row for row in fixture}
    assert [cases[key]["id"] for key in preflight.CASE_IDS] == list(preflight.CASE_IDS)
    assert all(cases[key]["source"] == preflight.SOURCE for key in preflight.CASE_IDS)
    assert "route-map 'RIP-STATIC-24'" in probe.CANDIDATE
    assert "route-map 'RIP-STATIC-25'" in probe.CANDIDATE
    assert [len(rows) for rows in probe.CASE_EXPECTED] == [11, 11]


def test_preflight_refuses_fixture_drift(tmp_path, monkeypatch):
    data = json.loads(preflight.FIXTURE.read_bytes())
    selected = [row for row in data if row.get("id") in preflight.CASE_IDS]
    selected[0]["native"] += "set protocols rip redistribute connected\n"
    changed = tmp_path / "vyos.json"
    changed.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(preflight, "FIXTURE", changed)
    with pytest.raises(ValueError, match="case input drift"):
        preflight.validate()


def test_readback_accepts_only_the_fixed_reduced_projection():
    original = (rip_probe.CANDIDATE, rip_probe.EXPECTED, rip_probe.EMPTY_PARENTS)
    try:
        rip_probe.CANDIDATE = probe.CASE_CANDIDATES[0]
        rip_probe.EXPECTED = probe.CASE_EXPECTED[0]
        rip_probe.EMPTY_PARENTS = probe.EMPTY_PARENTS
        masks = []
        for candidate, expected in zip(probe.CASE_CANDIDATES, probe.CASE_EXPECTED, strict=True):
            rip_probe.EXPECTED = expected
            masks.append(rip_probe.encode_readback(candidate, []))
        assert (
            report.base_report.decode_readback(
                masks[0], profile=type("Profile", (), {"EXPECTED": probe.CASE_EXPECTED[0]})
            )
            == probe.CASE_CANDIDATES[0]
        )
        with pytest.raises(rip_probe.Failed):
            rip_probe.encode_readback(
                probe.CASE_CANDIDATES[0] + "set protocols rip redistribute connected\n", []
            )
        with pytest.raises(rip_probe.Failed):
            rip_probe.encode_readback("\n".join(probe.CASE_CANDIDATES[0].splitlines()[:-1]), [])
    finally:
        rip_probe.CANDIDATE, rip_probe.EXPECTED, rip_probe.EMPTY_PARENTS = original


def test_report_requires_digest_bound_complete_readback(tmp_path):
    archive = bundle.archive()
    (tmp_path / "probe.py").write_bytes(archive)
    masks = [",".join("0" for _ in expected) for expected in probe.CASE_EXPECTED]
    digest = hashlib.sha256(archive).hexdigest()
    (tmp_path / "progress").write_text(
        f"start {digest}\nlogin\nshell\nverified\nstarted\nreadback 0 {masks[0]}\nreadback 1 {masks[1]}\npass\n",
        encoding="ascii",
    )
    result, readback = report.evidence(tmp_path, 0)
    assert result["status"] == "pass"
    assert result["readback_statements"] == 22
    assert result["commits_confirmed"] == 2
    assert result["observations"]["route_export_or_neighbor_behavior_tested"] is False
    assert readback == tuple(
        "".join(" ".join(words) + "\n" for words in expected) for expected in probe.CASE_EXPECTED
    )
    (tmp_path / "probe.py").write_bytes(archive + b"\n")
    with pytest.raises(ValueError, match="archive changed"):
        report.evidence(tmp_path, 0)


def test_launchers_keep_the_new_phase_private_and_isolated():
    root = preflight.FIXTURE.parents[2]
    run = root / "lab/vyos/run.sh"
    container = root / "lab/vyos/run-container.sh"
    expect = root / "lab/vyos/macsec/run.exp"
    assert "rip-static)" in run.read_text()
    assert "vyos-rip-static-run" in run.read_text()
    assert "--network" in (root / "lab/vyos/run-container.py").read_text()
    assert "rip-static" in container.read_text()
    assert "rip-static" in expect.read_text()
    assert "--cpus" in (root / "lab/vyos/run-container.py").read_text()
    probe_text = Path(probe.__file__).read_text()
    assert '"delete protocols rip redistribute static"' in probe_text
    assert '"delete policy route-map RIP-STATIC-24"' in probe_text


@pytest.mark.parametrize("failure", [None, "commit", "carryover", "lost-baseline"])
def test_real_probe_commits_read_back_separately(monkeypatch, capsys, failure):
    baseline = "set interfaces ethernet eth4 hw-id '52:54:00:12:34:60'\n"
    initial = rip_probe._all_set_lines(baseline)
    original = rip_probe.CANDIDATE, rip_probe.EXPECTED, rip_probe.EMPTY_PARENTS
    scripts = []

    def fake_run(argv, phase, *, stdin, timeout):
        if phase == "configure":
            scripts.append(stdin.decode("ascii"))
            if len(scripts) == 2 and failure == "commit":
                return "ROSETTA_CONFIGURED"
            return "ROSETTA_CONFIGURED\nROSETTA_COMMITTED"
        assert phase == "readback"
        if len(scripts) == 1:
            return baseline + probe.CASE_CANDIDATES[0]
        result = probe.CASE_CANDIDATES[1]
        if failure == "carryover":
            result += probe.CASE_CANDIDATES[0]
        return result if failure == "lost-baseline" else baseline + result

    monkeypatch.setattr(probe, "preflight", lambda: initial)
    monkeypatch.setattr(rip_probe, "run", fake_run)
    assert probe.main() == int(failure is not None)
    lines = capsys.readouterr().out.splitlines()
    assert len(scripts) == 2
    assert "delete interfaces ethernet eth4 ||" not in scripts[1]
    assert "delete interfaces ethernet eth4 disable || exit 21" in scripts[1]
    assert scripts[1].index("delete protocols rip redistribute static") < scripts[1].index(
        "set protocols rip redistribute static"
    )
    for script, candidate in zip(scripts, probe.CASE_CANDIDATES, strict=True):
        assert script.count("\ncommit || exit 22") == 1
        assert all(command + " || exit 21" in script for command in candidate.splitlines())
    for index, prefix in enumerate((24, 25)):
        readbacks = [
            line.split()[-1]
            for line in lines
            if line.startswith(f"ROSETTA_RIP_STATIC_READBACK_{prefix} ")
        ]
        if index and failure:
            assert not readbacks
            assert lines[-1] == "ROSETTA_RIP_STATIC FAIL " + (
                "commit" if failure == "commit" else "readback"
            )
        else:
            assert len(readbacks) == 1
            assert (
                report.base_report.decode_readback(
                    readbacks[0],
                    profile=type("Profile", (), {"EXPECTED": probe.CASE_EXPECTED[index]}),
                )
                == probe.CASE_CANDIDATES[index]
            )
    assert original == (rip_probe.CANDIDATE, rip_probe.EXPECTED, rip_probe.EMPTY_PARENTS)


def test_serial_progress_and_exit_status(tmp_path):
    """Substitute a local text console for the only spawn, never invoking QEMU."""
    import shutil
    import subprocess
    import sys

    expect = shutil.which("expect")
    if not expect:
        pytest.skip("requires Expect for the serial transcript")
    script = (preflight.FIXTURE.parents[2] / "lab/vyos/macsec/run.exp").read_text()
    assert script.count("spawn ") == 1 and "spawn -noecho {*}$qemu" in script
    simulator = tmp_path / "console.py"
    simulator.write_text(
        r"""
import sys
assert len([arg for arg in sys.argv if arg.startswith("virtio-net-pci,")]) == 6
assert input("login: ") == "vyos"
assert input("Password: ") == "fixture"
input("vyos@lab$ ")
for marker in ("ROOT", "DISK", "READY"):
    print("\nROSETTA_" + marker, flush=True)
    command = input()
assert "ROSETTA_EXIT %s" in command
print("\nROSETTA_STARTED")
for suffix in ("24", "25"):
    print("ROSETTA_RIP_STATIC_READBACK_" + suffix + " " + ",".join(["0"] * 11))
print("ROSETTA_RIP_STATIC PASS")
print("ROSETTA_EXIT 0", flush=True)
""",
        encoding="ascii",
    )
    console = tmp_path / "serial.exp"
    console.write_text(
        script.replace(
            "spawn -noecho {*}$qemu", "spawn -noecho $env(SIM_PYTHON) $env(SIM_FILE) {*}$qemu"
        ).replace("set send_slow {12 0.04}", "set send_slow {1024 0.001}"),
        encoding="ascii",
    )
    archive = bundle.archive()
    (tmp_path / "probe.py").write_bytes(archive)
    (tmp_path / "vyos-password").write_text("fixture\n")
    subprocess.run(
        [
            expect,
            "-f",
            str(console),
            "none",
            str(tmp_path),
            "none",
            str(len(archive)),
            hashlib.sha256(archive).hexdigest(),
            "rip-static",
        ],
        env={"SIM_PYTHON": sys.executable, "SIM_FILE": str(simulator)},
        timeout=10,
        check=True,
    )
    result, readbacks = report.evidence(tmp_path, 0)
    assert len(readbacks) == result["commits_confirmed"] == 2
    assert result["status"] == "pass"


@pytest.mark.parametrize("index", [0, 1])
def test_parent_omission_is_explicit_and_requires_both_children(index, monkeypatch):
    monkeypatch.setattr(rip_probe, "EXPECTED", probe.CASE_EXPECTED[index])
    lines = probe.CASE_CANDIDATES[index].splitlines()
    lines.pop(2)
    expected = "\n".join(lines) + "\n"
    masks = probe._project(expected, [], rip_probe.encode_readback)
    assert masks.split(",")[2] == "-"
    assert report._decode(index, masks) == expected
    for offset in range(len(lines)):
        incomplete = "\n".join(lines[:offset] + lines[offset + 1 :]) + "\n"
        with pytest.raises(rip_probe.Failed):
            probe._project(incomplete, [], rip_probe.encode_readback)
    with pytest.raises(ValueError):
        report._decode(index, masks.replace(",-,", ",-,-,"))
    with pytest.raises(ValueError):
        report._decode(index, masks.replace(",-,", ",0,").replace(",0,", ",-,", 1))
