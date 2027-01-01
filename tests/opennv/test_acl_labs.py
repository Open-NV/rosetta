"""Replay switch programming and ordered firewall configuration without starting guests."""

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from lab.sonic.acl_portable import run
from lab.vyos.acl_review import preflight
from lab.vyos.commit_review.sanitize import INPUTS
from opennv_rosetta import ConfigError, check_sonic_acl, parse, translate
from opennv_rosetta.cli import main
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

FIXTURES = Path(__file__).parents[2] / "fixtures"
FILES = FIXTURES / "devices/acl"
TRIAL = FIXTURES / "captures/sonic/acl-portable/trial.json"
RECORD = json.loads(TRIAL.read_text())
STATUS = RECORD["observation"]
HIGH = STATUS["high_priority_comparison"]
SONIC = (FILES / "sonic.json").read_text()
WEB4 = "WEB4|RULE_10"


def test_lab_files_are_the_actual_translation_of_the_ios_example():
    data = to_openconfig(parse("ios", (FILES / "ios.cfg").read_text()), platform="ios")
    assert data == json.loads((FILES / "openconfig.json").read_text())
    assert json.loads(SONIC) == run.inputs()
    for target, port in (("eos", "Ethernet1"), ("sonic", "Ethernet0")):
        candidate = from_openconfig(
            data, platform=target, interface_map={"GigabitEthernet0/1": port}
        )
        expected = SONIC if target == "sonic" else (FILES / "eos.cfg").read_text()
        assert translate(target, candidate) == expected


def test_sonic_replay_distinguishes_saved_from_active_and_holds_other_variables_constant():
    assert RECORD["network"] == "none" and RECORD["removed"] and RECORD["tap"]
    assert RECORD["image_config_id"] == run.IMAGE
    assert RECORD["inputs_sha256"] == run.digests()
    assert not RECORD["forwarding_tested"]
    assert STATUS["repeat_matched"] and STATUS["port_description_matched"]
    ordinary = STATUS["config_readback"]
    expected = json.loads(SONIC)
    assert ordinary == {k: expected[k] for k in ("ACL_RULE", "ACL_TABLE")}
    comparison = deepcopy(ordinary)
    for name, rule in comparison["ACL_RULE"].items():
        sequence = int(name.rsplit("_", 1)[-1])
        assert rule["priority"] == {10: "3", 20: "2", 90: "1"}[sequence]
        rule["priority"] = str(65536 - sequence)
    assert HIGH["config_readback"] == comparison
    assert HIGH["asic_counts"]["ACL_ENTRY"] == HIGH["asic_counts"]["ACL_COUNTER"] == 0
    assert not HIGH["entries"]
    assert STATUS["asic_counts"]["ACL_ENTRY"] == STATUS["asic_counts"]["ACL_COUNTER"] == 6
    assert STATUS["asic_counts"]["ACL_TABLE_GROUP_MEMBER"] == 2
    for ipv6 in (False, True):
        source, destination, proto = (
            ("SRC_IPV6", "DST_IPV6", "IPV6_NEXT_HEADER")
            if ipv6
            else ("SRC_IP", "DST_IP", "IP_PROTOCOL")
        )
        for priority, terms in [
            (1, [source]),
            (2, [source, proto, "ACL_RANGE_TYPE"]),
            (3, [source, destination, proto, "L4_DST_PORT"]),
        ]:
            assert {
                "priority": priority,
                "selectors": sorted(terms),
                "action": "SAI_PACKET_ACTION_" + ("DROP" if priority == 1 else "FORWARD"),
            } in STATUS["entries"]
    for snapshot, inactive in ((STATUS, 0), (HIGH, 6)):
        report = check_sonic_acl(json.dumps(snapshot["config_readback"]), json.dumps(snapshot))
        assert report["passed_known_checks"] == (inactive == 0)
        assert report["rules"]["changed"] == 0
        assert report["rules"]["not_active"] == inactive
        assert not report["forwarding_verified"]


