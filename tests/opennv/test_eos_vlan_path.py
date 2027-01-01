"""Verify cEOS switching against an independent port and tag expectation."""

import hashlib
import json
import struct
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from lab.eos.campaign.run import CampaignError
from lab.eos.vlan_path import frames, probe
from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.cli import main
from opennv_rosetta.ethernet_pair import check_ethernet_pair
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2]
FOLDER = BASE / "fixtures/captures/eos/vlan-path"
FILE = FOLDER / "observations.json"
# Port 2..5 attach to independent access VLANs. Trunk 7 is the fixed reference.
ACCESS = {2: 220, 3: 221, 4: 222, 5: 223}
ALL = frozenset(ACCESS.values())
ORIGINAL = frozenset({220, 221, 222})
PRUNED = frozenset({220, 222, 223})
POLICY = {
    "translated": (ORIGINAL, 222),
    "pruned": (PRUNED, 222),
    "native-moved": (PRUNED, 223),
    "restored": (ORIGINAL, 222),
}


def expected(phase, source, ingress):
    """Translate a VLAN into the wire representation at every other port."""
    trunks = {6: POLICY[phase], 7: (ALL, 220)}
    if source in ACCESS:
        assert ingress == 0
        vlan = ACCESS[source]
    else:
        allowed, native = trunks[source]
        vlan = ingress or native
        if vlan not in allowed:
            return {}
    output = {}
    for port, vid in ACCESS.items():
        if port != source and vid == vlan:
            output[str(port)] = {"0": 4}
    for port, (allowed, native) in trunks.items():
        if port != source and vlan in allowed:
            output[str(port)] = {str(0 if vlan == native else vlan): 4}
    return output


def trial():
    return json.loads(FILE.read_text())


def test_trunk_was_translated_from_the_sonic_readback():
    saved = json.loads(probe.SOURCE.read_text())
    assert saved["status"] == "passed"
    native = saved["sanitized_readback_config"]
    oc = to_openconfig(parse("sonic", json.dumps(native)), platform="sonic")
    candidate = from_openconfig(oc, platform="eos", interface_map=probe.RENAME)
    cli = translate("eos", candidate)
    assert cli == "".join(
        root + "\n" + "".join(" " + cmd + "\n" for cmd in lines) + "!\n"
        for root, *lines in probe.TRANSLATED
    )
    assert (FOLDER / "translated.cfg").read_text() == cli
    assert json.loads((FOLDER / "switched.json").read_text()) == oc
    assert cli in (FOLDER / "initial.cfg").read_text()


def test_provenance_and_isolation():
    meta = json.loads((FOLDER / "provenance.json").read_text())
    result = trial()
    assert meta["observations_sha256"] == hashlib.sha256(FILE.read_bytes()).hexdigest()
    assert meta["image"] == probe.IMAGE == result["image"]
    assert meta["network"] == "none" and meta["removed"] is True
    assert result["complete"] is True and result["before"] == {"settings": {}, "unknown": 0}
    assert list(result["phases"]) == list(POLICY)
    assert result["inputs"] == meta["inputs"]
    current = probe.inputs()
    for k, digest in result["inputs"].items():
        # Shared launchers evolve between trials. tools.runner_history verifies
        # their actual bytes at the recorded revision.
        if k in {"lab/eos/run.sh", "lab/eos/campaign/run.py"}:
            assert meta["runner_sha256"][k] == digest
        else:
            assert current[k] == digest
    assert "vlan_path/probe.py" in (BASE / "lab/eos/run.sh").read_text()


def test_receiver_preserves_auxiliary_tag_and_detects_double_tag():
    body = bytes(12) + frames.TYPE + bytes(50)
    for flags, tpid, expected in [
        (0, 0, body),
        (16, 0, bytes(12) + bytes.fromhex("810000de") + body[12:]),
        (80, 0x88A8, bytes(12) + bytes.fromhex("88a800de") + body[12:]),
    ]:
        data = struct.pack("=IIIHHHH", flags, 0, 0, 0, 0, 222, tpid)
        assert frames.restore(body, [(263, 8, data)]) == expected
    single = bytes(12) + frames.tag_bytes(220) + body[12:]
    assert frames.restore(single, [(263, 8, data)]) != single
    assert frames.restore(single, []) == single


def test_unrecognized_lines_and_output_do_not_escape_the_lab():
    observed = probe.project(
        "interface Ethernet6\n  description PRIVATE\n  switchport mode trunk\nend\n"
    )
    assert observed == {
        "settings": {"interface Ethernet6": ["switchport mode trunk"]},
        "unknown": 1,
    }
    with pytest.raises(CampaignError):
        probe.project("interface Ethernet7\n switchport mode trunk\n")
    with pytest.raises(CampaignError):
        probe.configure(None, (("vlan 99",),))
    with pytest.raises(CampaignError):
        probe.check_counts({"cases": [], "anomalies": 0})


def verify_delivery(phase, result):
    assert probe.check_counts(result) == result and result["anomalies"] == 0
    assert [(r["port"], r["tag"]) for r in result["cases"]] == [
        (p, tag) for p in range(2, 8) for tag in ((0,) if p < 6 else (0, 220, 221, 222, 223, 224))
    ]
    for row in result["cases"]:
        assert row["sent"] == 4
        assert row["received"] == expected(phase, row["port"], row["tag"]), row


@pytest.mark.parametrize("name", POLICY)
def test_delivery_on_every_port(name):
    phase = trial()["phases"][name]
    verify_delivery(name, phase["traffic"])


