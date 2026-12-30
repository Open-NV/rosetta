"""Replay the four public MACsec snapshots from the single rolling VyOS guest."""

import json
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

import pytest

from lab.vyos.macsec_policy import probe, report
from opennv_rosetta import ROOT, check_device, merge, parse, translate
from opennv_rosetta.vyos_paths import require_valid

REPO = Path(__file__).resolve().parents[2]
TRIAL = REPO / "fixtures/captures/vyos/macsec-policy/trial-1"
CANDIDATE = REPO / "fixtures/captures/vyos/macsec/candidate.set"
INFO = json.loads((TRIAL / "provenance.json").read_bytes())


def native(stage):
    return (TRIAL / f"{stage}.set").read_text("ascii")


def test_complete_trial_has_only_approved_public_settings():
    assert INFO["runner_revision"] == "2c618c3b800abe2995884e07898ca84f927f8a2c"
    assert (
        INFO["probe_sha256"] == "67a83531c70e04d1dd44f5c92b6d60cb2db6797b5b3fea183173693b995cc79e"
    )
    assert INFO["owned_container_removed"]
    assert not any(INFO[key] for key in ("peer_tested", "forwarding_tested", "persistence_tested"))
    assert REPO / INFO["candidate"] == CANDIDATE
    assert INFO["candidate_sha256"] == sha256(CANDIDATE.read_bytes()).hexdigest()
    progress = (TRIAL / "progress.txt").read_text("ascii")
    observed, files = report.decode(progress, INFO["exit_code"])
    assert observed["status"] == "matched"
    assert observed.items() <= INFO.items()
    assert set(files) == {"initial.set", "priority.set", "extended.set", "restored.set"}
    assert set(INFO["artifact_sha256"]) == set(files) | {"progress.txt", "changes.json"}
    assert {p.name for p in TRIAL.iterdir()} == set(INFO["artifact_sha256"]) | {"provenance.json"}
    for name, digest in INFO["artifact_sha256"].items():
        raw = (TRIAL / name).read_bytes()
        assert sha256(raw).hexdigest() == digest
        if name in files:
            assert raw == files[name].encode("ascii")
    changes = json.loads((TRIAL / "changes.json").read_bytes())
    assert changes == {stage: list(lines) for stage, lines in probe.CHANGES.items()}
    assert len(changes["restored"]) == 5
    assert sum(line.startswith("delete ") for line in changes["restored"]) == 4


@pytest.mark.parametrize("stage", ["initial", "priority", "extended", "restored"])
def test_nonsecret_command_round_trip_even_after_normalization(stage):
    source = "\n".join(probe.FIELDS[i] for i in probe.STAGES[stage]) + "\n"
    actual = native(stage)
    model = parse("vyos", actual)
    assert model == parse("vyos", source)
    rendered = translate("vyos", model)
    assert require_valid(rendered).valid
    assert parse("vyos", rendered) == model
    result = check_device("vyos", source, readback=actual)
    assert result.comparison == "equivalent-model"
    assert {item.code for item in result.candidate.unresolved} == {"macsec-source-interface"}
    assert not result.passed_offline_checks


def test_edit_preserves_unrelated_settings_and_restore_removes_only_additions():
    original = parse("vyos", CANDIDATE.read_text())
    assert original == parse("vyos", native("initial"))
    expected = deepcopy(original)
    port = expected[ROOT]["interfaces"]["interface"][0]["config"]
    assert port["name"] == "macsec0"
    assert port["vyos-macsec"] == {
        "source-interface": "eth0",
        "cipher": "gcm-aes-128",
        "encrypt": True,
        "mka-priority": 10,
    }
    port["vyos-macsec"]["mka-priority"] = 20
    priority = parse("vyos", native("priority"))
    patch = parse(
        "vyos",
        "set interfaces macsec macsec0 source-interface eth0\nset interfaces macsec macsec0 security mka priority 20\n",
    )
    assert merge(patch, original) == priority == expected
    port["address"] = ["192.0.2.1/30", "2001:db8:20::1/64"]
    port.update(description="LAB-WAN", mtu=1400)
    port["vyos-macsec"]["replay-window"] = 64
    assert parse("vyos", native("extended")) == expected
    assert native("restored") == native("initial")
    assert parse("vyos", native("restored")) == original


def test_missing_restoration_or_wrong_priority_never_counts_as_success():
    progress = (TRIAL / "progress.txt").read_text("ascii")
    assert "read priority" in progress and "5:128" in progress
    for altered in (
        progress.split("commit restored")[0] + "complete\nexit 0\n",
        progress.replace("5:128", "4:128", 1),
        progress.replace("9:64,", ""),
        progress.replace("login\n", "login\nlogin\n"),
    ):
        assert altered != progress
        with pytest.raises(ValueError):
            report.decode(altered, 0)
