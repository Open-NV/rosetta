import json

import pytest

from opennv_rosetta.device_check import check_device
from opennv_rosetta.model import ROOT, ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate
from opennv_rosetta.sonic_switching import Projection

FIXTURE = json.dumps(
    {
        "STP": {"GLOBAL": {"mode": "pvst", "priority": "4096"}},
        "STP_PORT": {
            "Ethernet0": {
                "enabled": "true",
                "portfast": "true",
                "bpdu_guard": "true",
                "bpdu_guard_do_disable": "true",
            }
        },
    }
)


def test_stp_typed_round_trip():
    candidate = parse("sonic", FIXTURE)
    device = candidate[ROOT]
    assert device["sonic-switching"]["global"] == {"mode": "pvst", "priority": 4096}
    rendered = translate("sonic", candidate)
    assert parse("sonic", rendered)[ROOT]["sonic-switching"] == device["sonic-switching"]


@pytest.mark.parametrize(
    "text",
    [
        '{"STP":{"GLOBAL":{"mode":"rapid-pvst","mode":"pvst"}}}',
        '{"STP_PORT":{"Ethernet0":{"surprise":"true"}}}',
        '{"STP_PORT":{"Ethernet0":{"bpdu_guard":"yes"}}}',
        '{"STP":{"GLOBAL":{"mode":"rstp"}}}',
        '{"STP":{"GLOBAL":{"priority":"4096"}}}',
        '{"MCLAG_INTERFACE":{"4096|PortChannel8":{"if_type":"PortChannel"}}}',
    ],
)
def test_invalid_stp_rejected(text):
    with pytest.raises(ConfigError):
        parse("sonic", text)


def test_edge_guard_round_trip_and_mutation():
    candidate = parse("sonic", FIXTURE)
    port = candidate[ROOT]["sonic-switching"]["port"][0]
    assert port["bpdu-guard"] and port["bpdu-guard-do-disable"] and port["portfast"]
    port["bpdu-guard"] = False
    rendered = translate("sonic", candidate)
    assert '"bpdu_guard": "false"' in rendered


def test_duplicate_native_stp_row_rejected():
    class Statement:
        parents = ("STP_PORT",)
        command = "Ethernet0"
        fields = {"bpdu_guard": "true"}

    projection = Projection("sonic")
    assert projection.consume(Statement())
    with pytest.raises(ConfigError, match="Duplicate"):
        projection.consume(Statement())


def test_closed_world_reports_unresolved_stp_port():
    from opennv_rosetta.references import check_references

    candidate = parse("sonic", FIXTURE)
    issues = check_references(candidate)
    assert any(issue.code == "sonic-stp-port" for issue in issues)


MCLAG_FDB = json.dumps(
    {
        "FDB_SYNC": {"global": {"mac_sync_mode": "fpm"}},
        "MCLAG_DOMAIN": {
            "17": {
                "source_ip": "192.0.2.1",
                "peer_ip": "192.0.2.2",
                "peer_link": "PortChannel100",
                "keepalive_interval": "2",
                "session_timeout": "20",
            }
        },
        "MCLAG_INTERFACE": {"17|PortChannel20": {"if_type": "PortChannel"}},
    }
)


def test_fdb_sync_and_mclag_round_trip_and_review_flag():
    candidate = parse("sonic", MCLAG_FDB)
    switching = candidate[ROOT]["sonic-switching"]
    assert switching["fdb-sync-mode"] == "fpm"
    assert switching["mclag-domain"][0]["source-address"] == "192.0.2.1"
    assert switching["mclag-member"][0]["interface"] == "PortChannel20"
    rendered = translate("sonic", candidate)
    assert parse("sonic", rendered)[ROOT]["sonic-switching"] == switching
    checked = check_device("sonic", MCLAG_FDB)
    assert "sonic-mclag-peer-and-dual-active-review-required" in checked.candidate.issues
    assert "sonic-fdb-sync-transport-review-required" in checked.candidate.issues
    assert {i.code for i in checked.candidate.unresolved} >= {
        "sonic-mclag-peer-link",
        "sonic-mclag-portchannel",
    }


