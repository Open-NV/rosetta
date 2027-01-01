"""Check the stored rows and run the independent guest schema verdicts offline."""

import hashlib
import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from lab.sonic import feature_schema, mclag_schema
from lab.sonic.export_campaign import canonical_input
from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.cli import main
from opennv_rosetta.peer_check import check_pair
from opennv_rosetta.references import check_references

CAPTURES = Path(__file__).parents[2] / "fixtures/captures/sonic"
ROWS = {key: mclag_schema.cases(key) for key in ("unique", "lanes")}
A, B = [ROWS["lanes"][f"sonic-mclag-lanes-peer-{side}"] for side in "ab"]


@pytest.mark.parametrize("variant,word", [("unique", "without"), ("lanes", "with")])
def test_stored_rows_and_guest_validation_are_separate(variant, word):
    spec = json.loads(mclag_schema.PLANS[variant].read_bytes())
    folder = CAPTURES / "campaigns" / spec["campaign_id"]
    manifest = json.loads((folder / "manifest.json").read_bytes())
    assert manifest["passed"] == 12 and manifest["failed"] == 0
    assert manifest["image_config_id"] == feature_schema.IMAGE_PIN == spec["image_config_id"]
    assert [item["case_id"] for item in manifest["cases"]] == spec["source_fixture_ids"]
    saved = json.loads((CAPTURES / f"mclag/schema-{word}-lanes.json").read_bytes())
    assert saved["image_config_id"] == feature_schema.IMAGE_PIN
    assert saved["model_sha256"] == mclag_schema.MODEL
    assert (
        saved["cases_sha256"] == hashlib.sha256(mclag_schema.payload(variant).encode()).hexdigest()
    )
    assert saved["guest_sha256"] == hashlib.sha256(mclag_schema.GUEST.encode()).hexdigest()
    assert saved["worker_sha256"] == hashlib.sha256(feature_schema.WORKER.read_bytes()).hexdigest()
    assert (
        saved["network"] == "none"
        and not saved["daemons_started"]
        and not saved["config_db_applied"]
    )
    result = mclag_schema.check(
        {k: saved[k] for k in ("results", "model_sha256", "modeled_tables")}, variant
    )
    assert {k for k, v in result["modeled_tables"].items() if v} == {
        "MCLAG_DOMAIN",
        "MCLAG_INTERFACE",
        "MCLAG_UNIQUE_IP",
    }
    for key, native in ROWS[variant].items():
        if key.startswith("control-"):
            assert result["results"][key] == "rejected-during-load"
            continue
        record = json.loads((folder / (key + ".json")).read_bytes())
        assert record["status"] == "passed" and not record["issues"]
        assert record["input_sha256"] == hashlib.sha256(canonical_input(native)).hexdigest()
        assert record["sanitized_readback_config"] == record["expected_config"] == native
        model = parse("sonic", json.dumps(native))
        assert not check_references(model)
        assert json.loads(translate("sonic", model)) == native
        expected = "accepted" if variant == "lanes" else "rejected-during-load"
        assert result["results"][key] == expected
        checked = check_device(
            "sonic", json.dumps(native), readback=json.dumps(record["sanitized_readback_config"])
        )
        assert not checked.passed_offline_checks
        assert ("sonic-mclag-port-lane-map-missing" in checked.candidate.issues) == (
            variant == "unique"
        )
        assert (
            "sonic-mclag-unique-ip-peer-address-review-required" in checked.candidate.issues
        ) == ("MCLAG_UNIQUE_IP" in native)


def test_original_and_revised_inputs_only_differ_by_physical_lanes():
    for key, item in ROWS["lanes"].items():
        modified = deepcopy(item)
        for port in modified["PORT"].values():
            assert port.pop("lanes")
        assert modified == ROWS["unique"][key.replace("mclag-lanes-", "mclag-unique-")]


@pytest.mark.parametrize("key", [k for k in ROWS["lanes"] if k.startswith("control-")])
def test_missing_references_and_bad_timer_defaults_follow_guest_rejections(key):
    native = json.dumps(ROWS["lanes"][key])
    if key == "control-no-vlan":
        assert "sonic-mclag-unique-ip-vlan" in {
            r.code for r in check_references(parse("sonic", native))
        }
    else:
        with pytest.raises(ConfigError):
            parse("sonic", native)


@pytest.mark.parametrize(
    "value",
    ["Vlan0", "Vlan0125", "Vlan4095", "Vlan-4", "Ethernet12", "vlan125", "Vlan125|192.0.2.1"],
)
def test_unique_ip_key_must_be_a_vlan(value):
    raw = deepcopy(A)
    raw["MCLAG_UNIQUE_IP"] = {value: {"unique_ip": "enable"}}
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(raw))


def test_typed_data_rejects_duplicates_and_explicit_disable():
    good = parse("sonic", json.dumps(A))
    for entry in [
        {"enabled": False, "vlan-id": 126},
        {"enabled": True, "vlan-id": 125},
        {"enabled": True, "vlan-id": True},
    ]:
        bad = deepcopy(good)
        bad[ROOT]["sonic-switching"]["mclag-unique-ip"].append(entry)
        with pytest.raises(ConfigError):
            validate(bad)


