"""Check exactly what an unbound EOS profile can show, independent of MACsec traffic."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.eos.macsec import probe
from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.macsec_pair import check_macsec_pair
from opennv_rosetta.openconfig import to_openconfig

FIXTURES = Path(__file__).parents[2] / "fixtures"
CAPTURE = FIXTURES / "captures/eos/macsec-profile"
PIN = "14db1bcae8fea55ad987ae4f9885349b4a1a9c6603bc7ca47022bdeb86197865"
START = "mac security\n profile LAB\n  mka key-server priority 32\n"
ALLOW = "traffic unprotected allow"
RISK = "eos-macsec-unprotected-traffic-allowed"


def profile(text):
    return parse("eos", text)[ROOT]["macsec"]["policy"][0]["config"]


def test_evidence_and_running_config_at_every_change():
    provenance = (CAPTURE / "provenance.json").read_bytes()
    assert hashlib.sha256(provenance).hexdigest() == PIN
    meta = json.loads(provenance)
    raw = (CAPTURE / "observations.json").read_bytes()
    assert meta["artifact_sha256"] == {"observations.json": hashlib.sha256(raw).hexdigest()}
    assert meta["removed"] and meta["exit_status"] == 0
    assert meta["container"] == {
        "network": "none",
        "cpu_limit": 1,
        "memory_limit_bytes": 3221225472,
        "mounts": 0,
    }
    data = json.loads(raw)
    assert data["complete"] and data["before"] == ""
    assert data["plan_sha256"] == meta["plan_sha256"] == probe.signature()
    phases = data["phases"]
    expected = {
        "base": (),
        "sci": ("sci",),
        "both": (ALLOW, "sci"),
        "fallback-only": (ALLOW,),
        "reset": (),
        "remove": None,
    }
    assert tuple(phases) == tuple(expected) == tuple(probe.PLAN)
    for name, flags in expected.items():
        sample = phases[name]
        assert sample["commands"] == list(probe.PLAN[name])
        assert sample["outcomes"] == ["prompt"] * len(sample["commands"])
        assert sample["first"] == sample["repeat"]
        text = sample["first"]["config"]
        if flags is None:
            assert text == data["before"]
            continue
        assert sample["first"]["profile"] == {"Profile": "lab", "MKA key server priority": "32"}
        assert text == START + "".join(f"  {line}\n" for line in flags)
        assert probe.select("!\n" + text + "!\nend\n") == text
        cfg = {"name": "LAB", "key-server-priority": 32}
        if ALLOW in flags:
            cfg["eos-allow-unprotected"] = True
        if "sci" in flags:
            cfg["eos-include-sci"] = True
        assert profile(text) == cfg
        restored = translate("eos", parse("eos", text))
        assert profile(restored) == cfg
        report = check_device("eos", restored, readback=text)
        assert report.comparison in {"identical", "equivalent-model"}
        assert (RISK in report.candidate.issues) == (ALLOW in flags)
        assert (RISK in report.readback.issues) == (ALLOW in flags)


@pytest.mark.parametrize(
    "raw",
    [
        START,
        START + "  key private 0 private\nend",
        START + "  sci\n  sci\nend",
        START + " sci\nend",
        START + " profile SECOND\nend",
        START + "interface Ethernet1\n mac security profile LAB\nend",
    ],
)
def test_no_sensitive_unexpected_or_incomplete_readback_escapes(raw):
    with pytest.raises(probe.CampaignError) as exc:
        probe.select(raw)
    assert "private" not in str(exc.value)


@pytest.mark.parametrize(
    ("command", "field"),
    [
        ("sci", "eos-include-sci"),
        (ALLOW, "eos-allow-unprotected"),
        ("key retirement immediate", "eos-key-retirement-immediate"),
    ],
)
def test_command_removal_is_distinct_from_omission_and_on(command, field):
    on = START + "  " + command + "\n"
    off = START + "  no " + command + "\n"
    assert profile(on)[field] is True
    assert profile(off)[field] is False
    assert field not in profile(START)
    for value in [on, off]:
        candidate = parse("eos", value)
        assert profile(translate("eos", candidate)) == profile(value)
        for other in [on, off, START]:
            if value != other:
                assert check_device("eos", value, readback=other).comparison == "different"
        for os in ["ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "sonic", "vyos"]:
            with pytest.raises(ConfigError):
                translate(os, candidate)
        if command == "sci" and value == on:
            config = to_openconfig(candidate, platform="eos")["openconfig-macsec:macsec"]
            assert config["mka"]["policies"]["policy"][0]["config"]["include-sci"] is True
        else:
            with pytest.raises(ConfigError):
                to_openconfig(candidate, platform="eos")
        for bad in [1, 0, "false", None]:
            candidate[ROOT]["macsec"]["policy"][0]["config"][field] = bad
            with pytest.raises(ConfigError):
                validate(candidate)
    with pytest.raises(ConfigError):
        parse("eos", on + "  no " + command + "\n")


@pytest.mark.parametrize(
    "text",
    [
        START + "  traffic unprotected allow private\n",
        START + "  no sci private\n",
        START + "  key private 0 private\n",
        "mac security\n sci\n",
        "interface Ethernet1\n traffic unprotected allow\n",
    ],
)
def test_mode_and_excess_tokens_are_not_guessed(text):
    with pytest.raises(ConfigError) as exc:
        parse("eos", text)
    assert "private" not in str(exc.value)


def endpoint(side, permission):
    cases = json.loads((FIXTURES / "research/eos.json").read_text())
    key = f"eos-macsec-fallback-{permission}-{side}"
    return next(c["native"] for c in cases if c["id"] == key)


@pytest.mark.parametrize("left", ["allowed", "removal", "omitted"])
@pytest.mark.parametrize("right", ["allowed", "removal", "omitted"])
def test_allowing_unprotected_data_blocks_even_a_matching_pair(left, right):
    def source(side, permission):
        if permission == "omitted":
            return endpoint(side, "allowed").replace(f"  {ALLOW}\n", "")
        return endpoint(side, permission)

    result = check_macsec_pair("eos", source("a", left), "eos", source("b", right))
    assert result.passed_pair_checks == ("allowed" not in (left, right))
    assert ("failure-policy-not-explicit-on-both" in result.reviews) == ("omitted" in (left, right))
    assert ("eos-unprotected-fallback-mismatch" in result.issues) == (
        {left, right} == {"allowed", "removal"}
    )
    for side, value in [("left", left), ("right", right)]:
        assert (f"{side}-{RISK}" in result.reviews) == (value == "allowed")
    assert "fallback-key-coverage-asymmetric" not in result.reviews
    assert "SITE-" not in repr(result)


def test_fallback_stays_local_to_the_bound_profile_and_sci_is_directional():
    left = endpoint("a", "removal").replace("  sci\n", "  no sci\n")
    left = left.replace(" profile SITE-A\n", f" profile OTHER\n  {ALLOW}\n !\n profile SITE-A\n", 1)
    right = endpoint("b", "removal")
    result = check_macsec_pair("eos", left, "eos", right)
    assert result.passed_pair_checks
    assert "eos-sci-differs-by-direction" in result.reviews
    assert "left-" + RISK not in result.reviews
    assert RISK in check_device("eos", left).candidate.issues
    peer = check_macsec_pair("eos", left, "eos", right.replace("  sci\n", ""))
    assert "eos-sci-not-explicit-on-both" in peer.reviews


def test_cross_vendor_review_cannot_drop_eos_fallback():
    other = json.loads((FIXTURES / "hardware/nxos.json").read_text())
    nexus = next(c["native"] for c in other if c["id"] == "nxos-macsec-link-b")
    nexus = nexus.replace(
        "cipher-suite GCM-AES-256", "cipher-suite enforce-peer GCM-AES-XPN-256 GCM-AES-XPN-128"
    )
    result = check_macsec_pair("eos", endpoint("a", "allowed"), "nxos", nexus)
    assert not result.passed_pair_checks
    assert "left-" + RISK in result.reviews
    assert "failure-policy-not-explicit-on-both" in result.reviews
    assert "failure-policy-mismatch" not in result.issues


def test_cli_blocks_matching_permissions_without_leaking_identifiers(tmp_path, monkeypatch, capsys):
    import sys

    from opennv_rosetta.cli import main

    left, right = tmp_path / "left.cfg", tmp_path / "right.cfg"
    left.write_text(endpoint("a", "allowed"))
    right.write_text(endpoint("b", "allowed"))
    monkeypatch.setattr(
        sys, "argv", ["rosetta", "check-macsec-pair", "eos", str(left), "eos", str(right)]
    )
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 1
    result = capsys.readouterr()
    assert not result.err
    data = json.loads(result.out)
    assert data["passed_pair_checks"] is False
    assert {"left-" + RISK, "right-" + RISK}.issubset(data["reviews"])
    assert all(term not in result.out for term in ["SITE-", "Ethernet", str(tmp_path), ALLOW])


def test_marker_audit_reports_permission_with_a_backup_key_and_no_key_output():
    from opennv_rosetta.template_audit import audit_template

    source = (FIXTURES / "macsec-templates/eos-mka-rekey.cfg").read_text()
    source = source.replace(
        "interface Ethernet10",
        "      key ${LAB_FALLBACK_CKN_HEX} 0 ${LAB_FALLBACK_CAK_256_HEX} fallback\n"
        "      traffic unprotected allow\n      sci\ninterface Ethernet10",
    )
    report = audit_template("eos-macsec-mka-profile", source)
    assert report["deployment_blocked"] and report["round_trip"]
    assert {RISK, "eos-macsec-fallback-marker-provisioning-required"}.issubset(
        report["review_reasons"]
    )
    assert "LAB_" not in repr(report) and "Ethernet" not in repr(report)
