"""Replay the control-plane evidence for native SONiC ingress ACLs without Docker."""

import hashlib
import ipaddress
import json
import sys
from pathlib import Path

import pytest

from lab.sonic.acl_redirect import run
from opennv_rosetta import ConfigError, check_device, check_sonic_redirect, parse, translate
from opennv_rosetta.cli import main

FOLDER = Path(__file__).parents[2] / "fixtures/captures/sonic/acl-redirect"
CASES = json.loads(run.PLAN.read_text())["policies"]
V4 = ("192.0.2.1", "192.0.2.5")
V6 = ("2001:db8:1::1", "2001:db8:2::1")
ORIGINAL = {
    "boot.sh": "a42e6ca57e238179b5dacf077f2427d7abaec4eefba0307059b3409d5a06128f",
    "cases.json": "2ddd2eb72dde450f87f2d5a27e9827169be268f425d3ce5f3269a0ec08df185c",
    "guest.py": "e9312c11ef67db197d45903a5a5bc296ef277bf3a52e7762cac200294ba5bcd4",
    "run.py": "2be088eb33d56a36e7258a510819ef323265dd112111b22106c52d7a84e97961",
}


def capture(name):
    return json.loads((FOLDER / f"{name}.json").read_text())


def neighbor(step, record, oid):
    obj = step["next_hops"][oid]
    assert obj["TYPE"] == "SAI_NEXT_HOP_TYPE_IP"
    port = record["routed_ports"][obj["ROUTER_INTERFACE_ID"]]
    return obj["IP"], port


def check_fields(row, entry, step, version):
    # Compare the native selectors to virtual ASIC masks independently of the parser.
    matches = {}
    for key, value in row.items():
        if key in {"SRC_IP", "DST_IP", "SRC_IPV6", "DST_IPV6"}:
            network = ipaddress.ip_network(value)
            assert network.version == version
            matches["FIELD_" + key] = f"{network.network_address}&mask:{network.netmask}"
        elif key in {"NEXT_HEADER", "IP_PROTOCOL"}:
            field = "FIELD_IP_PROTOCOL" if version == 4 else "FIELD_IPV6_NEXT_HEADER"
            matches[field] = value + "&mask:0xff"
        elif key == "L4_DST_PORT":
            matches["FIELD_L4_DST_PORT"] = value + "&mask:0xffff"
        elif key == "L4_DST_PORT_RANGE":
            reference = entry["FIELD_ACL_RANGE_TYPE"]
            assert reference.startswith("1:oid:") and step["ranges"][reference[2:]] == {
                "LIMIT": value.replace("-", ","),
                "TYPE": "SAI_ACL_RANGE_TYPE_L4_DST_PORT_RANGE",
            }
            matches["FIELD_ACL_RANGE_TYPE"] = reference
        else:
            assert key in ("priority", "REDIRECT_ACTION", "PACKET_ACTION")
    assert matches == {k: v for k, v in entry.items() if k.startswith("FIELD_")}
    assert entry["ADMIN_STATE"] == "true" and entry["PRIORITY"] == row["priority"]
    assert entry["ACTION_COUNTER"].startswith("oid:0x")


