"""Only verified, complete projections enter a new server archive."""

import json
import shutil
from pathlib import Path

import pytest

from lab.c8000v import replay_servers as r
from opennv_rosetta import ConfigError
from tools import archive_xe_servers as archive

REVISION = "a" * 40


def projection(commands, heading, rows):
    return ("\n".join([r.INPUT, *commands, heading, *rows]) + "\n").encode()


def make(folder, *, final=True, checkpoint=True):
    def put(name, data):
        (folder / f"c8000v-servers-{name}.txt").write_bytes(data)

    put("status", b"complete\n" if final else b"final-incomplete-ethernet-lan\n")
    put("dhcp-baseline", projection(r.BASE_COMMANDS, r.BASE, r.DHCP_LINES))
    put("rpki-status", b"complete\n" if checkpoint else b"readback-mismatch\n")
    if checkpoint:
        put(
            "rpki-checkpoint",
            projection(r.RPKI_CHECKPOINT_COMMANDS, r.RPKI_CHECKPOINT, r.RPKI_LINES),
        )
    if final:
        put("final", projection(r.FINAL_COMMANDS, r.FINAL, r.DHCP_LINES + r.RPKI_LINES))
    (folder / "console.log").write_text("PRIVATE-CANARY\n")


@pytest.mark.parametrize("final", [True, False])
@pytest.mark.parametrize("checkpoint", [True, False])
def test_independent_results_do_not_substitute_for_each_other(tmp_path, final, checkpoint):
    make(tmp_path, final=final, checkpoint=checkpoint)
    files = archive.collect(tmp_path, REVISION)
    assert "console.log" not in files
    assert b"PRIVATE-CANARY" not in b"".join(files.values())
    assert ("rpki-readback.cfg" in files) == checkpoint
    assert ("final-readback.cfg" in files) == final
    meta = json.loads(files["result.json"])
    assert meta["verified_lines"] == {
        "baseline": 10,
        "rpki": 2 if checkpoint else 0,
        "final": 12 if final else 0,
    }
    assert meta["evidence"] == ("readback" if final else "partial-readback")
    assert meta["rpki_checkpoint"] == ("complete" if checkpoint else "readback-mismatch")


@pytest.mark.parametrize(
    "section", ["status", "dhcp-baseline", "rpki-status", "rpki-checkpoint", "final"]
)
@pytest.mark.parametrize("fault", ["extra", "oversized", "symlink", "missing"])
def test_unknown_and_missing_private_data_block_the_archive(tmp_path, section, fault):
    make(tmp_path)
    path = tmp_path / f"c8000v-servers-{section}.txt"
    if fault == "extra":
        path.write_bytes(path.read_bytes() + b"PRIVATE-CANARY\n")
    elif fault == "oversized":
        path.write_bytes(b"x" * 4097)
    elif fault == "symlink":
        dest = path.rename(tmp_path / "other")
        path.symlink_to(dest)
    else:
        path.unlink()
    with pytest.raises(ConfigError):
        archive.collect(tmp_path, REVISION)


@pytest.mark.parametrize(
    "status",
    [
        b"rpki-command-rejected\n",
        b"base-incomplete-target-pool\n",
        b"rpki-checkpoint-readback-timeout\n",
    ],
)
def test_no_later_evidence_under_incompatible_status(tmp_path, status):
    make(tmp_path, final=False)
    (tmp_path / "c8000v-servers-status.txt").write_bytes(status)
    with pytest.raises(ConfigError):
        archive.collect(tmp_path, REVISION)


def test_only_expected_output_filenames_and_no_overwrite(tmp_path, monkeypatch):
    make(tmp_path)
    output = tmp_path / "archive"
    previous = Path("c8000v-trial-13/result.json")
    (output / previous).parent.mkdir(parents=True)
    shutil.copyfile(archive.ARCHIVE / previous, output / previous)
    monkeypatch.setattr(archive, "ARCHIVE", output)

    def git(args, *, check, cwd):
        assert (
            check
            and cwd == archive.ROOT
            and args == ["git", "diff", "--quiet", REVISION, "--", "lab/c8000v"]
        )

    monkeypatch.setattr(archive.subprocess, "run", git)
    dest = archive.archive(tmp_path, 14, REVISION)
    assert dest == output / "c8000v-trial-14"
    assert {p.name for p in dest.iterdir()} == set(archive.collect(tmp_path, REVISION))
    with pytest.raises(FileExistsError):
        archive.archive(tmp_path, 14, REVISION)
    with pytest.raises(ConfigError):
        archive.archive(tmp_path, 15, "--not-a-revision")
    assert not (output / "c8000v-trial-15").exists()