@pytest.mark.parametrize(
    "text",
    [
        '{"FDB_SYNC":{"global":{"mac_sync_mode":"bad"}}}',
        '{"MCLAG_DOMAIN":{"17":{"source_ip":"192.0.2.1","peer_ip":"192.0.2.1","peer_link":"PortChannel100","keepalive_interval":"2","session_timeout":"20"}}}',
        '{"MCLAG_DOMAIN":{"17":{"source_ip":"192.0.2.1","peer_ip":"192.0.2.2","peer_link":"PortChannel100","keepalive_interval":"10","session_timeout":"20"}}}',
        '{"MCLAG_DOMAIN":{"17":{"source_ip":"192.0.2.1","peer_ip":"192.0.2.2","peer_link":"PortChannel100","keepalive_interval":"2","session_timeout":"20"},"18":{"source_ip":"192.0.2.3","peer_ip":"192.0.2.4","peer_link":"PortChannel101","keepalive_interval":"2","session_timeout":"20"}}}',
        '{"MCLAG_INTERFACE":{"17|PortChannel20":{"if_type":"PortChannel"},"18|PortChannel20":{"if_type":"PortChannel"}}}',
    ],
)
def test_fdb_and_mclag_invalid_or_conflicting_config_rejected(text):
    with pytest.raises(ConfigError):
        parse("sonic", text)


@pytest.mark.parametrize(
    "peer",
    [
        {
            "PORTCHANNEL": {
                "PortChannel2001": {
                    "admin_status": "up",
                    "lacp_key": "auto",
                    "min_links": "1",
                    "mode": "trunk",
                },
                "PortChannel2002": {
                    "admin_status": "up",
                    "lacp_key": "201",
                    "min_links": "1",
                    "mode": "trunk",
                },
            },
            "PORTCHANNEL_MEMBER": {
                "PortChannel2001|Ethernet16": {},
                "PortChannel2001|Ethernet20": {},
                "PortChannel2002|Ethernet24": {},
                "PortChannel2002|Ethernet28": {},
            },
            "MCLAG_DOMAIN": {
                "301": {
                    "source_ip": "192.0.2.11",
                    "peer_ip": "192.0.2.12",
                    "peer_link": "PortChannel2001",
                    "keepalive_interval": "1",
                    "session_timeout": "30",
                }
            },
            "MCLAG_INTERFACE": {"301|PortChannel2002": {"if_type": "PortChannel"}},
        },
        {
            "PORTCHANNEL": {
                "PortChannel2001": {
                    "admin_status": "up",
                    "lacp_key": "auto",
                    "min_links": "1",
                    "mode": "trunk",
                },
                "PortChannel2002": {
                    "admin_status": "up",
                    "lacp_key": "201",
                    "min_links": "1",
                    "mode": "trunk",
                },
            },
            "PORTCHANNEL_MEMBER": {
                "PortChannel2001|Ethernet16": {},
                "PortChannel2001|Ethernet20": {},
                "PortChannel2002|Ethernet24": {},
                "PortChannel2002|Ethernet28": {},
            },
            "MCLAG_DOMAIN": {
                "301": {
                    "source_ip": "192.0.2.12",
                    "peer_ip": "192.0.2.11",
                    "peer_link": "PortChannel2001",
                    "keepalive_interval": "1",
                    "session_timeout": "30",
                }
            },
            "MCLAG_INTERFACE": {"301|PortChannel2002": {"if_type": "PortChannel"}},
        },
    ],
)
def test_mclag_peer_redundancy_round_trip_and_references(peer):
    text = json.dumps(peer)
    candidate = parse("sonic", text)
    rendered = translate("sonic", candidate)
    assert json.loads(rendered) == peer
    interface_rows = candidate[ROOT]["interfaces"]["interface"]
    channels = {
        row["name"]: row["config"]
        for row in interface_rows
        if row["name"].startswith("PortChannel")
    }
    assert channels["PortChannel2001"]["sonic-portchannel"]["mode"] == "trunk"
    assert channels["PortChannel2002"]["sonic-portchannel"]["lacp-key"] == 201
    checked = check_device("sonic", text)
    assert "sonic-mclag-peer-and-dual-active-review-required" in checked.candidate.issues
    assert not {row.code for row in checked.candidate.unresolved} & {
        "sonic-mclag-peer-link",
        "sonic-mclag-domain",
        "sonic-mclag-portchannel",
        "sonic-mclag-member-links",
    }


@pytest.mark.parametrize("value", ["0", "65536", "01", "bad"])
def test_invalid_native_portchannel_lacp_key_rejected(value):
    native = {"PORTCHANNEL": {"PortChannel20": {"admin_status": "up", "lacp_key": value}}}
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(native))


