"""Reproduce both cEOS trials offline. Keep software traffic separate from MACsec state."""

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from lab.eos.ethernet_security import probe
from opennv_rosetta import ROOT, check_device, parse, translate

BASE = Path(__file__).parents[2] / "fixtures/captures/eos/ethernet-security"
SECURITY = "show port-security interface Ethernet2"
SWITCH = "show interfaces Ethernet2 switchport"
PINS = {
    1: "9029003bf6ea6227c3959a51c50b2979fb4251c41a367f6d1240daa96cfb888c",
    2: "ce7bc03c4464d468eb9df6c407af227a1cd0b025d12c91a2b4694245ae249c7a",
}


def phases(number):
    return json.loads((BASE / f"trial-{number}/observations.json").read_bytes())["phases"]


def config(observations, stage):
    return observations[stage]["repeat"]["config"]


@pytest.mark.parametrize("number", PINS)
def test_evidence_and_all_repeated_configuration_reads(number):
    folder = BASE / f"trial-{number}"
    data = (folder / "observations.json").read_bytes()
    meta = (folder / "provenance.json").read_bytes()
    assert hashlib.sha256(meta).hexdigest() == PINS[number]
    meta = json.loads(meta)
    assert meta["artifact_sha256"] == {"observations.json": hashlib.sha256(data).hexdigest()}
    assert meta["removed"] and meta["container"]["network"] == "none"
    assert meta["container"]["cpu_limit"] == 1 and meta["container"]["mounts"] == 0
    raw = json.loads(data)
    assert raw["complete"] and raw["plan_sha256"] == meta["plan_sha256"]
    assert raw["worker_sha256"] == meta["runner_sha256"]["lab/eos/ethernet_security/frames.py"]
    if number == 2:
        assert raw["plan_sha256"] == probe.signature()
    assert raw["before"] == {"config": "", "unknown": False}
    stages = raw["phases"]
    assert list(stages) == [
        "access",
        "profile",
        "profile-change",
        "profile-remove",
        "two",
        "three",
        "remove",
        "restore",
    ]
    for name, phase in stages.items():
        assert phase["immediate"] == phase["repeat"] and not phase["repeat"]["unknown"]
        if name != "restore":
            text = config(stages, name)
            model = parse("eos", text)
            assert parse("eos", translate("eos", model)) == model
    assert stages["restore"]["repeat"] == raw["before"]
    assert config(stages, "access") == config(stages, "profile-remove") == config(stages, "remove")


@pytest.mark.parametrize("number", [1, 2])
def test_distinguish_profile_values_from_physical_and_rejected_tagged_bindings(number):
    stages = phases(number)
    for stage, bits, priority, seconds, window in [
        ("profile", 128, 32, 600, 100),
        ("profile-change", 256, 7, 60, 200),
    ]:
        model = parse("eos", config(stages, stage))[ROOT]
        policy = model["macsec"]["policy"][0]["config"]
        assert policy["key-server-priority"] == priority
        assert policy["eos-mka-rekey-period"] == seconds
        assert policy["replay-window"] == window
        if bits == 128:
            assert "cipher-suite" not in policy
        else:
            assert policy["cipher-suite"] == "GCM-AES-XPN-256"
        ports = {r["name"]: r["config"] for r in model["interfaces"]["interface"]}
        if number == 1:
            assert ports["Ethernet4"]["macsec"] == {"policy": "LAB"}
        else:
            assert ports["Ethernet4"]["routed"] is True
            assert ports["Ethernet4.10"]["dot1q"] == {"outer-id": 20}
            assert all("macsec" not in p for p in ports.values())
            status = stages[stage]["profile_status"]["show mac security profile LAB"]
            assert status["Cipher"] == f"aes{bits}-gcm-xpn"
            assert int(status["MKA key server priority"]) == priority
            assert int(status["Replay protection window"]) == window
            assert int(status["Session rekey period"]) == seconds
    if number == 2:
        assert stages["profile"]["commands"][-1][-1] == "unavailable_command"
        assert stages["profile-remove"]["commands"][0][-1] == "unavailable_command"


