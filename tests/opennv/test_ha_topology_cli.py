"""The external inventory must agree with both peers, including simultaneous drift."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import cli

ROOT = Path(__file__).resolve().parents[2] / "docs/examples/redundancy"
EXPECTED = ROOT / "iosxe_sdwan-topology.json"


def invoke(monkeypatch, capsys, inventory, *, platform="iosxe_sdwan", status=0):
    args = ["rosetta", "check-pair", platform]
    args += [str(ROOT / f"{platform}-{peer}.cfg") for peer in ("left", "right")]
    args += ["--topology", str(inventory)]
    monkeypatch.setattr("sys.argv", args)
    if status:
        with pytest.raises(SystemExit) as error:
            cli.main()
        assert error.value.code == status
    else:
        cli.main()
    output = capsys.readouterr()
    for identifier in ("ha-wan-tracker", "GigabitEthernet", "DO-NOT-ECHO"):
        assert identifier not in output.out + output.err
    if status == 2:
        assert not output.out
        return
    result = json.loads(output.out)
    assert result["passed_pair_checks"] is (status == 0)
    assert bool(result["issues"]) is (status == 1)
    assert "controller-deployment-not-tested" in result["reviews"]


def test_separate_inventory_matches_synthetic_pair(monkeypatch, capsys):
    invoke(monkeypatch, capsys, EXPECTED)


@pytest.mark.parametrize(
    "old,new", [("350", "351"), ("ha-wan-tracker", "DO-NOT-ECHO"), ("950", "951")]
)
def test_same_error_both_sides_detected(monkeypatch, capsys, tmp_path, old, new):
    path = tmp_path / "inventory.json"
    path.write_text(EXPECTED.read_text().replace(old, new))
    invoke(monkeypatch, capsys, path, status=1)


@pytest.mark.parametrize(
    "raw", ["null", "[]", "1" * 9000, '{"rii":{},"rii":{}}', '{"DO-NOT-ECHO":']
)
def test_bad_json_cannot_disable_topology_check(monkeypatch, capsys, tmp_path, raw):
    path = tmp_path / "inventory.json"
    path.write_text(raw)
    invoke(monkeypatch, capsys, path, status=2)


def test_iosxr_never_silently_ignores_inventory(monkeypatch, capsys):
    invoke(monkeypatch, capsys, EXPECTED, platform="iosxr", status=2)
