"""Marker-only CLI checks return no source data, paths or key values."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse
from opennv_rosetta.cli import main
from opennv_rosetta.template_audit import PROFILES, audit_template
from tools.case_review import TEMPLATES

FIXTURES = Path(__file__).parents[2] / "fixtures"


def sample(case):
    if case.endswith("-scheduled"):
        return (FIXTURES / "macsec-templates/nxos-keychain-overlap.cfg").read_text()
    rows = json.loads((FIXTURES / f"research/{PROFILES[case]}.json").read_text())
    return next(r["native"] for r in rows if r["id"] == case)


@pytest.mark.parametrize("case", list(PROFILES))
def test_audit_templates_known_cases(case, monkeypatch, tmp_path, capsys):
    source = sample(case)
    path = tmp_path / "PRIVATE_TEMPLATE"
    path.write_text(source)
    monkeypatch.setattr(sys, "argv", ["rosetta", "audit-macsec-template", case, str(path)])
    main()
    out, err = capsys.readouterr()
    assert not err
    audit = json.loads(out)
    assert audit == audit_template(case, source)
    assert audit["deployment_blocked"] and audit["round_trip"] and audit["review_reasons"]
    assert audit["platform"] == PROFILES[case]
    assert set(audit) == {
        "platform",
        "template_id",
        "round_trip",
        "deployment_blocked",
        "review_reasons",
    }
    assert all(x not in out for x in ("PRIVATE_TEMPLATE", "LAB-", "LAB_", "$", "<LAB", "Ethernet"))
    with pytest.raises(ConfigError):
        parse(PROFILES[case], source)


@pytest.mark.parametrize("case", list(PROFILES))
@pytest.mark.parametrize("mutation", ["secret", "missing", "encoding", "oversized", "unknown-id"])
def test_cli_rejects_bad_input_with_generic_diagnostic(
    case, mutation, monkeypatch, tmp_path, capsys
):
    path = tmp_path / "PRIVATE_TEMPLATE"
    source = sample(case)
    if mutation == "secret":
        if case.startswith("eos-"):
            marker = "${LAB_CAK_128_HEX}" if "-mka-" in case else "${LAB_SAK_128_HEX}"
            assert marker in source
            source = source.replace(marker, "NEVER_PRINT_THIS")
        else:
            assert "<LAB-PSK" in source
            source = source.replace("<LAB-PSK", "NEVER_PRINT_THIS")
    if mutation == "unknown-id":
        case = "NEVER_PRINT_THIS"
    if mutation != "missing":
        path.write_bytes(
            {"encoding": b"\xffNEVER_PRINT_THIS", "oversized": b"x" * 16385}.get(
                mutation, source.encode()
            )
        )
    monkeypatch.setattr(sys, "argv", ["rosetta", "audit-macsec-template", case, str(path)])
    with pytest.raises(SystemExit) as e:
        main()
    assert e.value.code == 2
    out, err = capsys.readouterr()
    assert not out
    assert "Cannot read or validate a placeholder-only MACsec template" in err
    assert all(value not in err for value in ("NEVER_PRINT_THIS", "PRIVATE_TEMPLATE", "Ethernet"))


def test_approved_templates_match_catalog_and_have_additional_eos_inputs():
    assert TEMPLATES == {
        (platform, key) for key, platform in PROFILES.items() if not key.endswith("-scheduled")
    }
    for name, case in [
        ("eos-mka-rekey.cfg", "eos-macsec-mka-profile"),
        ("eos-static-rx.cfg", "eos-macsec-static-sak-xpn"),
    ]:
        assert audit_template(case, (FIXTURES / "macsec-templates" / name).read_text())[
            "deployment_blocked"
        ]
