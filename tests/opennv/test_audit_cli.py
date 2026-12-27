import json
import sys

import pytest

from opennv_rosetta.audit import audit
from opennv_rosetta.cli import main


@pytest.mark.parametrize(
    ("text", "success"),
    [
        ("hostname lab-router", True),
        ("hostname lab-router\nunknown private-value", False),
        ("banner motd #private-value", False),
    ],
)
def test_cli_report_is_redacted_and_has_usable_exit_status(
    monkeypatch, capsys, tmp_path, text, success
):
    file = tmp_path / "input.cfg"
    file.write_text(text)
    monkeypatch.setattr(sys, "argv", ["rosetta", "audit", "ios", str(file)])
    if success:
        main()
    else:
        with pytest.raises(SystemExit) as error:
            main()
        assert error.value.code == 1
    output = capsys.readouterr()
    assert not output.err
    assert json.loads(output.out)["accepted"] == success
    assert "lab-router" not in output.out and "private-value" not in output.out


def test_real_bgp_dependency_across_db_tables():
    text = json.dumps(
        {
            "BGP_GLOBALS": {"default": {"local_asn": "64512"}},
            "BGP_NEIGHBOR": {"default|192.0.2.1": {"asn": "64513"}},
        }
    )
    result = audit("sonic", text)
    assert result.input_round_tripped and not result.accepted
    assert [s.status for s in result.stanzas] == ["accepted", "context-dependent"]
