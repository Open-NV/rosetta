"""Controller examples, independently checked values and invalid substitutions."""

import csv
import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, controller, parse
from opennv_rosetta.cli import main

ROOT = Path(__file__).parents[2]
FOLDER = ROOT / "fixtures/controller/variants"
AIR = (FOLDER / "applications.cfg").read_text()
DATA = (FOLDER / "services.cfg").read_text()
JOINT = (FOLDER / "joint.cfg").read_text()


@pytest.mark.parametrize("name", ["applications", "services", "joint"])
def test_complete_controller_files_and_cli(name, monkeypatch, capsys):
    file = FOLDER / f"{name}.cfg"
    text = file.read_text()
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", text)
    actual = controller.parse(text)
    assert controller.parse(controller.render(actual)) == actual
    monkeypatch.setattr(sys, "argv", ["rosetta", "audit-controller", str(file)])
    main()
    out, err = capsys.readouterr()
    assert not err
    report = json.loads(out)
    assert report == controller.audit(text)
    assert report["sequences"] == 2
    assert report["attachments"] == report["policies"] == (2 if name == "joint" else 1)
    assert report["unresolved"] == []
    assert not any(
        v in out
        for v in ("SOUTH", "HUB", "NORTH", "BRANCHES", "192.0.2.", "443", "8443", "TRANSIT")
    )


def test_application_sets_classes_and_counters():
    obj = controller.parse(AIR)[controller.ROOT]
    assert obj["vpn-list"] == [{"name": "SERVICES", "vpn": v} for v in (10, 20)]
    assert obj["site-list"] == [{"name": "SOUTH", "site-id": v} for v in (701, 702)]
    assert obj["data-prefix-list"] == [
        {"name": "BRANCHES", "ip-prefix": v} for v in ("192.0.2.0/25", "192.0.2.128/25")
    ]
    (app,) = obj["policy"]
    assert app["default-sla-class"] == "GENERAL"
    assert app["sequence"] == [
        {
            "id": 5,
            "match": {
                "source-data-prefix-list": "BRANCHES",
                "protocol": 17,
                "destination-port": [{"first": 16384, "last": 32767}],
                "dscp": 46,
            },
            "action": {"count": "AUDIO", "log": True, "sla-class": "VOICE", "strict": True},
        },
        {
            "id": 15,
            "match": {
                "destination-ip": "198.51.100.0/24",
                "protocol": 6,
                "destination-port": [{"first": 443}],
                "plp": "low",
            },
            "action": {"sla-class": "GENERAL"},
        },
    ]


def test_typed_packet_filters_and_actions():
    (policy,) = controller.parse(DATA)[controller.ROOT]["policy"]
    assert policy["default-action"] == "accept"
    assert policy["sequence"] == [
        {
            "id": 10,
            "match": {
                "destination-data-prefix-list": "PRIVATE-WEB",
                "protocol": 6,
                "tcp": "syn",
                "source-port": [{"first": 1024, "last": 65535}],
                "destination-port": [{"first": 80}, {"first": 443}, {"first": 8443}],
                "packet-length": {"first": 40, "last": 1500},
            },
            "action": {"disposition": "accept", "count": "CONNECTIONS"},
        },
        {
            "id": 20,
            "match": {
                "source-ip": "198.51.100.0/24",
                "protocol": 17,
                "source-port": [{"first": 53}],
                "plp": "high",
                "dscp": 8,
                "packet-length": {"first": 512},
            },
            "action": {"disposition": "drop"},
        },
    ]


def test_control_and_data_directions_share_a_site():
    model = controller.parse(JOINT)[controller.ROOT]
    assert model["apply-policy"] == [
        {"site-list": "HUB", "kind": "control-policy", "name": "PREFER", "direction": "out"},
        {"site-list": "HUB", "kind": "data-policy", "name": "DNS", "direction": "from-tunnel"},
    ]
    assert [p["default-action"] for p in model["policy"]] == ["reject", "drop"]
    assert "default-drop-unmatched-traffic" in controller.audit(JOINT)["reviews"]


