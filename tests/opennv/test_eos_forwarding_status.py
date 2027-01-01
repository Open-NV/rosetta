"""Compare the documented detail columns. No physical MACsec behavior is inferred."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.cli import main
from opennv_rosetta.eos_forwarding_status import check, read_table

EXAMPLES = Path(__file__).parents[2] / "examples"
CONFIG = (EXAMPLES / "eos-l2-transit.cfg").read_text()
DETAIL = (EXAMPLES / "eos-l2-transit-detail.txt").read_text()


def changed_row(index, value):
    lines = DETAIL.splitlines()
    row = lines[5].split()
    row[index] = value
    lines[5] = " ".join(row)
    return "\n".join(lines)


def test_matching_table_still_needs_hardware_checks():
    result = check(CONFIG, DETAIL)
    assert result["matches"]
    assert result["expected_ports"] == result["observed_ports"] == 2
    assert "physical-frame-forwarding" in result["unverified"]
    assert "macsec-encryption" in result["unverified"]
    assert read_table(DETAIL)["Ethernet3/1"] == (
        "HANDOFF",
        {("macsec", "tagged"), ("isis", "tagged"), ("isis", "untagged"), ("pause", "untagged")},
    )
    assert check(CONFIG, DETAIL.replace("Ethernet", "Et")) == result


@pytest.mark.parametrize(
    "position,value,problem",
    [
        (1, "WRONG", "different-profile"),
        (2, "F", "unexpected-bfd-tagged"),
        (5, "F", "unexpected-e-lmi-untagged"),
        (6, "-", "missing-isis-tagged"),
        (7, "-", "missing-isis-untagged"),
        (10, "F", "unexpected-lldp-tagged"),
        (12, "-", "missing-macsec-tagged"),
        (13, "F", "unexpected-macsec-untagged"),
        (15, "-", "missing-pause-untagged"),
        (17, "F", "unexpected-stp-untagged"),
    ],
)
def test_one_column_changes_the_result(position, value, problem):
    result = check(CONFIG, changed_row(position, value))
    assert not result["matches"] and result["differences"] == {problem: 1}
    assert "WRONG" not in json.dumps(result)


def test_profile_scope_and_omitted_subinterfaces_are_visible():
    result = check(CONFIG, DETAIL.replace("Ethernet4/1.210", "Ethernet4/1"))
    assert result["differences"] == {"missing-port": 1, "unexpected-port": 1}
    assert check(CONFIG, "\n".join(DETAIL.splitlines()[:-1]))["differences"] == {"missing-port": 1}
    assert check(CONFIG, DETAIL.replace("LACP LLDP", "LLDP LACP"))["differences"] == {
        "missing-lldp-tagged": 1,
        "unexpected-lacp-tagged": 1,
    }


@pytest.mark.parametrize(
    "invalid",
    [
        "",
        "Interface Profile T U\nEthernet3/1 HANDOFF F -",
        DETAIL.replace("F: forward", "F: filtered"),
        DETAIL.replace("tagged U: untagged", "untagged U: tagged"),
        DETAIL.replace("MACSEC", "LACP"),
        DETAIL.replace("BFD RFC-7130", "BFD"),
        DETAIL.replace("T U", "U T", 1),
        DETAIL.replace("Ethernet4/1.210", "Et3/1"),
        DETAIL.replace("HANDOFF", "HANDOFF F"),
        DETAIL.replace("F F", "F"),
        changed_row(13, "D"),
        changed_row(12, "?"),
        DETAIL + "\n% truncated",
        DETAIL + "\nend\n",
        DETAIL + "\x1b[K",
        DETAIL + " " * 65537,
    ],
)
def test_ambiguous_headers_rows_or_actions_never_match(invalid):
    with pytest.raises(ConfigError):
        check(CONFIG, invalid)


def test_endpoint_policy_cannot_substitute_for_a_transit_rule():
    with pytest.raises(ConfigError):
        check("mac security\n profile LAB\n  mka key-server priority 32\n", DETAIL)


def test_cli_has_distinct_match_drift_and_invalid_results(tmp_path, monkeypatch, capsys):
    path = tmp_path / "captured.txt"
    monkeypatch.setattr(
        sys,
        "argv",
        ["rosetta", "check-eos-l2-forwarding", str(EXAMPLES / "eos-l2-transit.cfg"), str(path)],
    )
    path.write_text(DETAIL)
    main()
    assert json.loads(capsys.readouterr().out)["matches"]
    for code, raw in [
        (1, changed_row(1, "SENSITIVE")),
        (2, "SENSITIVE"),
        (2, DETAIL + "!" * 65536),
    ]:
        path.write_text(raw)
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == code
        output = capsys.readouterr()
        assert "SENSITIVE" not in output.out + output.err
