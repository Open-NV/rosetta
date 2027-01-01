"""Sanitized two-pass package observations are independent of requested settings."""

import json
import os
import shutil
import subprocess
from hashlib import sha256
from pathlib import Path

import pytest

from lab import batch
from lab.c8000v import survey_report

ROOT = Path(__file__).parents[2]
READER = ROOT / "lab/c8000v/run-c8000v.exp"
VERSION = (
    "xe-17.18.5|c8000v|autonomous|package-heading|"
    "perpetual:network-essentials:network-advantage|subscription:dna-essentials:dna-advantage"
)


def sample(tmp_path, version=VERSION, usage="usage-heading|no-usage"):
    path = tmp_path / "levels.psv"
    path.write_text(
        "".join(f"{p}|version|{version}\n{p}|summary|{usage}\n" for p in ("first", "second"))
    )
    return path


def test_batch_distinguishes_runner_success_from_an_unknown_package(tmp_path):
    jobs, _ = batch.arguments(["--iosxe", "levels", "--plan"])
    (job,) = jobs
    folder = tmp_path / job.profile
    command, env = batch.prepare(job, folder, tmp_path)
    assert command[-1] == "levels" and job.memory == 6
    assert env["ROSETTA_CACHE_DIR"] == str(folder)
    (folder / "captures").mkdir()
    report = folder / "captures/c8000v-levels.psv"
    sample(tmp_path, version="unrecognized").rename(report)
    assert batch.case_counts(job, folder) == {
        "package_table_observed": False,
        "usage_observed": True,
    }
    sample(tmp_path).replace(report)
    assert batch.case_counts(job, folder)["package_table_observed"]


def test_two_real_boot_outcomes_are_separate_from_the_synthetic_cases():
    base = ROOT / "fixtures/captures/iosxe/c8000v-levels"
    for attempt, status in (("trial-1", "timeout"), ("trial-2", "partial")):
        folder = base / attempt
        provenance = json.loads((folder / "provenance.json").read_bytes())
        assert provenance["outcome"] == status
        assert provenance["release"] == "17.18.5"
        assert provenance["resources"]["network"] == "none"
        assert set(provenance["artifact_sha256"]) == {
            path.name for path in folder.iterdir() if path.name != "provenance.json"
        }
        for name, digest in provenance["artifact_sha256"].items():
            assert sha256((folder / name).read_bytes()).hexdigest() == digest
    assert not (base / "trial-1/levels.psv").exists()
    observed = survey_report.levels(base / "trial-2/levels.psv")
    assert observed == json.loads((base / "trial-2/observations.json").read_bytes())
    assert observed["stable"] == {"version": True, "summary": True}
    assert observed["matched_platform_and_release"] and observed["reported_mode"] == "autonomous"
    assert observed["usage_observations"] == ["no-usage"]
    assert observed["reported_packages"] is None


def test_current_and_next_have_separate_meanings(tmp_path):
    path = sample(tmp_path)
    result = survey_report.levels(path)
    assert result["reported_packages"]["perpetual"] == {
        "current": "network-essentials",
        "next_boot": "network-advantage",
    }
    assert result["usage_observations"] == ["no-usage"]
    with pytest.raises(ValueError):
        survey_report.summary(path)
    with pytest.raises(ValueError):
        survey_report.checkpoint(path)


@pytest.mark.parametrize(
    "version",
    [
        "unrecognized",
        VERSION.replace("c8000v|", ""),
        VERSION.replace("autonomous", "controller-managed|autonomous"),
        VERSION.replace("xe-17.18.5|", ""),
        VERSION.replace("package-heading|", ""),
        VERSION.replace("network-essentials", "unknown"),
        VERSION + "|notice",
        VERSION + "|perpetual:unparsed",
        VERSION + "|diagnostic",
    ],
)
def test_partial_or_ambiguous_tables_cannot_be_filled_from_usage(tmp_path, version):
    path = sample(tmp_path, version, "usage-heading|in-use:network-advantage")
    assert survey_report.levels(path)["reported_packages"] is None


def test_changed_table_and_conflicting_usage_are_independent(tmp_path):
    path = sample(tmp_path, usage="usage-heading|no-usage|in-use:dna-advantage")
    assert survey_report.levels(path)["usage_observations"] is None
    path.write_text(path.read_text().replace("network-essentials", "none", 1))
    report = survey_report.levels(path)
    assert report["stable"] == {"version": False, "summary": True}
    assert report["reported_packages"] is None


@pytest.mark.parametrize(
    "bad",
    ["in-use:PRIVATE", "boot:base", "no-usage\nfirst|version|empty", "no-usage|empty", "x" * 66000],
)
def test_closed_vocabulary_and_exact_query_order(tmp_path, bad):
    with pytest.raises(ValueError):
        survey_report.levels(sample(tmp_path, usage=bad))


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
def test_two_pass_console_drops_unrelated_output_and_only_asks_for_reports(tmp_path):
    peer = tmp_path / "qemu-system-x86_64"
    peer.write_text(r"""#!/bin/sh
printf 'Router>'
read -r query
test "$query" = "enable" || exit 1
printf 'Router#'
read -r query
test "$query" = "terminal length 0" || exit 1
printf 'Router#'
read -r query
test "$query" = "terminal width 200" || exit 1
printf 'Router#'
for pass in 1 2; do
    read -r query
    test "$query" = "show version" || exit 1
    printf 'Cisco IOS XE Software, Version 17.18.05\nCisco C8000V virtual processor\n'
    printf 'Router operating mode: Autonomous\nProcessor board ID PRIVATE123\n'
    printf 'Technology Package License Information:\n'
    printf 'Smart License Perpetual network-essentials network-advantage\n'
    printf 'Smart License Subscription dna-essentials dna-advantage\n'
    printf 'Router#'
    read -r query
    test "$query" = "show license summary" || exit 1
    printf 'License Usage:\nDevice ID PRIVATE123\nNo licenses in use.\nRouter#'
done
read -r query
""")
    peer.chmod(0o700)
    output = tmp_path / "check.psv"
    proc = subprocess.run(
        ["expect", "-f", str(READER), "dummy.qcow2", str(output)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "ROSETTA_C8000V_READBACK": "levels",
            "ROSETTA_C8000V_SETTLE": "0",
        },
        text=True,
        capture_output=True,
        timeout=8,
        check=True,
    )
    assert "PRIVATE123" not in proc.stdout + proc.stderr + output.read_text()
    assert output.read_bytes() == sample(tmp_path).read_bytes()
    assert output.stat().st_mode & 0o077 == 0