def test_missing_default_class_and_data_prefixes_are_visible():
    test = AIR.replace(
        "default-action sla-class GENERAL", "default-action sla-class PLACEHOLDER"
    ).replace("source-data-prefix-list BRANCHES", "source-data-prefix-list EXTERNAL")
    assert controller.audit(test)["unresolved"] == ["data-prefix-list", "sla-class"]
    assert controller.audit(
        DATA.replace(
            "destination-data-prefix-list PRIVATE-WEB", "destination-data-prefix-list REMOTE"
        )
    )["unresolved"] == ["data-prefix-list"]


@pytest.mark.parametrize(
    "start,old,new",
    [
        (AIR, "site-id 702", "site-id 701"),
        (AIR, "vpn 20", "vpn 512"),
        (AIR, "vpn 20", "site-id 20"),
        (AIR, "ip-prefix 192.0.2.128/25", "ip-prefix 192.0.2.129/25"),
        (AIR, "ip-prefix 192.0.2.128/25", "ip-prefix 192.0.2.0/25"),
        (AIR, "protocol 17", "tcp syn"),
        (AIR, "plp low", "plp normal"),
        (AIR, "dscp 46", "dscp 64"),
        (AIR, "dscp 46", "packet-length 64"),
        (AIR, "log\n", "log\n     log\n"),
        (AIR, "log\n", "sig\n"),
        (AIR, "sla-class VOICE strict", "sla-class VOICE strict strict"),
        (AIR, "default-action sla-class GENERAL", "default-action accept"),
        (DATA, "tcp syn", "tcp ack"),
        (DATA, "protocol 6", "protocol 17"),
        (DATA, "default-action accept", "default-action reject"),
        (DATA, "packet-length 512", "packet-length 1 2"),
        (DATA, "packet-length 40-1500", "packet-length 64-40"),
        (DATA, "packet-length 40-1500", "packet-length 0-65536"),
        (DATA, "packet-length 40-1500", "packet-length 512-512"),
        (DATA, "80 443 8443", "443 80 443"),
        (DATA, "80 443 8443", "443 80-90"),
        (DATA, "80 443 8443", "65536"),
        (DATA, "80 443 8443", "443-80"),
        (DATA, "80 443 8443", "80:90"),
        (DATA, "80 443 8443", "0443"),
        (DATA, "80 443 8443", "80-90-100"),
        (DATA, "80 443 8443", "-1"),
        (JOINT, "default-action reject", "default-action drop"),
        (
            JOINT,
            "data-policy DNS from-tunnel",
            "data-policy DNS all\n  data-policy DNS from-tunnel",
        ),
    ],
)
def test_invalid_policy_changes_fail_closed(start, old, new):
    assert old in start
    with pytest.raises(ConfigError):
        controller.parse(start.replace(old, new))


def test_multi_site_overlap_is_checked_by_id_and_direction():
    test = DATA.replace(" lists\n", " lists\n  site-list OTHER site-id 602\n").replace(
        "apply-policy\n", "apply-policy\n site-list OTHER data-policy EDGE-SERVICES all\n"
    )
    with pytest.raises(ConfigError):
        controller.parse(test)
    assert (
        controller.audit(
            test.replace("site-id 602\n  site-list NORTH", "site-id 603\n  site-list NORTH")
        )["attachments"]
        == 2
    )


@pytest.mark.parametrize("key,value", [("log", False), ("count", "A B"), ("strict", False)])
def test_direct_model_cannot_drop_flags(key, value):
    model = controller.parse(AIR)
    model[controller.ROOT]["policy"][0]["sequence"][0]["action"][key] = value
    with pytest.raises(ConfigError):
        controller.render(model)


def test_controller_ledger_excludes_edge_passes():
    with (ROOT / "inventory/case-review.csv").open() as handle:
        rows = [
            row for row in csv.DictReader(handle) if row["special_handling"] == "Controller policy"
        ]
    assert {row["id"] for row in rows} == {
        "iosxe-sdwan-controller-aar-policy",
        "iosxe-sdwan-controller-omp-preference",
        "iosxe-sdwan-policy-tag-count",
        "iosxe-sdwan-sig-action",
    }
    assert all(row["round_trip"] == row["offline_pass"] == "no" for row in rows)
