"""Require the SONiC ports and the separately managed FRR policy for one RIPv2 agreement."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse
from opennv_rosetta.cli import main
from opennv_rosetta.extranet import check_extranet
from opennv_rosetta.sonic_frr_rip import ROOT as FRR_ROOT

BASE = Path(__file__).resolve().parents[2]
EXAMPLE = BASE / "docs/examples/extranet-sonic"
IOS = BASE / "fixtures/devices/extranet"
AGREEMENT = (EXAMPLE / "agreement.json").read_text()
LEFT = (IOS / "ios.cfg").read_text()
DB = (EXAMPLE / "config_db.json").read_text()
FRR = (EXAMPLE / "frr.conf").read_text()


def compare(frr=FRR, db=DB, **kwargs):
    return check_extranet(AGREEMENT, LEFT, db, right_frr=frr, **kwargs)


@pytest.mark.parametrize("mode", ["split-unified", "split", "unified", "separated"])
@pytest.mark.parametrize("framework", ["true", "false"])
def test_explicit_source_of_routing_file(mode, framework):
    db = json.loads(DB) | json.loads((EXAMPLE / "split-unified.json").read_text())
    metadata = db["DEVICE_METADATA"]["localhost"]
    metadata.update(docker_routing_config_mode=mode, frr_mgmt_framework_config=framework)
    result = compare(db=json.dumps(db))
    if mode in {"unified", "separated"}:
        assert result.issues == ("right-sonic-frr-generated-from-config-db",)
    else:
        assert result.passed_agreement_checks
    metadata["timezone"] = "Etc/UTC"
    assert not compare(db=json.dumps(db)).passed_agreement_checks


def test_separate_inputs_and_ownership():
    assert compare().passed_agreement_checks
    assert compare(None).issues == ("right-sonic-frr-input-required",)
    assert compare(left_frr=FRR).issues == ("left-unexpected-frr-input",)
    assert compare(DB, FRR).issues == ("right-outside-exchange-profile",)
    with pytest.raises(ConfigError):
        parse("sonic", FRR)
    assert not compare(db=json.dumps(json.loads(DB) | {"RIP": {}})).passed_agreement_checks


@pytest.mark.parametrize(
    ("old", "new", "issue"),
    [
        (
            "passive-interface Ethernet4",
            "passive-interface Ethernet0",
            "rip-partner-interface-mismatch",
        ),
        ("passive-interface Ethernet4", "", "rip-partner-interface-mismatch"),
        ("0.0.0.0/0 le 32", "0.0.0.0/0 le 31", "passive-port-policy-mismatch"),
        ("deny 0.0.0.0/0 le 32", "permit 0.0.0.0/0 le 32", "passive-port-policy-mismatch"),
        ("deny 0.0.0.0/0 le 32", "deny 0.0.0.0/0", "passive-port-policy-mismatch"),
        ("198.51.100.0/24", "198.51.100.0/24 le 32", "import-policy-mismatch"),
        ("203.0.113.0/24", "203.0.113.0/24 ge 25", "export-policy-mismatch"),
        ("permit 203.0.113.0/24", "deny 203.0.113.0/24", "export-policy-mismatch"),
        (
            "network Ethernet4",
            "network Ethernet4\n network Ethernet8",
            "rip-network-selection-mismatch",
        ),
        ("timers basic 30 180", "timers basic 30 40", "rip-timeout-too-short"),
        ("version 2", "version 1", "outside-exchange-profile"),
        ("router rip", "router rip\n password PRIVATE", "outside-exchange-profile"),
        ("timers basic 30 180 120", "", "outside-exchange-profile"),
        ("router rip", "router ripng\n network Ethernet0\nrouter rip", "outside-exchange-profile"),
    ],
)
def test_changed_routing_or_passive_policy_cannot_pass(old, new, issue):
    assert FRR.count(old) == 1
    result = compare(FRR.replace(old, new))
    assert not result.passed_agreement_checks and "right-" + issue in result.issues
    assert "PRIVATE" not in str(result)


def test_missing_guard_or_filter_with_more_permits_is_detected():
    missing = "".join(
        line for line in FRR.splitlines(keepends=True) if "RIP-LOCAL-BLOCK" not in line
    )
    assert "right-passive-port-filter-missing" in compare(missing).issues
    for side in ("IN", "OUT"):
        deny = f"ip prefix-list PARTNER-{side} seq 20 deny 0.0.0.0/0 le 32"
        assert compare(FRR.replace("router rip", deny + "\nrouter rip")).passed_agreement_checks
        for widened in (deny.replace("deny", "permit"), deny.replace("seq 20", "seq 1")):
            assert not compare(
                FRR.replace("router rip", widened + "\nrouter rip")
            ).passed_agreement_checks


@pytest.mark.parametrize("tagged", [False, True])
def test_port_state_and_tag_must_match_both_files(tagged):
    suffix = "-tagged" if tagged else ""
    agreement = (EXAMPLE / f"agreement{suffix}.json").read_text()
    db = (EXAMPLE / f"config_db{suffix}.json").read_text()
    frr = (EXAMPLE / f"frr{suffix}.conf").read_text()
    peer = ((IOS / "tagged" if tagged else IOS) / "ios.cfg").read_text()

    def passes(data, policy=frr):
        return check_extranet(agreement, peer, data, right_frr=policy).passed_agreement_checks

    assert passes(db)
    assert not passes(db.replace('"up"', '"down"', 1))
    assert not passes(db.replace("192.0.2.2", "192.0.2.5"))
    assert not passes(db.replace("203.0.113.1/24", "203.0.113.1/25"))
    assert not passes(db, frr.replace("Ethernet0", "Ethernet12"))
    if tagged:
        assert not passes(db.replace(".217", ".218"))
        assert not passes(db, frr.replace(".217", ".218"))
        without_parent = json.loads(db)
        del without_parent["PORT"]["Ethernet0"]
        assert not passes(json.dumps(without_parent))


def test_example_cli_and_distinct_file_round_trip(tmp_path, monkeypatch, capsys):
    def run(*args):
        monkeypatch.setattr(sys, "argv", ["rosetta", *map(str, args)])
        main()
        return capsys.readouterr().out

    model = json.loads(run("parse-sonic-frr-rip", EXAMPLE / "frr.conf"))
    assert set(model) == {FRR_ROOT}
    data = tmp_path / "routing.json"
    data.write_text(json.dumps(model))
    rendered = run("translate-sonic-frr-rip", data)
    assert rendered.strip() == FRR.strip()
    for tagged in (False, True):
        suffix = "-tagged" if tagged else ""
        args = (
            "check-extranet",
            EXAMPLE / f"agreement{suffix}.json",
            (IOS / "tagged" if tagged else IOS) / "ios.cfg",
            EXAMPLE / f"config_db{suffix}.json",
        )
        result = run(*args, "--right-frr", EXAMPLE / f"frr{suffix}.conf")
        assert json.loads(result) == {"passed_agreement_checks": True, "issues": []}
        with pytest.raises(SystemExit) as failure:
            run(*args)
        assert failure.value.code == 1
        assert "right-sonic-frr-input-required" in capsys.readouterr().out
    bad = tmp_path / "PRIVATE"
    bad.write_text("password PRIVATE")
    for op in ("parse-sonic-frr-rip", "translate-sonic-frr-rip"):
        with pytest.raises(SystemExit) as error:
            run(op, bad)
        assert error.value.code == 2
        assert "PRIVATE" not in capsys.readouterr().err
