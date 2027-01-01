"""Verify the checked-in commands, isolated guest observations and reset path."""

import io
import zipfile
from pathlib import Path

import pytest

from lab.vyos.ospfpaths import bundle, probe, report
from opennv_rosetta.vyos_paths import require_valid

BASE = Path(bundle.__file__).parent


def transcript():
    return (
        "\n".join(
            [
                f"start {report.digest()}",
                "login",
                "shell",
                "verified",
                "started",
                *(f"OSPF_PATHS stage={n} configured={n} frr={n}" for n in probe.STAGES),
                "OSPF_PATHS stage=implicit configured=absent frr=absent",
                "OSPF_PATHS stage=restored configured=baseline frr=not-queried",
                "done",
                "exit 0",
            ]
        )
        + "\n"
    )


def test_archive_contains_only_the_checked_code_and_expected_commands():
    assert bundle.archive() == bundle.archive()
    with zipfile.ZipFile(io.BytesIO(bundle.archive())) as data:
        assert set(data.namelist()) == {"fixed.py", "__main__.py"}
        for name, src in bundle.FILES.items():
            assert data.read(name) == src.read_bytes()
    for stage in report.STAGES:
        text = (BASE / f"{stage}.set").read_text()
        require_valid(text)
        expected = [] if stage == "restored" else [probe.PROCESS]
        if stage.isnumeric():
            expected.append(probe.PATHS + " " + stage)
        assert [line for line in text.splitlines() if line.startswith("set ")] == expected


def test_exercise_replaces_each_leaf_and_checks_rollback(monkeypatch, capsys):
    initial = [("set", "system", "host-name", "lab")]
    actions = []
    snapshots = iter(
        [initial + probe.fixed.rows((BASE / f"{s}.set").read_text()) for s in report.STAGES]
    )
    values = iter(["2", "1", "4", "64", "absent"])
    monkeypatch.setattr(probe.fixed, "verify_preflight", lambda paired: initial)
    monkeypatch.setattr(probe, "apply", lambda commands: actions.append(commands))
    monkeypatch.setattr(probe.fixed, "read_config", lambda: next(snapshots))
    monkeypatch.setattr(probe, "frr_maximum_paths", lambda: next(values))
    monkeypatch.setattr(probe.time, "sleep", lambda _: None)
    probe.run()
    assert actions[0] == [probe.PROCESS, probe.PATHS + " 2"]
    assert actions[1:4] == [[probe.PATHS + f" {v}"] for v in (1, 4, 64)]
    assert actions[4:] == [["delete protocols ospf maximum-paths"], ["delete protocols ospf"]]
    assert capsys.readouterr().out.splitlines() == transcript().splitlines()[5:-2]


def test_decoder_separates_database_and_daemon_and_never_assumes_implicit_defaults():
    assert report.counts(report.decode(transcript(), 0)) == (6, 6)
    drift = (
        transcript()
        .replace("frr=64", "frr=absent")
        .replace("configured=baseline", "configured=empty-parent")
    )
    assert report.counts(report.decode(drift, 0)) == (4, 6)
    with pytest.raises(ValueError):
        report.decode(transcript().replace("done", "private text\ndone"), 0)
    with pytest.raises(ValueError):
        report.decode(transcript().replace("stage=1 ", "stage=2 "), 0)
    failed = report.decode(
        transcript().partition("OSPF_PATHS")[0] + "OSPF_PATHS_FAILED commit\n", 1
    )
    assert failed["error"] == "commit"
    with pytest.raises(ValueError):
        report.counts(failed)


@pytest.mark.parametrize(
    "extra,observed",
    [
        ("", "absent"),
        (" maximum-paths 2\n", "2"),
        (" maximum-paths 2\n maximum-paths 4\n", "other"),
    ],
)
def test_frr_match_is_scoped_to_ospf(monkeypatch, extra, observed):
    raw = (
        "router ospf\n ospf router-id 192.0.2.27\n"
        + extra
        + "!\nrouter bgp 64512\n maximum-paths 12\n"
    )
    monkeypatch.setattr(probe.fixed, "run", lambda *args, **kwargs: raw)
    assert probe.frr_maximum_paths() == observed
