import json
from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.vyos_paths import require_valid, validate

ROOT = Path(__file__).parents[2]
FIXTURES = ROOT / "fixtures" / "research" / "vyos.json"


def test_all_vyos_research_commands_match_pinned_paths():
    rows = json.loads(FIXTURES.read_text())
    for row in rows:
        result = validate(row["native"])
        assert result.valid, (row["id"], [(item.index, item.code) for item in result.errors])
        assert len(result.commands) == len(
            [line for line in row["native"].splitlines() if line.startswith("set ")]
        )


def test_path_grammar_accepts_keys_quoted_values_flags_and_multi_values():
    result = require_valid(
        "set interfaces ethernet eth0 address 192.0.2.1/24\n"
        "set interfaces ethernet eth0 description 'edge link for lab'\n"
        "set interfaces bridge br0 member interface eth1 allowed-vlan 20\n"
        "set interfaces ethernet eth0 disable\n"
    )
    assert result.valid
    assert [item.operation for item in result.commands] == ["set"] * 4


def test_delete_accepts_leaf_and_keyed_subtree_paths():
    result = require_valid(
        "delete interfaces ethernet eth0 address 192.0.2.1/24\ndelete policy route LAB rule 10\n"
    )
    assert result.valid


def test_reports_unknown_path_without_echoing_input():
    secretish = "set system definitely-not-a-real-node private-value"
    result = validate(secretish)
    assert not result.valid
    assert result.errors[0].code == "unknown_path"
    assert secretish not in repr(result.errors)
    with pytest.raises(ConfigError, match="Invalid VyOS command 1: unknown_path"):
        require_valid(secretish)


@pytest.mark.parametrize(
    ("command", "code"),
    [
        ("set interfaces ethernet eth0 address", "missing_value"),
        ("set interfaces ethernet eth0 disable true", "unexpected_value"),
        ("set interfaces ethernet eth0 address 192.0.2.1/24 extra", "unexpected_value"),
    ],
)
def test_reports_arity_and_path_errors(command, code):
    result = validate(command)
    assert not result.valid
    assert result.errors[0].code == code


def test_malformed_command_has_safe_error():
    with pytest.raises(ConfigError, match="Invalid VyOS command text"):
        validate("set system host-name 'unfinished")
    with pytest.raises(ConfigError, match="Invalid VyOS command text"):
        validate("set")


def test_path_model_records_pinned_source_provenance():
    model = json.loads((ROOT / "opennv_rosetta" / "yang" / "vyos-paths.json").read_text())
    assert model["provenance"]["model"] == "vyos/vyos-1x"
    assert model["provenance"]["revision"] == "879ddc3b32f6bc39e50c897b29afe77f919a80dd"
    assert model["provenance"]["index_row_count"] == 9489