def check_step(record, step, tables, inactive):
    label = step["step"]
    expected = CASES[step["case"]]
    assert step["readback"] == expected
    native = json.dumps(expected)
    model = parse("sonic", native)
    assert json.loads(translate("sonic", model)) == step["readback"]
    # Matching saved configuration also occurs with no actual ACL entries.
    assert check_device("sonic", native, readback=json.dumps(step["readback"])).comparison in {
        "identical",
        "equivalent-model",
    }
    assert step["rule_status"] == dict.fromkeys(
        expected["ACL_RULE"], "Inactive" if inactive else "Active"
    )
    entries = step["entries"]
    if inactive:
        assert not entries
        return
    assert len(entries) == len(expected["ACL_RULE"])
    checked = set()
    for key, row in expected["ACL_RULE"].items():
        version = int(key.split("|")[0][-1])
        addresses = V4 if version == 4 else V6
        family_keys = (
            {"FIELD_SRC_IP", "FIELD_DST_IP"}
            if version == 4
            else {"FIELD_SRC_IPV6", "FIELD_DST_IPV6"}
        )
        [(oid, entry)] = [
            (oid, e)
            for oid, e in entries.items()
            if e["PRIORITY"] == row["priority"] and family_keys.intersection(e)
        ]
        assert oid not in checked
        checked.add(oid)
        check_fields(row, entry, step, version)
        assert tables.setdefault(version, entry["TABLE_ID"]) == entry["TABLE_ID"]
        actions = {
            k: v for k, v in entry.items() if k.startswith("ACTION_") and k != "ACTION_COUNTER"
        }
        if key.endswith("|DENY"):
            assert actions == {"ACTION_PACKET_ACTION": "SAI_PACKET_ACTION_DROP"}
            continue
        assert set(actions) == {"ACTION_REDIRECT"}
        redirect = actions["ACTION_REDIRECT"]
        if label == "port":
            assert redirect == record["ports"]["Ethernet8"]
        elif step["case"] == "group":
            members = [
                v["NEXT_HOP_ID"]
                for v in step["groups"].values()
                if v["NEXT_HOP_GROUP_ID"] == redirect
            ]
            expected_members = [(addresses[1], record["ports"]["Ethernet8"])]
            if label != "group-member-down":
                expected_members.append((addresses[0], record["ports"]["Ethernet4"]))
            assert sorted(neighbor(step, record, k) for k in members) == sorted(expected_members)
        else:
            ix = 1 if label == "datagram" else 0
            assert neighbor(step, record, redirect) == (
                addresses[ix],
                record["ports"][("Ethernet4", "Ethernet8")[ix]],
            )
    assert checked == set(entries)


@pytest.mark.parametrize("name", ["unlinked", "linked"])
def test_native_acl_installation_reapply_and_removal(name):
    report = capture(name)
    linked = name == "linked"
    assert (
        report["image_config_id"] == run.IMAGE
        and report["archive_sha256"] == run.PIN["artifact_sha256"]
    )
    assert report["source_revision"] == run.PIN["source_revision"]
    assert report["network"] == "none" and report["removed"] is True
    assert report["tap"] is linked and report["forwarding_tested"] is False
    assert report["inputs_sha256"] == (run.digests() if linked else ORIGINAL)
    assert hashlib.sha256(run.PLAN.read_bytes()).hexdigest() == ORIGINAL["cases.json"]
    record = report["observation"]
    assert set(record["ports"]) == {"Ethernet0", "Ethernet4", "Ethernet8", "Ethernet12"}
    assert len(set(record["ports"].values())) == 4
    assert record["oper"] == dict.fromkeys(record["ports"], "up" if linked else "down")
    assert record["table_status"] == {"EXTRANET4": "Active", "EXTRANET6": "Active"}
    assert {p for p, v in record["ingress"].items() if v} == {"Ethernet0"}
    assert len(record["members"]) == 2
    assert {m["ACL_TABLE_GROUP_ID"] for m in record["members"].values()} == {
        record["ingress"]["Ethernet0"]
    }
    assert len(record["stages"]) == 2 and set(record["stages"].values()) == {
        "SAI_ACL_STAGE_INGRESS"
    }
    assert {m["ACL_TABLE_ID"] for m in record["members"].values()} == set(record["stages"])
    sequence = [
        "before-neighbors",
        "neighbors-learned",
        "rules-reapplied",
        "neighbors-removed",
        "neighbors-restored",
        "resolved",
        "compat",
        "port",
        "compat-protocol",
        "service",
        "group",
    ]
    if linked:
        sequence += ["group-member-down", "group-member-up"]
    sequence.append("datagram")
    assert [step["step"] for step in record["steps"]] == sequence
    steps = {step["step"]: step for step in record["steps"]}
    first = steps["before-neighbors"]
    assert not first["neighbors"] and not first["next_hops"]
    assert not steps["neighbors-removed"]["neighbors"]
    assert [step["case"] for step in record["steps"][:5]] == ["single"] * 5
    for label in ("neighbors-learned", "rules-reapplied", "neighbors-restored"):
        assert steps[label]["neighbors"] == ["NEIGH_TABLE:Ethernet4:" + ip for ip in (V4[0], V6[0])]
    assert len(steps["group"]["neighbors"]) == 4
    if linked:
        assert steps["group-member-down"]["oper"] == record["oper"] | {"Ethernet4": "down"}
        assert steps["group-member-up"]["oper"] == record["oper"]
    inactive = {"before-neighbors", "neighbors-learned"}
    if not linked:
        inactive.add("group")
    tables = {}
    for label, step in steps.items():
        check_step(record, step, tables, label in inactive)
    assert set(tables.values()) == set(record["stages"])
    assert record["removed"] == {
        "bindings": 0,
        "config": 0,
        "rules": 0,
        "status": 0,
        "tables": 0,
        "ingress": {
            "Ethernet0": "oid:0x0",
            "Ethernet4": None,
            "Ethernet8": None,
            "Ethernet12": None,
        },
    }


