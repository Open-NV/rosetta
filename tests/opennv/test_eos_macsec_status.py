"""Command acceptance, license indication and protected ports are separate observations."""

import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

from lab import batch
from lab.eos.macsec import licensing, status
from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.cli import main
from opennv_rosetta.eos_macsec_status import check, parse_status
from opennv_rosetta.macsec_pair import check_macsec_pair
from opennv_rosetta.openconfig import to_openconfig
from tools.replay_snippets import replay, select

BASE = Path(__file__).resolve().parents[2]
CAP = BASE / "fixtures/captures/eos/licensing"
EXAMPLES = BASE / "fixtures/supplements/eos-license"
PAIR = (EXAMPLES / "pair.cfg").read_text()
GOOD = (EXAMPLES / "ready.txt").read_text()
IDLE = (EXAMPLES / "inactive.txt").read_text()


def test_sources_and_batch_reports(tmp_path):
    meta = json.loads((CAP / "provenance.json").read_bytes())
    assert meta["archive_sha512"] in (BASE / "lab/eos/run.sh").read_text()
    assert meta["network"] == "none"
    assert [trial["batch_exit"] for trial in meta["trials"]] == [1, 1, 0]
    for trial, (passed, total) in zip(meta["trials"], [(8, 11), (5, 6), (6, 6)], strict=True):
        raw = (CAP / trial["file"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == trial["sha256"]
        assert datetime.fromisoformat(trial["started_utc"]) < datetime.fromisoformat(
            trial["finished_utc"]
        )
        assert len(trial["runner_revision"]) == 40 and trial["runner_sha256"]
        mode = "license-help" if trial["file"] == "help.json" else "macsec-status"
        (job,), opts = batch.arguments(["--eos", mode, "--plan"])
        assert opts.plan
        target = tmp_path / "captures" / mode
        target.mkdir(parents=True, exist_ok=True)
        (target / "observations.json").write_bytes(raw)
        assert batch.case_counts(job, tmp_path) == {"passed": passed, "failed": total - passed}


def test_no_license_mutation_in_switch_help_and_no_sensitive_output():
    result = json.loads((CAP / "help.json").read_bytes())
    assert licensing.counts(result) == (8, 11)
    assert result["before"] is False and result["after"] == [False, False]
    assert result["entropy_command"] == "diagnostic"
    for mode in ("exec", "global"):
        assert result["help"][mode]["license"] == [["import", "update"]] * 2
    assert result["help"]["global"]["license import"] == [[], []]
    assert licensing.project("  files   local files\n  privateValue  text\nserial: example") == [
        "files"
    ]
    assert licensing.project("% Incomplete command") == ["diagnostic"]
    assert not licensing.entropy_state("interface Ethernet2\n entropy source hardware\n")
    assert licensing.entropy_state("management security\n entropy source hardware\n!")
    with pytest.raises(ValueError):
        licensing.options(None, "mac", "no license", "")
    with pytest.raises(ValueError):
        licensing.scope_command(None, "management", "license update")
    result["help"]["global"]["license"][0].append("bad")
    with pytest.raises(ValueError):
        licensing.counts(result)


def _body(row):
    return "".join(f"{k}: {v}\n" for k, v in row["status"].items())


def test_observed_license_transition_is_not_encryption_evidence():
    first, second = [json.loads((CAP / f"status-{i}.json").read_bytes()) for i in (1, 2)]
    a, b = first["observations"]["detached"]
    result = check(a["configuration"], _body(a), _body(b))
    assert set(result["issues"]) == {
        "no-macsec-port-bindings",
        "license-not-confirmed-enabled",
        "status-changed-between-reads",
    }
    startup = second["startup"]
    assert len(startup) == 7 and startup[-1]["seconds"] - startup[0]["seconds"] >= 30
    assert all(r["configuration"] == "" and r["status"]["License"] == "disabled" for r in startup)
    for stage, pair in second["observations"].items():
        assert pair[0] == pair[1]
        assert pair[0]["status"]["License"] == ("disabled" if stage == "initial" else "enabled")
        assert parse_status(_body(pair[0]))["secured-interfaces"] == 0
    a, b = second["observations"]["detached"]
    assert check(a["configuration"], _body(a), _body(b))["issues"] == ["no-macsec-port-bindings"]
    assert check(PAIR, _body(a), _body(b))["issues"] == [
        "active-profile-count-mismatch",
        "secured-interface-count-mismatch",
    ]
    assert status.select("Customer: ignore\nLicense: private name\n") == {"License": "unknown"}
    with pytest.raises(ValueError):
        status.select("License: enabled\nLicense: enabled")
    second["startup"][0]["configuration"] = "unexpected"
    with pytest.raises(ValueError):
        status.counts(second)


@pytest.mark.parametrize("action", ["no", "default"])
def test_macsec_retains_the_explicit_removal_and_warns_on_both_views(action):
    data = json.loads((BASE / "fixtures/hardware/eos.json").read_bytes())
    endpoints = [
        next(row["native"] for row in data if row["id"] == "eos-macsec-endpoint-" + side)
        for side in "ab"
    ]
    text = endpoints[0].replace("mac security\n", f"mac security\n {action} license\n")
    model = parse("eos", text)
    assert model[ROOT]["macsec"]["eos-global"] == {"license-reset": action}
    assert parse("eos", translate("eos", model)) == model
    assert check(text, GOOD, GOOD)["issues"] == [
        "license-removal-requested",
        "secured-interface-count-mismatch",
    ]
    code = "eos-macsec-license-removal-review-required"
    assert code in check_device("eos", text).candidate.issues
    assert "left-" + code in check_macsec_pair("eos", text, "eos", endpoints[1]).reviews
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="eos")
    with pytest.raises(ConfigError):
        translate("nxos", model)
    model[ROOT]["macsec"]["eos-global"]["license-reset"] = "import"
    with pytest.raises(ConfigError):
        validate(model)


def test_management_entropy_is_independent_of_the_mac_security_context():
    native = "management security\n entropy source hardware\n"
    config = parse("eos", native)
    assert config[ROOT] == {"system": {"config": {"eos-entropy-source": "hardware"}}}
    assert parse("eos", translate("eos", config)) == config
    assert (
        "eos-hardware-entropy-ceos-4-35-8m-not-retained"
        in check_device("eos", native).candidate.issues
    )
    with pytest.raises(ConfigError):
        to_openconfig(config, platform="eos")
    for platform in ("ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            translate(platform, config)


@pytest.mark.parametrize(
    "text",
    [
        "mac security\n license customer PrivateExample",
        "mac security\n no license\n default license",
        "mac security\n profile LAB\n  default license",
        "no license",
        "license update",
        "license import flash:LAB.json",
        "show license",
        "management security",
        "management security\n entropy source unknown",
        "management security\n entropy source hardware\n entropy source hardware",
        "mac security\n entropy source hardware",
        "entropy source hardware",
    ],
)
def test_unexpected_actions_payloads_and_scope_fail_closed(text):
    with pytest.raises(ConfigError) as exc:
        parse("eos", text + "\n")
    assert "PrivateExample" not in str(exc.value)


def test_totals_are_never_a_port_or_traffic_guarantee():
    result = check(PAIR, GOOD, GOOD)
    assert (
        result["consistent"] and result["bound_interfaces"] == 2 and result["bound_profiles"] == 1
    )
    assert not any(
        result[k]
        for k in ("traffic_verified", "entitlement_verified", "per_port_protection_verified")
    )
    assert (
        "missing-configuration-for-bound-profile"
        in check(PAIR.replace("profile LAB\n", "profile OTHER\n", 1), GOOD, GOOD)["issues"]
    )
    assert "bound-interface-disabled" in check(PAIR + " shutdown\n", GOOD, GOOD)["issues"]
    fips = PAIR.replace("mac security\n", "mac security\n fips restrictions\n")
    assert check(fips, GOOD, GOOD)["issues"] == ["requested-fips-mode-not-observed"]
    enabled = (EXAMPLES / "fips.txt").read_text()
    assert check(fips, enabled, enabled)["consistent"]
    with pytest.raises(ConfigError):
        check("hostname edge\n", GOOD, GOOD)


@pytest.mark.parametrize(
    ("file", "issue"),
    [
        ("missing-port", "secured-interface-count-mismatch"),
        ("unlicensed", "license-not-confirmed-enabled"),
        ("different-profile-count", "active-profile-count-mismatch"),
    ],
)
def test_realistic_count_mismatches(file, issue):
    bad = (EXAMPLES / (file + ".txt")).read_text()
    assert check(PAIR, bad, bad)["issues"] == [issue]
    assert set(check(PAIR, bad, GOOD)["issues"]) == {issue, "status-changed-between-reads"}


@pytest.mark.parametrize(
    "text",
    [
        "",
        GOOD + GOOD,
        GOOD + "PrivateExample: value\n",
        GOOD.replace("Enabled", "unknown"),
        GOOD.replace("2", "-1"),
        GOOD.replace("2", "02"),
        GOOD.replace("No", "maybe"),
        GOOD + "\x00",
        GOOD + "\n" * 4096,
    ],
)
def test_status_rejects_incomplete_injected_or_ambiguous_text(text):
    with pytest.raises(ConfigError) as exc:
        parse_status(text)
    assert "PrivateExample" not in str(exc.value)


def test_command_roundtrip_replay_and_exit_codes(tmp_path, monkeypatch, capsys):
    def call(*args):
        monkeypatch.setattr(sys, "argv", ["rosetta", *map(str, args)])
        main()
        return capsys.readouterr().out

    source = EXAMPLES / "import.txt"
    dst = tmp_path / "operation.json"
    dst.write_text(call("parse-eos-license", source))
    assert call("translate-eos-license", dst) == source.read_text()
    command = (
        "check-eos-macsec-status",
        EXAMPLES / "pair.cfg",
        "--status",
        EXAMPLES / "ready.txt",
        "--repeat",
    )
    assert json.loads(call(*command, EXAMPLES / "ready.txt"))["consistent"]
    with pytest.raises(SystemExit) as failure:
        call(*command, EXAMPLES / "inactive.txt")
    assert failure.value.code == 1 and not json.loads(capsys.readouterr().out)["consistent"]
    dst.write_text("PrivateExample")
    with pytest.raises(SystemExit) as invalid:
        call(*command, dst)
    assert invalid.value.code == 2 and "PrivateExample" not in capsys.readouterr().err
    cases = select(BASE, ["Licensing"], [], ["eos"])
    operations = [case for case in cases if case["collection"] == "license actions"]
    assert len(operations) == 6 and all(not replay(case) for case in operations)
    operations[0]["typed"] = {}
    assert replay(operations[0]) == ["license-action"]
