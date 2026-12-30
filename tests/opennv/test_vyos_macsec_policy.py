"""Validate the guest, host and ordered capture contract without launching a router."""

import hashlib
import io
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from lab.vyos.macsec_policy import bundle, probe, report
from opennv_rosetta import parse, translate

ROOT = Path(__file__).resolve().parents[2]
START = f"start {hashlib.sha256(bundle.archive()).hexdigest()}\nlogin\nshell\nverified\nstarted\n"


def test_guest_sources_and_input_are_pinned_to_the_existing_trial():
    assert bundle.archive() == bundle.archive()
    with zipfile.ZipFile(io.BytesIO(bundle.archive())) as z:
        assert set(z.namelist()) == set(bundle.MEMBERS)
        for name, path in bundle.MEMBERS.items():
            assert z.read(name) == path.read_bytes()
    rows = (ROOT / "fixtures/captures/vyos/macsec/candidate.set").read_text().splitlines()
    assert rows == list(probe.FIELDS[:5])


def native(stage):
    lines = []
    for index in reversed(probe.STAGES[stage]):
        line = probe.FIELDS[index]
        if not line.endswith(" encrypt"):
            before, last = line.rsplit(" ", 1)
            line = f"{before} '{last}'"
        lines.append(line)
    return "\n".join(lines) + "\n"


class Guest:
    def __init__(self, failure=None):
        self.failure = failure
        self.edits = 0

    def run(self, args, *, input_data, timeout):
        assert args == probe.LAUNCH
        assert b"unset HISTFILE" in input_data
        if b"run show configuration commands" in input_data:
            value = "set system host-name 'lab'\n"
            if self.edits:
                stage = list(probe.STAGES)[self.edits - 1]
                value += native(stage)
                for label in ("cak", "ckn"):
                    value += probe.PREFIX + f"security mka {label} 'PRIVATE-CANARY'\n"
                if self.failure == "read" and self.edits == 2:
                    value = value.replace("priority '20'", "priority '10'")
            return SimpleNamespace(returncode=0, stdout=value.encode())
        self.edits += 1
        if self.edits == 1:
            assert b"security mka cak" in input_data and b"security mka ckn" in input_data
            return SimpleNamespace(
                returncode=0, stdout=b"ROSETTA_INTERNAL_SETUP_OK\nROSETTA_INTERNAL_COMMIT_OK\n"
            )
        if self.failure == "commit":
            return SimpleNamespace(returncode=1, stdout=b"PRIVATE-CANARY")
        for command in probe.CHANGES[list(probe.STAGES)[self.edits - 1]]:
            assert command.encode() + b" || exit 21" in input_data
        return SimpleNamespace(returncode=0, stdout=b"COMMIT_COMPLETE\n")


@pytest.mark.parametrize("failure", [None, "read", "commit"])
def test_only_public_exact_commands_leave_guest(monkeypatch, capsys, failure):
    guest = Guest(failure)
    monkeypatch.setattr(probe.recovery, "_verify_preflight", lambda runtime: None)
    monkeypatch.setattr(probe.base_probe, "GuestRuntime", lambda: guest)
    code = probe.main()
    stdout, stderr = capsys.readouterr()
    assert not stderr and "PRIVATE-CANARY" not in stdout
    assert code == int(bool(failure))
    markers = stdout.strip().splitlines()
    assert markers.pop(0) == "ROSETTA_STARTED"
    progress = (
        START
        + "".join(row.removeprefix("MAC_POLICY ") + "\n" for row in markers)
        + f"exit {code}\n"
    )
    info, files = report.decode(progress, code)
    if failure:
        assert info["reason"] == failure
        assert info["stopped_at"] == "priority"
        assert files == {"initial.set": native("initial")}
        with pytest.raises(ValueError):
            report.decode(progress, 0)
        return
    assert info["status"] == "matched"
    assert files == {stage + ".set": native(stage) for stage in probe.STAGES}
    for text in files.values():
        doc = parse("vyos", text)
        assert parse("vyos", translate("vyos", doc)) == doc
    for invalid in [
        progress.replace("commit priority", "commit extended"),
        progress.replace("exit 0", "exit 1"),
        progress.replace("complete\n", ""),
        progress.replace("commit initial\n", ""),
        progress.replace("read restored", "read initial"),
        progress.replace("start ", "start 0"),
        progress + "extra\n",
    ]:
        with pytest.raises(ValueError):
            report.decode(invalid, 0)


@pytest.mark.parametrize(
    "raw", ["2:0,2:0", "1:256", "1:02", "9:999", "10:0", "1:0,", "3:0\n", "SECRET"]
)
def test_reject_forged_or_noncanonical_selectors(raw):
    with pytest.raises(ValueError):
        report.reconstruct(raw)


@pytest.mark.parametrize(
    "tail",
    [
        "security mka priority 255",
        "security static key PRIVATE-CANARY",
        "address 'PRIVATE-CANARY",
        "security cipher unknown",
    ],
)
def test_unexpected_policy_fails_without_transcribing_input(tail):
    with pytest.raises(ValueError) as exc:
        probe.select([probe.PREFIX + tail])
    assert "PRIVATE-CANARY" not in str(exc.value)
