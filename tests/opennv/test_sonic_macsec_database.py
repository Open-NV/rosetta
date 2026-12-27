"""Keep placeholder material and database snapshots inside the disposable VS."""

import json
from pathlib import Path

import pytest

from lab.sonic.macsec import probe, report

ROOT = Path(__file__).parents[2]
PLAN = json.loads(report.PLAN.read_text())


def test_port_and_profile_cases_include_no_key_fields():
    case_inputs = probe.cases()
    assert list(case_inputs) == ["base", "sci", "window", "xpn"]
    for db in case_inputs.values():
        assert db["PORT"] == {"Ethernet0": {"macsec": "LAB_PROFILE"}}
        assert set(db) == {"PORT", "MACSEC_PROFILE"}
        assert not {"primary_cak", "primary_ckn", "fallback_cak", "fallback_ckn"} & set(
            db["MACSEC_PROFILE"]["LAB_PROFILE"]
        )


@pytest.mark.parametrize("case", list(probe.cases()))
@pytest.mark.parametrize(
    "failure",
    [
        None,
        "missing_profile",
        "changed_type",
        "omitted_secret",
        "port_mismatch",
        "additional_field",
    ],
)
def test_database_comparison_refuses_inexact_table_readback(tmp_path, case, failure):
    supplied = probe.cases()[case]
    written = {}

    def execute(*args):
        assert args[0] == "sonic-cfggen"
        if args[1] == "-j":
            path = Path(args[2])
            assert path.parent == tmp_path and path.stat().st_mode & 0o077 == 0
            written.update(json.loads(path.read_text()))
            return b""
        assert args[1:] == ("-d", "--print-data")
        fields = written["MACSEC_PROFILE"]["LAB_PROFILE"]
        assert len(fields["primary_cak"]) == (66 if fields["cipher_suite"].endswith("128") else 130)
        assert len(fields["primary_ckn"]) == 32
        if failure == "missing_profile":
            del written["MACSEC_PROFILE"]
        elif failure == "changed_type":
            fields["priority"] = int(fields["priority"])
        elif failure == "omitted_secret":
            del fields["primary_cak"]
        elif failure == "port_mismatch":
            written["PORT"]["Ethernet0"]["macsec"] = "OTHER"
        elif failure == "additional_field":
            fields["other"] = "EXTRA"
        return json.dumps(written)

    assert probe.compare_case(supplied, execute, tmp_path) == (failure is None)
    assert supplied == probe.cases()[case] and not list(tmp_path.iterdir())


@pytest.mark.parametrize("bitmap", ["", "111", "11110", "11x1", "1 1 1 1", "1111\nother"])
def test_exporter_rejects_any_other_output(bitmap):
    with pytest.raises(ValueError):
        report.report(bitmap, PLAN["artifact_sha256"], PLAN["image_config_id"])


def test_runner_refuses_wrong_image_and_preserves_mismatch():
    with pytest.raises(ValueError):
        report.report("1111", "another", PLAN["image_config_id"])
    db = report.report("0111", PLAN["artifact_sha256"], PLAN["image_config_id"])
    assert [c["exact_match_in_guest"] for c in db["checks"]] == [False, True, True, True]
    assert not db["forwarding_verified"] and not db["credential_validity_verified"]
    assert "primary_" not in json.dumps(db)


def test_host_probe_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("OPENNV_SONIC_DISPOSABLE", raising=False)
    monkeypatch.setattr(probe, "command", lambda *args: pytest.fail("unexpected host execution"))
    with pytest.raises(RuntimeError):
        probe.run()


def test_separate_vs_capture_matches_the_four_public_cases():
    from datetime import datetime, timezone

    saved = json.loads((ROOT / "fixtures/captures/sonic/macsec/metadata.json").read_text())
    assert datetime.fromisoformat(saved.pop("observed_utc")).tzinfo == timezone.utc
    assert saved == report.report("1111", PLAN["artifact_sha256"], PLAN["image_config_id"])
    assert "ROSETTA_SONIC_DISPOSABLE" not in (ROOT / "lab/sonic/run.sh").read_text()
    assert "OPENNV_SONIC_DISPOSABLE=isolated-config-db" in (ROOT / "lab/sonic/run.sh").read_text()