@pytest.mark.parametrize("failure", ["leak", "lost", "changed-tag", "duplicate", "unmeasured"])
def test_detect_lost_mistagged_or_leaked_frames(failure):
    counters = deepcopy(trial()["phases"]["translated"]["traffic"])
    case = counters["cases"][0]
    if failure == "leak":
        case["received"]["3"] = {"0": 1}
    elif failure == "lost":
        case["received"]["6"] = {"220": 3}
    elif failure == "changed-tag":
        case["received"]["6"] = {"221": 4}
    elif failure == "duplicate":
        counters["anomalies"] = 1
    else:
        counters["cases"].pop()
    with pytest.raises((AssertionError, CampaignError)):
        verify_delivery("translated", counters)


def observed_cli(step):
    return "".join(
        parent + "\n" + "".join(f" {line}\n" for line in children) + "!\n"
        for parent, children in step["repeat"]["settings"].items()
    )


@pytest.mark.parametrize("name", POLICY)
def test_selected_configuration_and_port_modes_match_the_frames(name):
    phase = trial()["phases"][name]
    assert phase["first"] == phase["repeat"] and not phase["first"]["unknown"]
    raw = observed_cli(phase)
    if name in ("translated", "restored"):
        assert raw == (FOLDER / "observed.cfg").read_text()
        assert phase["ports"] == json.loads((FOLDER / "ports.json").read_text())
    saved = parse("eos", raw)
    before = deepcopy(saved)
    with pytest.raises(ConfigError):
        to_openconfig(saved, platform="eos")
    enriched = to_openconfig(saved, platform="eos", eos_switchports=phase["ports"])
    assert before == saved
    rendered = translate("eos", from_openconfig(enriched, platform="eos"))
    assert to_openconfig(parse("eos", rendered), platform="eos") == enriched
    selected = enriched["openconfig-interfaces:interfaces"]["interface"]
    assert len(selected) == 6
    ports = {
        p["name"]: p["openconfig-if-ethernet:ethernet"]["openconfig-vlan:switched-vlan"]["config"]
        for p in selected
    }
    for n, vid in ACCESS.items():
        assert ports[f"Ethernet{n}"] == {"interface-mode": "ACCESS", "access-vlan": vid}
    assert ports["Ethernet7"] == {
        "interface-mode": "TRUNK",
        "trunk-vlans": ["220..223"],
        "native-vlan": 220,
    }
    allowed, native = POLICY[name]
    assert ports["Ethernet6"] == {
        "interface-mode": "TRUNK",
        "trunk-vlans": ["220..222"] if allowed == ORIGINAL else [220, "222..223"],
        "native-vlan": native,
    }
    left = (FOLDER / "translated.cfg").read_text()
    result = check_ethernet_pair(
        "eos", left, "eos", raw, left_port="Ethernet6", right_port="Ethernet6"
    )
    assert "speed-mbps-not-explicit-on-both" in result.reviews
    assert not result.passed_pair_checks
    issues = set()
    if allowed == PRUNED:
        issues.update({"trunk-vlans-left-only", "trunk-vlans-right-only"})
    if native != 222:
        issues.add("native-vlan-mismatch")
    assert set(result.issues) == issues


@pytest.mark.parametrize(
    ("number", "key", "value"),
    [
        (2, "Administrative Mode", "trunk"),
        (2, "Operational Mode", "down"),
        (2, "Access Mode VLAN", "221"),
        (2, "Access Mode VLAN", True),
        (2, "unknown", "PRIVATE"),
        (2, "Operational Mode", None),
        (6, "Trunking Native Mode VLAN", "221"),
        (6, "Trunking VLANs Enabled", "220-221"),
        (7, "Trunking VLANs Enabled", "all"),
    ],
)
def test_eos_mode_recovery_rejects_incomplete_or_changed_measurements(number, key, value):
    data = trial()["phases"]["translated"]
    state = data["ports"]
    state[f"show interfaces Ethernet{number} switchport"][key] = value
    with pytest.raises(ConfigError):
        to_openconfig(parse("eos", observed_cli(data)), platform="eos", eos_switchports=state)


def test_no_scope_expansion_or_cross_vendor_mode_recovery():
    data = trial()["phases"]["translated"]
    saved = parse("eos", observed_cli(data))
    state = data["ports"]
    with pytest.raises(ConfigError):
        to_openconfig(saved, platform="iosxe", eos_switchports=state)
    del state["show interfaces Ethernet4 switchport"]
    with pytest.raises(ConfigError):
        to_openconfig(saved, platform="eos", eos_switchports=state)


def test_cli_observation_is_opt_in_and_never_silently_ignored(monkeypatch, capsys, tmp_path):
    args = [
        "rosetta",
        "parse",
        "eos",
        str(FOLDER / "observed.cfg"),
        "--eos-switchports",
        str(FOLDER / "ports.json"),
    ]
    monkeypatch.setattr(sys, "argv", args + ["--openconfig"])
    main()
    result = json.loads(capsys.readouterr().out)
    assert len(result["openconfig-interfaces:interfaces"]["interface"]) == 6
    bad = tmp_path / "bad.json"
    bad.write_text('{"unexpected":"PRIVATE","unexpected":"PRIVATE"}')
    for flags in [args, args[:-1] + [str(bad), "--openconfig"], args[:4] + ["--openconfig"]]:
        monkeypatch.setattr(sys, "argv", flags)
        with pytest.raises(SystemExit) as exc:
            main()
        output = capsys.readouterr()
        assert exc.value.code == 2 and not output.out and "PRIVATE" not in output.err