@pytest.mark.parametrize(
    "fault", ["inactive", "changed", "stale", "missing", "wrong-port", "unexpected", "pending"]
)
def test_status_checker_rejects_disagreements_without_echoing_inputs(fault):
    sample = deepcopy(STATUS)
    state = sample["state_db"]
    read = sample["config_readback"]
    if fault == "inactive":
        state["tables"]["WEB4"]["status"] = "Inactive"
    if fault == "pending":
        state["rules"][WEB4]["status"] = "Pending"
    if fault == "changed":
        read["ACL_RULE"][WEB4]["PACKET_ACTION"] = "DROP"
    if fault == "stale":
        state["rules"]["SECRET"] = {"status": "Active"}
    if fault == "missing":
        del state["rules"][WEB4]
    if fault == "wrong-port":
        read["ACL_TABLE"]["WEB4"]["ports"] = ["Ethernet20"]
    if fault == "unexpected":
        read["ACL_RULE"]["WEB4|SECRET"] = dict(read["ACL_RULE"][WEB4], priority="9")
    report = check_sonic_acl(SONIC, json.dumps(sample))
    assert not report["passed_known_checks"] and not report["forwarding_verified"]
    assert "WEB4" not in json.dumps(report) and "SECRET" not in json.dumps(report)


def test_cli_requires_complete_observations_and_sets_failure_exit_status(
    monkeypatch, capsys, tmp_path
):
    def command(path):
        monkeypatch.setattr(
            sys,
            "argv",
            ["rosetta", "check-sonic-acl", str(FILES / "sonic.json"), "--status", str(path)],
        )
        main()

    command(TRIAL)
    assert json.loads(capsys.readouterr().out)["passed_known_checks"]
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(HIGH))
    with pytest.raises(SystemExit) as exc:
        command(path)
    assert exc.value.code == 1
    failed = json.loads(capsys.readouterr().out)
    assert failed["rules"]["not_active"] == failed["rules"]["changed"] == 6
    path.write_text('{"state_db":{},"state_db":"private-value"}')
    with pytest.raises(SystemExit) as exc:
        command(path)
    assert exc.value.code == 2
    assert "private-value" not in capsys.readouterr().err


@pytest.mark.parametrize(
    "change", ["rule_name", "rank", "description", "mixed", "hidden", "unbound"]
)
def test_unrepresentable_sonic_native_details_stay_native(change):
    raw = json.loads(SONIC)
    if change == "rule_name":
        raw["ACL_RULE"]["WEB4|OTHER"] = raw["ACL_RULE"].pop(WEB4)
    if change == "rank":
        raw["ACL_RULE"][WEB4]["priority"] = "100"
    if change == "description":
        raw["ACL_TABLE"]["WEB4"]["policy_desc"] = "preserve this"
    if change == "mixed":
        raw["ACL_RULE"]["WEB6|RULE_10"]["IP_PROTOCOL"] = "6"
    if change == "hidden":
        raw["ACL_RULE"][WEB4]["TCP_FLAGS"] = "2/2"
    if change == "unbound":
        del raw["PORT"]
    with pytest.raises(ConfigError):
        to_openconfig(parse("sonic", json.dumps(raw)), platform="sonic")


def test_vyos_repeated_reads_match_unattached_rules_after_both_commits():
    preflight.verify()
    result = json.loads((FIXTURES / "captures/vyos/acl-review/observations.json").read_text())
    assert result["candidate_sha256"] == INPUTS["acl_review"]
    assert result["baseline"] == {"selected": [], "unknown": 0}
    expected = to_openconfig(
        parse("ios", (FILES / "ios-definitions.cfg").read_text()), platform="ios"
    )
    for key, count in (("ipv4", 11), ("ipv6", 22)):
        stage = result["phases"][key]
        assert stage["commit"] == "prompt" and stage["set"] == ["prompt"] * 11
        assert stage["immediate"] == stage["repeat"]
        read = stage["repeat"]
        assert read["unknown"] == 0 and len(read["selected"]) == count
        data = to_openconfig(parse("vyos", "\n".join(read["selected"]) + "\n"), platform="vyos")
        root = "openconfig-acl:acl"
        assert set(data) == {root} and set(data[root]) == {"acl-sets"}
        assert (
            data[root]["acl-sets"]["acl-set"]
            == expected[root]["acl-sets"]["acl-set"][: count // 11]
        )