def snapshot(label):
    record = capture("linked")["observation"]
    selected = next(s for s in record["steps"] if s["step"] == label)
    return {
        "table_status": record["table_status"],
        **{k: selected[k] for k in ("readback", "rule_status", "oper", "neighbors")},
    }


@pytest.mark.parametrize(
    ("label", "issues"),
    [
        ("before-neighbors", {"next-hop-not-confirmed", "rule-not-confirmed-active"}),
        ("neighbors-learned", {"rule-not-confirmed-active"}),
        ("rules-reapplied", set()),
        ("neighbors-removed", {"next-hop-not-confirmed"}),
        ("neighbors-restored", set()),
        ("resolved", set()),
        ("compat", set()),
        ("port", set()),
        ("compat-protocol", set()),
        ("service", set()),
        ("group", set()),
        ("group-member-down", {"egress-not-confirmed-up"}),
        ("group-member-up", set()),
        ("datagram", set()),
    ],
)
def test_offline_status_checker_uses_live_rule_and_path_evidence(label, issues):
    result = check_sonic_redirect(json.dumps(snapshot(label)))
    assert result["passed_known_checks"] is (not issues)
    assert result["redirects"] == 2 and not result["forwarding_verified"]
    assert {f["issue"] for f in result["findings"]} == issues
    assert not any(
        v in json.dumps(result) for v in ("EXTRANET", "PARTNER", "192.0.2", "Ethernet", "2001:db8")
    )


@pytest.mark.parametrize(
    ("key", "value", "issue"),
    [
        ("oper", {}, "ingress-not-confirmed-up"),
        ("table_status", {}, "table-not-confirmed-active"),
        ("rule_status", {"EXTRANET4|OLD": "Active"}, "unexpected-rule-status"),
        ("neighbors", ["NEIGH_TABLE:Ethernet8:192.0.2.1"], "next-hop-not-confirmed"),
    ],
)
def test_missing_or_stale_observations_do_not_pass(key, value, issue):
    sample = snapshot("rules-reapplied")
    sample[key] = value
    result = check_sonic_redirect(json.dumps(sample))
    assert not result["passed_known_checks"] and issue in {f["issue"] for f in result["findings"]}


def test_unqualified_neighbor_needs_a_unique_interface_and_port_redirect_does_not_need_arp():
    sample = snapshot("resolved")
    sample["neighbors"].append("NEIGH_TABLE:Ethernet8:192.0.2.1")
    result = check_sonic_redirect(json.dumps(sample))
    assert result["findings"] == [{"table": 1, "priority": 2020, "issue": "next-hop-not-confirmed"}]
    sample = snapshot("port")
    sample["neighbors"] = []
    assert check_sonic_redirect(json.dumps(sample))["passed_known_checks"]
    del sample["oper"]["Ethernet8"]
    assert not check_sonic_redirect(json.dumps(sample))["passed_known_checks"]