def pair(right):
    return check_pair("sonic", json.dumps(A), json.dumps(right))


def test_peer_comparison_keeps_explicit_and_implicit_defaults_equivalent():
    assert pair(B).passed_pair_checks
    peer = deepcopy(B)
    peer["MCLAG_DOMAIN"]["301"].update(keepalive_interval="1", session_timeout="30")
    assert pair(peer).passed_pair_checks
    peer["MCLAG_DOMAIN"]["301"]["session_timeout"] = "31"
    assert "sonic-mclag-timer-mismatch" in pair(peer).issues
    assert "sonic-mclag-peer-addresses-not-reciprocal" in pair(A).issues
    assert "sonic-mclag-duplicate-svi-address" in pair(A).issues


def test_vlan_exceptions_and_client_membership_must_align():
    peer = deepcopy(B)
    del peer["MCLAG_UNIQUE_IP"]
    assert "sonic-mclag-unique-ip-vlan-mismatch" in pair(peer).issues
    peer = deepcopy(B)
    peer["VLAN_MEMBER"]["Vlan125|PortChannel2002"]["tagging_mode"] = "untagged"
    assert "sonic-mclag-client-vlan-mismatch" in pair(peer).issues
    peer = deepcopy(B)
    del peer["VLAN_INTERFACE"]
    assert "sonic-mclag-unique-ip-address-missing" in pair(peer).issues
    peer["VLAN_INTERFACE"] = {"Vlan125": {}, "Vlan125|198.51.100.2/30": {}}
    assert "sonic-mclag-svi-prefix-mismatch" in pair(peer).issues
    with pytest.raises(ConfigError):
        pair({"VLAN": {"Vlan125": {"vlanid": "125"}}})


def test_command_line_pair_report_hides_identifiers(tmp_path, monkeypatch, capsys):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    a.write_text(json.dumps(A))
    b.write_text(json.dumps(B))
    monkeypatch.setattr(sys, "argv", ["rosetta", "check-pair", "sonic", str(a), str(b)])
    main()
    report = json.loads(capsys.readouterr().out)
    assert report["passed_pair_checks"] and report["reviews"]
    b.write_text(json.dumps(A))
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 1
    output = capsys.readouterr().out
    assert "duplicate-svi-address" in output
    assert not any(k in output for k in ["192.0.2.", "198.51.100.", "PortChannel2001"])


@pytest.mark.parametrize("port", ["Ethernet16", "Ethernet24"])
def test_both_peer_and_client_ports_need_lane_assignments(port):
    peer = deepcopy(B)
    del peer["PORT"][port]["lanes"]
    assert pair(peer).issues == ("sonic-mclag-port-lane-map-missing",)


def test_peer_link_must_be_independent_and_have_members():
    peer = deepcopy(B)
    peer["MCLAG_DOMAIN"]["301"]["peer_link"] = "PortChannel2002"
    with pytest.raises(ConfigError):
        pair(peer)
    peer["MCLAG_DOMAIN"]["301"]["peer_link"] = "Ethernet16"
    assert pair(peer).issues == ("sonic-mclag-peer-link-in-aggregate",)
    peer = deepcopy(B)
    del peer["PORTCHANNEL_MEMBER"]["PortChannel2001|Ethernet16"]
    assert pair(peer).issues == ("sonic-mclag-unresolved-references",)


def test_peer_comparison_rejects_different_domains_and_missing_clients():
    peer = deepcopy(B)
    peer["MCLAG_DOMAIN"]["302"] = peer["MCLAG_DOMAIN"].pop("301")
    members = peer["MCLAG_INTERFACE"]
    members["302|PortChannel2002"] = members.pop("301|PortChannel2002")
    assert pair(peer).issues == ("sonic-mclag-domain-mismatch",)
    peer = deepcopy(B)
    del peer["MCLAG_INTERFACE"]
    assert set(pair(peer).issues) == {
        "sonic-mclag-client-portchannel-mismatch",
        "sonic-mclag-client-portchannel-missing",
        "sonic-mclag-client-vlan-mismatch",
    }


@pytest.mark.parametrize(
    "timers,valid",
    [
        ({}, True),
        ({"keepalive-interval": 10}, True),
        ({"keepalive-interval": 11}, False),
        ({"session-timeout": 2}, False),
        ({"session-timeout": 3}, True),
        ({"keepalive-interval": 11, "session-timeout": 32}, False),
        ({"keepalive-interval": 11, "session-timeout": 33}, True),
    ],
)
def test_yang_and_pair_checks_apply_the_same_timer_defaults(timers, valid):
    from yangson.enumerations import ContentType
    from yangson.exceptions import YangsonException

    from opennv_rosetta.model import datamodel

    model = parse("sonic", json.dumps(A))
    model[ROOT]["sonic-switching"]["mclag-domain"][0].update(timers)
    node = datamodel().from_raw(model)
    if valid:
        node.validate(ctype=ContentType.config)
        validate(model)
    else:
        with pytest.raises(YangsonException):
            node.validate(ctype=ContentType.config)
        with pytest.raises(ConfigError):
            validate(model)