@pytest.mark.parametrize(
    ("number", "initial", "second", "third"),
    [(1, 1, [0, 4, 4], [0, 0, 4]), (2, 0, [4, 4, 4], [0, 4, 4])],
)
def test_remaining_capacity_and_removal_controls(number, initial, second, third):
    stages = phases(number)
    assert int(stages["two"]["pre"][SECURITY]["Total MAC Addresses"]) == initial
    for index, stage in enumerate(("two", "three", "remove")):
        state = stages[stage]
        assert all(result == "prompt" for result in state["commands"][0])
        assert state["post"][SWITCH]["Operational Mode"] == "static access"
        assert state["received"] == {
            "first": 4,
            "second": second[index],
            "third": third[index],
            "repeat_first": 4,
            "unexpected": 0,
        }
        status = state["post"][SECURITY]
        if stage == "remove":
            assert status["Port Security"] == "disabled"
            assert "port-security" not in config(stages, stage)
            continue
        assert status["Port Security"] == "enabled" and status["Violation Mode"] == "protect"
        assert status["Security Violation Count"] == "0"
        assert (
            int(status["Maximum MAC Addresses"]) == int(status["Total MAC Addresses"]) == index + 2
        )
        text = config(stages, stage)
        candidate = parse("eos", text)
        port = next(
            r["config"]
            for r in candidate[ROOT]["interfaces"]["interface"]
            if r["name"] == "Ethernet2"
        )
        security = port["port-security"]
        assert security["enabled"] and security["violation-log"]
        assert security["maximum"] == index + 2
        assert security["command-order"] == ["violation", "maximum"]
        assert "switchport port-security\n" not in translate("eos", candidate)


def test_allowlist_rejects_incomplete_or_unexpected_lines_without_exporting_values():
    text = "mac security\n   profile LAB\n      key PRIVATE_VALUE\n      replay protection window 100\n"
    with pytest.raises(probe.CampaignError):
        probe.project(text)
    projected = probe.project(text + "interface Ethernet7\n   mac security profile LAB\nend")
    assert projected == {
        "config": "mac security\n profile LAB\n  replay protection window 100\n",
        "unknown": True,
    }
    fake = SimpleNamespace(
        command=lambda *args, **kw: "Profile: LAB\nCipher: PRIVATE_VALUE\nOther: PRIVATE_VALUE"
    )
    assert probe.status(fake, probe.PROFILE_CHECK) == {
        "show mac security profile LAB": {"Profile": "lab"}
    }
    with pytest.raises(ValueError):
        probe.configure(fake, ("not a trial command",))


@pytest.mark.parametrize("bad", [True, 5, -1, "4"])
def test_worker_rejects_uncountable_or_out_of_bounds_data(monkeypatch, bad):
    monkeypatch.setattr(probe, "verify_owned_container", lambda cid: None)
    result = dict(first=bad, second=4, third=0, repeat_first=4, unexpected=0)
    monkeypatch.setattr(
        probe.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout=json.dumps(result)),
    )
    with pytest.raises(probe.CampaignError):
        probe.counts("synthetic", b"")


@pytest.mark.parametrize("number", [1, 2])
def test_compact_readback_preserves_limit_order_and_other_port_settings(number):
    saved = config(phases(number), "two")
    short = " switchport port-security violation protect log\n switchport port-security mac-address maximum 2"
    expanded = " switchport port-security\n switchport port-security mac-address maximum 2\n switchport port-security violation protect log"
    applied = saved.replace(short, expanded)
    assert expanded in translate("eos", parse("eos", applied))
    assert short in translate("eos", parse("eos", saved))
    report = check_device("eos", applied, readback=saved)
    assert report.comparison == "equivalent-model"
    assert "port-security-learning-and-violation-review-required" in report.candidate.issues
    assert not report.passed_offline_checks
    for changed in (
        saved.replace("maximum 2", "maximum 3"),
        saved.replace("protect log", "protect"),
        saved.replace(" switchport access vlan 314\n", "", 1),
        saved.replace(short, ""),
    ):
        assert check_device("eos", applied, readback=changed).comparison == "different"


def test_profile_status_is_not_inferred_from_omitted_cipher():
    observed = config(phases(1), "profile")
    requested = observed.replace(
        " profile LAB\n  mka", " profile LAB\n  cipher aes128-gcm-xpn\n  mka", 1
    )
    assert check_device("eos", requested, readback=observed).comparison == "different"