def test_mclag_member_without_declared_channel_members_is_a_reference_issue():
    native = {
        "PORTCHANNEL": {
            "PortChannel20": {"admin_status": "up"},
            "PortChannel21": {"admin_status": "up"},
        },
        "MCLAG_DOMAIN": {
            "17": {
                "source_ip": "192.0.2.1",
                "peer_ip": "192.0.2.2",
                "peer_link": "PortChannel20",
                "keepalive_interval": "2",
                "session_timeout": "20",
            }
        },
        "MCLAG_INTERFACE": {"17|PortChannel21": {"if_type": "PortChannel"}},
    }
    checked = check_device("sonic", json.dumps(native))
    assert "sonic-mclag-member-links" in {row.code for row in checked.candidate.unresolved}


@pytest.mark.parametrize(
    ("mode", "key", "value"),
    [
        ("pvst", "edge_port", "true"),
        ("pvst", "link_type", "auto"),
        ("mst", "portfast", "true"),
        ("rapid-pvst", "enabled", "true"),
        ("mst", "link_type", "point_to_point"),
        ("mst", "enabled", True),
        ("mst", "enabled", 1),
        ("mst", "path_cost", 42),
        ("mst", "path_cost", "00020"),
        ("pvst", "priority", "241"),
    ],
)
def test_native_port_keeps_vendor_modes_and_string_encoding(mode, key, value):
    config = {"STP": {"GLOBAL": {"mode": mode}}, "STP_PORT": {"Ethernet0": {key: value}}}
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(config))


@pytest.mark.parametrize("kind", ["shared", "auto", "point-to-point"])
def test_mst_native_link_types_and_external_port_checks(kind):
    config = {
        "STP": {"GLOBAL": {"mode": "mst"}},
        "STP_PORT": {"Ethernet0": {"link_type": kind, "edge_port": "true", "priority": "0"}},
    }
    text = json.dumps(config)
    assert json.loads(translate("sonic", parse("sonic", text))) == config
    check = check_device("sonic", text)
    assert not check.passed_offline_checks
    assert any(r.code == "sonic-stp-port" for r in check.candidate.unresolved)


def test_aggregated_member_must_differ_from_its_peer_link():
    config = {
        "MCLAG_DOMAIN": {
            "1": {
                "source_ip": "192.0.2.1",
                "peer_ip": "192.0.2.2",
                "peer_link": "PortChannel40",
                "keepalive_interval": "2",
                "session_timeout": "6",
            }
        },
        "MCLAG_INTERFACE": {"1|PortChannel40": {"if_type": "PortChannel"}},
    }
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(config))


@pytest.mark.parametrize(
    "field,value",
    [("path-cost", 0), ("priority", 241), ("priority", "16"), ("link-type", "point_to_point")],
)
def test_invalid_edited_port_fails_before_render(field, value):
    candidate = parse("sonic", FIXTURE)
    candidate[ROOT]["sonic-switching"]["port"][0][field] = value
    with pytest.raises(ConfigError):
        translate("sonic", candidate)


def test_stp_global_mode_is_required_only_for_an_explicit_row():
    candidate = parse("sonic", FIXTURE)
    del candidate[ROOT]["sonic-switching"]["global"]["mode"]
    with pytest.raises(ConfigError):
        translate("sonic", candidate)
    del candidate[ROOT]["sonic-switching"]["global"]
    assert parse("sonic", translate("sonic", candidate)) == candidate


@pytest.mark.parametrize(
    "absent,issue",
    [
        ("PortChannel2001", "sonic-mclag-peer-member-links"),
        ("PortChannel2002", "sonic-mclag-member-links"),
    ],
)
def test_mclag_bundle_needs_ethernet_members(absent, issue):
    from pathlib import Path

    db = next(
        json.loads(r["native"])
        for r in json.loads(Path("fixtures/research/sonic.json").read_text())
        if r["id"] == "sonic-mclag-portchannel-peer-a"
    )
    db["PORTCHANNEL_MEMBER"] = {
        k: v for k, v in db["PORTCHANNEL_MEMBER"].items() if k.split("|")[0] != absent
    }
    candidate = check_device("sonic", json.dumps(db)).candidate
    assert candidate.round_trip
    assert {r.code for r in candidate.unresolved} == {issue, "sonic-portchannel-minimum-members"}


def test_portchannel_profile_rejects_physical_location_and_foreign_translation():
    from opennv_rosetta import validate

    model = parse("sonic", '{"PORTCHANNEL":{"PortChannel20":{"mode":"trunk","lacp_key":"auto"}}}')
    for platform in ["ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "eos", "vyos"]:
        with pytest.raises(ConfigError):
            translate(platform, model)
    interface = model[ROOT]["interfaces"]["interface"][0]
    interface["name"] = interface["config"]["name"] = "Ethernet0"
    with pytest.raises(ConfigError):
        validate(model)
