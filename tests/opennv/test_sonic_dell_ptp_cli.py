"""Independent expected PTP models for the Dell Enterprise SONiC examples."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, cli, parse
from opennv_rosetta import sonic_dell_ptp as ptp

FIXTURE = Path(__file__).parents[2] / "fixtures/distribution/sonic-dell.json"


@pytest.mark.parametrize(
    "row",
    [r for r in json.loads(FIXTURE.read_text()) if r["feature"] == "PTP and SyncE"],
    ids=lambda r: r["id"],
)
def test_ptp_expected_model_and_cli_round_trip(row, tmp_path, monkeypatch, capsys):
    with pytest.raises(ConfigError):
        parse("sonic", row["native"])
    assert ptp.parse(row["native"]) == row["expected"]
    source = tmp_path / "clock.cfg"
    source.write_text(row["native"])
    monkeypatch.setattr(sys, "argv", ["rosetta", "parse-dell-ptp", str(source)])
    cli.main()
    result = capsys.readouterr()
    assert not result.err and json.loads(result.out) == row["expected"]
    source.write_text(result.out)
    monkeypatch.setattr(sys, "argv", ["rosetta", "translate-dell-ptp", str(source)])
    cli.main()
    output = capsys.readouterr()
    assert not output.err
    assert output.out.rstrip("\n") == row["native"]
    assert ptp.parse(output.out) == row["expected"]


@pytest.mark.parametrize("action", ["parse-dell-ptp", "translate-dell-ptp"])
@pytest.mark.parametrize(
    "bad", [b"PRIVATE-TOKEN", b"\xffPRIVATE-TOKEN", b"PRIVATE-TOKEN" + b"x" * 65536]
)
def test_ptp_cli_errors_are_bounded(action, bad, tmp_path, monkeypatch, capsys):
    path = tmp_path / "bad.cfg"
    path.write_bytes(bad)
    monkeypatch.setattr(sys, "argv", ["rosetta", action, str(path)])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2
    result = capsys.readouterr()
    assert not result.out and "PRIVATE-TOKEN" not in result.err