def test_missing_lower_priority_drop_is_a_failed_check():
    sample = snapshot("service")
    del sample["rule_status"]["EXTRANET6|DENY"]
    result = check_sonic_redirect(json.dumps(sample))
    assert result["findings"] == [
        {"table": 2, "priority": 100, "issue": "rule-not-confirmed-active"}
    ]


@pytest.mark.parametrize(
    ("key", "bad"),
    [
        ("readback", None),
        ("readback", {"PORT": {}}),
        ("oper", []),
        ("oper", {"Ethernet0": True}),
        ("table_status", None),
        ("rule_status", {"EXTRANET4|PARTNER": []}),
        ("neighbors", "PRIVATE"),
        ("neighbors", ["NEIGH_TABLE:Ethernet0:PRIVATE"]),
        ("neighbors", ["PRIVATE"]),
        ("neighbors", ["NEIGH_TABLE:Ethernet0:192.0.2.5"] * 2),
        ("unknown", "PRIVATE"),
    ],
)
def test_malformed_observation_fails_without_echoing_data(key, bad):
    with pytest.raises(ConfigError, match="^Invalid SONiC redirect observation$"):
        check_sonic_redirect(json.dumps(snapshot("rules-reapplied") | {key: bad}))


@pytest.mark.parametrize("label", ["neighbors-learned", "neighbors-removed", "rules-reapplied"])
def test_cli_examples_are_projections_of_the_captured_trial(label, monkeypatch, capsys):
    path = FOLDER.parents[3] / "examples" / f"sonic-redirect-{label}.json"
    assert json.loads(path.read_text()) == snapshot(label)
    monkeypatch.setattr(sys, "argv", ["rosetta", "check-sonic-redirect", str(path)])
    if label == "rules-reapplied":
        main()
    else:
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == 1
    assert json.loads(capsys.readouterr().out) == check_sonic_redirect(path.read_text())


def test_cli_invalid_file_is_private(tmp_path, monkeypatch, capsys):
    p = tmp_path / "PRIVATE"
    p.write_text('{"PRIVATE":1,"PRIVATE":2}')
    monkeypatch.setattr(sys, "argv", ["rosetta", "check-sonic-redirect", str(p)])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2 and "PRIVATE" not in capsys.readouterr().err


@pytest.mark.parametrize("linked", [True, False])
def test_runner_verifies_isolation_and_exact_virtual_device_before_start(linked):
    boot = (run.BASE / "boot.sh").read_text()
    tun = {
        "PathOnHost": "/dev/net/tun",
        "PathInContainer": "/dev/net/tun",
        "CgroupPermissions": "rw",
    }
    host = {
        "NetworkMode": "none",
        "Privileged": False,
        "Binds": [],
        "PortBindings": {},
        "Devices": [tun] if linked else [],
        "SecurityOpt": ["no-new-privileges"],
        "CapAdd": ["NET_ADMIN"],
        "NanoCpus": 1_000_000_000,
        "PidsLimit": 400,
        "Memory": 3 * 1024**3,
        "MemorySwap": 3 * 1024**3,
    }
    row = {
        "Image": run.IMAGE,
        "State": {"Status": "created"},
        "HostConfig": host,
        "Mounts": [],
        "Config": {"Entrypoint": ["/bin/bash"], "Cmd": ["-ec", boot]},
    }
    run.verify(row, boot, linked)
    for change in (
        {"NetworkMode": "host"},
        {"Binds": ["private"]},
        {"CapAdd": ["SYS_ADMIN"]},
        {"Devices": [tun | {"PathOnHost": "/dev/other"}]},
        {"Privileged": True},
        {"SecurityOpt": []},
        {"NanoCpus": 2_000_000_000},
    ):
        with pytest.raises(ValueError):
            run.verify(row | {"HostConfig": host | change}, boot, linked)
    with pytest.raises(ValueError):
        run.verify(row, boot, not linked)
    assert run.inputs()["policies"] == CASES
