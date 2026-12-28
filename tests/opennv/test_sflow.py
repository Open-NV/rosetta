"""Tests for profile-specific sFlow projections."""

import json
from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.sflow import Projection, config_db, interface_lines, render, validate

ROOT = Path(__file__).parents[2]
PLATFORMS = {"ios", "eos", "nxos", "iosxr", "sonic", "vyos"}
CASES = [
    (path.stem, case)
    for path in (ROOT / "fixtures/research").glob("*.json")
    for case in json.loads(path.read_text())
    if case["feature"] == "sflow"
]


def project(profile, text):
    view = Projection(profile)
    for statement in inspect(profile, text).statements:
        view.consume(statement)
    return view.data()


def with_interfaces(profile, data):
    text = render(profile, data)
    if profile not in {"ios", "iosxr"}:
        return text
    for row in data.get("interface", []):
        lines = interface_lines(profile, row["name"], data)
        if lines:
            text += f"interface {row['name']}\n" + "".join(f" {line}\n" for line in lines)
    return text


@pytest.mark.parametrize("platform,case", [pytest.param(p, c, id=c["id"]) for p, c in CASES])
def test_existing_sflow_research_cases_are_typed(platform, case):
    assert platform in PLATFORMS
    data = project(platform, case["native"])
    assert data is not None and data["profile"] == platform
    validate(data)
    if platform == "sonic":
        cfg = config_db(data)
        assert json.loads(render(platform, data)) == cfg
        assert project(platform, json.dumps(cfg)) == data
    else:
        assert project(platform, with_interfaces(platform, data)) == data


def test_ios_interface_only_case_uses_interface_lines():
    case = next(c for p, c in CASES if c["id"] == "ios-c1000-sflow-interface-sampling")
    data = project("ios", case["native"])
    assert render("ios", data) == ""
    assert interface_lines("ios", "GigabitEthernet1/0/15", data) == [
        "sflow flow-sampling input id 1 rate 512 hdr-size 128",
        "sflow flow-sampling output id 1 rate 1024 hdr-size 256",
        "sflow counter-sampling id 1 interval 30",
    ]


def test_xr_interface_attachment_is_separate_from_global_maps():
    case = next(c for p, c in CASES if c["id"] == "iosxr-sflow-sampler")
    data = project("iosxr", case["native"])
    assert "interface HundredGigE0/0/0/3" not in render("iosxr", data)
    assert interface_lines("iosxr", "HundredGigE0/0/0/3", data) == [
        "flow datalinkframesection monitor-map LAB-SFLOW-MON sampler LAB-SFLOW-SAMP ingress"
    ]


def test_sonic_config_db_is_exact_and_profile_scoped():
    data = project(
        "sonic", next(c["native"] for p, c in CASES if c["id"] == "sonic-sflow-dual-collectors")
    )
    cfg = config_db(data)
    assert set(cfg) == {"SFLOW", "SFLOW_COLLECTOR"}
    assert cfg["SFLOW"]["global"]["admin_state"] == "up"
    assert cfg["SFLOW_COLLECTOR"]["lab6"]["collector_ip"] == "2001:db8::32"
    with pytest.raises(ConfigError):
        config_db({"profile": "ios", "agent-address": "192.0.2.1"})


@pytest.mark.parametrize(
    "profile,text",
    [
        ("ios", "sflow collector id 1 ip 192.0.2.1 port 0 datagram-size 1024\n"),
        (
            "ios",
            "interface GigabitEthernet1/0/1\n sflow flow-sampling input id 1 rate 128 hdr-size 64\n",
        ),
        ("eos", "sflow polling-interval 0\n"),
        ("nxos", "sflow collector-ip 192.0.2.999 vrf default\n"),
        ("vyos", "set system sflow server 192.0.2.1 port 0\n"),
    ],
)
def test_malformed_native_values_fail_closed(profile, text):
    with pytest.raises(ConfigError):
        project(profile, text)


def test_duplicate_and_cross_profile_candidate_data_fail_closed():
    with pytest.raises(ConfigError):
        project("eos", "sflow run\nsflow run\n")
    with pytest.raises(ConfigError):
        validate({"profile": "nxos", "agent-address": "192.0.2.1"})
    with pytest.raises(ConfigError):
        render("sonic", {"profile": "ios", "agent-address": "192.0.2.1"})


@pytest.mark.parametrize("platform,case", [pytest.param(p, c, id=c["id"]) for p, c in CASES])
def test_device_level_roundtrip_and_review(platform, case):
    from opennv_rosetta import check_device, parse, translate

    config = parse(platform, case["native"])
    assert parse(platform, translate(platform, config)) == config
    check = check_device(platform, case["native"])
    assert check.candidate.round_trip
    assert "sflow-export-and-sampling-review-required" in check.candidate.issues


def test_collector_references_in_fragments_and_full_configs():
    from opennv_rosetta import check_device

    fragments = {c["id"]: c["native"] for p, c in CASES if p == "ios"}
    port = fragments.pop("ios-c1000-sflow-interface-sampling")
    unresolved = check_device("ios", port).candidate.unresolved
    assert {i.code for i in unresolved} == {
        "sflow-input-collector",
        "sflow-output-collector",
        "sflow-counter-sampling-collector",
    }
    assert not check_device("ios", "".join(fragments.values()) + port).candidate.unresolved


@pytest.mark.parametrize("profile", ["eos", "nxos"])
def test_explicit_false_cannot_disappear(profile):
    with pytest.raises(ConfigError):
        validate({"profile": profile, "enabled": False})


@pytest.mark.parametrize(
    "profile,code",
    [
        ("nxos", "sflow-data-source"),
        ("iosxr", "sflow-exporter-source"),
        ("sonic", "sflow-session-port"),
        ("vyos", "sflow-interface"),
    ],
)
def test_unresolved_source_interface_references(profile, code):
    from opennv_rosetta import check_device

    assert any(
        item.code == code
        for platform, case in CASES
        if platform == profile
        for item in check_device(profile, case["native"]).candidate.unresolved
    )


@pytest.mark.parametrize(
    "platform, native",
    [
        (
            "ios",
            "interface Tunnel10\n ip address 192.0.2.1 255.255.255.252\n tunnel source Loopback0\n tunnel destination 198.51.100.2\n tunnel mode gre ip",
        ),
        (
            "iosxr",
            "interface MgmtEth0/RP0/CPU0/0\n vrf LAB-MGMT\n ipv4 address 192.0.2.10 255.255.255.0",
        ),
        ("iosxr", "interface Bundle-Ether10\n bundle minimum-active links 1"),
    ],
)
def test_unrelated_ports_are_not_checked_against_sflow_port_syntax(platform, native):
    from opennv_rosetta import ROOT, parse, translate

    cfg = parse(platform, native)
    assert "sflow" not in cfg[ROOT]
    assert parse(platform, translate(platform, cfg)) == cfg


@pytest.mark.parametrize(
    "table,key,fields",
    [
        ("SFLOW_COLLECTOR", "lab", {"name": "bad", "collector_ip": "192.0.2.1"}),
        ("SFLOW_SESSION", "Ethernet0", {"port": "Ethernet8", "sample_rate": "1024"}),
        ("SFLOW", "global", {"admin-state": "down", "admin_state": "up"}),
        ("SFLOW", "global", {"admin_state": []}),
        ("SFLOW_SESSION", "Ethernet0", {"sample_rate": 512}),
    ],
)
def test_native_field_aliases_and_type_changes_cannot_rewrite_rows(table, key, fields):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({table: {key: fields}}))
