"""Exercise pair CLI exits and privacy at the file boundary."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta.cli import main

HARDWARE = Path(__file__).parents[2] / "fixtures/hardware"


def _fixture(platform, side):
    kind = "endpoint" if platform == "eos" else "link"
    return next(
        row["native"]
        for row in json.loads((HARDWARE / (platform + ".json")).read_text())
        if row["id"] == f"{platform}-macsec-{kind}-{side}"
    )


@pytest.mark.parametrize("profile", ["iosxe", "nxos", "iosxr", "eos"])
@pytest.mark.parametrize(
    "failure", ["", "missing", "unreadable", "equal-priority", "unknown-input"]
)
def test_macsec_command_exit_and_privacy(profile, failure, monkeypatch, capsys, tmp_path):
    a, b = tmp_path / "PRIVATE_INPUT_A", tmp_path / "PRIVATE_INPUT_B"
    a.write_text(_fixture(profile, "a"))
    if failure == "unknown-input":
        b.write_text("PRIVATE_INPUT_UNKNOWN\n")
    elif failure == "unreadable":
        b.write_bytes(b"\xffPRIVATE_INPUT")
    elif failure != "missing":
        b.write_text(_fixture(profile, "a" if failure == "equal-priority" else "b"))
    monkeypatch.setattr(
        sys, "argv", ["rosetta", "check-macsec-pair", profile, str(a), profile, str(b)]
    )
    if failure:
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == (2 if failure in {"missing", "unreadable"} else 1)
    else:
        main()
    out, err = capsys.readouterr()
    for protected in (
        "PRIVATE_INPUT",
        "Ethernet",
        "GCM-AES",
        "ROSETTA",
        "key chain",
        str(tmp_path),
    ):
        assert protected not in out + err
    if failure in {"missing", "unreadable"}:
        assert not out
    else:
        result = json.loads(out)
        assert set(result) == {"passed_pair_checks", "issues", "reviews"}
        assert result["reviews"]
        assert result["passed_pair_checks"] == (not failure)
        assert bool(result["issues"]) == bool(failure)
