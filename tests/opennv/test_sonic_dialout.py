"""Exercise stored shapes, recipient identity, timer units and lossless native key styles."""

import json
from pathlib import Path

import pytest

from lab.sonic.export_campaign import safe_fixture
from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.openconfig import to_openconfig
from opennv_rosetta.sonic_paths import validate as validate_paths

BASE = Path(__file__).resolve().parents[2]
PLAN = json.loads((BASE / "lab/sonic/campaign-telemetry-20.json").read_text())
CASES = {row["id"]: row for row in json.loads((BASE / "fixtures/research/sonic.json").read_text())}
TABLE = "TELEMETRY_CLIENT"
DIAL = "sonic-dialout"


def native(rows):
    return json.dumps({TABLE: rows})


def sample():
    return json.loads(CASES["sonic-dialout-periodic"]["native"])[TABLE]


@pytest.mark.parametrize("case_id", PLAN["source_fixture_ids"])
def test_native_and_model_forms(case_id):
    row = CASES[case_id]
    raw = row["native"]
    result = validate_paths(raw)
    assert result.unverified_tables == result.unverified_fields == result.invalid_fields == 0
    doc = parse("sonic", raw)
    rendered = translate("sonic", doc)
    assert json.loads(rendered) == safe_fixture(row)
    assert parse("sonic", rendered) == doc
    assert merge(doc, doc) == doc
    report = check_device("sonic", raw, readback=rendered)
    assert report.comparison in {"identical", "equivalent-model"} and report.readback.round_trip
    with pytest.raises(ConfigError):
        translate("eos", doc)
    with pytest.raises(ConfigError):
        to_openconfig(doc, platform="sonic")


@pytest.mark.parametrize("group_sep", ["|", "_"])
@pytest.mark.parametrize("sub_sep", ["|", "_"])
def test_row_spelling_does_not_change_receiver_order_or_units(group_sep, sub_sep):
    rows = sample()
    rows["DestinationGroup" + group_sep + "east"] = rows.pop("DestinationGroup|east")
    rows["Subscription" + sub_sep + "port_stats"] = rows.pop("Subscription|port_stats")
    doc = parse("sonic", native(rows))
    cfg = doc[ROOT][DIAL]
    assert cfg["global"] == {
        "source-address": "192.0.2.12",
        "encoding": "JSON_IETF",
        "retry-interval": "30",
        "unidirectional": True,
    }
    assert cfg["destination-group"][0]["dialout-receiver"] == [
        {"address": "192.0.2.40", "port": 8081},
        {"address": "192.0.2.41", "port": 8081},
    ]
    sub = cfg["subscription"][0]
    assert sub["report-interval"] == "5000"
    assert sub["path"] == ["COUNTERS/Ethernet*", "COUNTERS_PORT_NAME_MAP"]
    assert sub["name"] == "port_stats" and sub["destination-group"] == "east"
    assert json.loads(translate("sonic", doc))[TABLE] == rows
    code = "sonic-dialout-native-key-schema-review-required"
    assert (code in check_device("sonic", native(rows)).candidate.issues) == (
        "_" in (group_sep, sub_sep)
    )


@pytest.mark.parametrize("key", ["DestinationGroup|east", "Subscription|port_stats"])
def test_distinct_json_keys_must_not_alias_the_same_resource(key):
    rows = sample()
    rows[key.replace("|", "_")] = rows[key]
    with pytest.raises(ConfigError):
        parse("sonic", native(rows))


@pytest.mark.parametrize(
    ("key", "field", "value"),
    [
        ("Global", "encoding", "JSON"),
        ("Global", "retry_interval", "-1"),
        ("Global", "retry_interval", 30),
        ("Global", "retry_interval", "01"),
        ("Global", "retry_interval", "18446744073709551616"),
        ("Global", "unidirectional", True),
        ("Global", "unidirectional", "False"),
        ("Global", "src_ip", "192.0.2.0/24"),
        ("Global", "src_ip", "fe80::1%eth0"),
        ("DestinationGroup|east", "dst_addr", "192.0.2.40:001"),
        ("DestinationGroup|east", "dst_addr", "192.0.2.40:0"),
        ("DestinationGroup|east", "dst_addr", "192.0.2.40:65536"),
        ("DestinationGroup|east", "dst_addr", "[2001:db8::1]:80"),
        ("DestinationGroup|east", "dst_addr", "256.0.0.1:3000"),
        ("DestinationGroup|east", "dst_addr", "192.0.2.1:3000,192.0.2.1:3000"),
        ("DestinationGroup|east", "dst_addr", "192.0.2.40:801,"),
        ("DestinationGroup|east", "dst_addr", "PRIVATE_MARKER"),
        ("DestinationGroup|east", "dst_group", "east"),
        ("Subscription|port_stats", "dst_group", "eas"),
        ("Subscription|port_stats", "dst_group", "EAST"),
        ("Subscription|port_stats", "dst_group", "west"),
        ("Subscription|port_stats", "report_interval", True),
        ("Subscription|port_stats", "report_interval", 5000),
        ("Subscription|port_stats", "path_target", "COUNTERS"),
        ("Subscription|port_stats", "report_type", "hourly"),
        ("Subscription|port_stats", "paths", "COUNTERS/Ethernet0,,COUNTERS/Ethernet1"),
        ("Subscription|port_stats", "paths", "/interfaces/interface[name=invalid"),
        ("Subscription|port_stats", "paths", "A,A"),
        ("Subscription|port_stats", "paths", "A\nB"),
        ("Subscription|port_stats", "extra", "PRIVATE_MARKER"),
    ],
)
def test_bad_rows_fail_without_echoing_values(key, field, value):
    rows = sample()
    rows[key][field] = value
    with pytest.raises(ConfigError) as error:
        parse("sonic", native(rows))
    assert "PRIVATE_MARKER" not in str(error.value)


@pytest.mark.parametrize(
    "key", ["global", "DestinationGroup", "DestinationGroup||east", "Subscription|", "Unknown|row"]
)
def test_ambiguous_key(key):
    with pytest.raises(ConfigError):
        parse("sonic", native({key: {"dst_addr": "192.0.2.4:50051"}}))


def test_receiver_reordering_changes_failover_and_needs_a_full_review():
    before = sample()
    other = sample()
    other["DestinationGroup|east"]["dst_addr"] = "192.0.2.41:8081,192.0.2.40:8081"
    assert check_device("sonic", native(before), readback=native(other)).comparison == "different"
    with pytest.raises(ConfigError):
        merge(parse("sonic", native(before)), parse("sonic", native(other)))


def test_extremes_are_retained_and_marked_for_review():
    rows = sample()
    rows["Global"]["retry_interval"] = "18446744073709551615"
    rows["Subscription|port_stats"]["report_interval"] = "0"
    cfg = parse("sonic", native(rows))
    assert json.loads(translate("sonic", cfg))[TABLE] == rows
    assert (
        "sonic-dialout-interval-review-required"
        in check_device("sonic", native(rows)).candidate.issues
    )
    cfg[ROOT][DIAL]["subscription"][0]["report-interval"] = 0
    with pytest.raises(ConfigError):
        validate(cfg)


@pytest.mark.parametrize(
    ("case_id", "flag"),
    [
        ("sonic-dialout-once", "sonic-dialout-configuration-data-exposure-review-required"),
        ("sonic-dialout-source-v6", "sonic-dialout-client-forces-json-ietf"),
        ("sonic-dialout-source-v6", "sonic-dialout-client-forces-unidirectional"),
        ("sonic-dialout-once", "sonic-dialout-once-not-implemented-by-pinned-client"),
        ("sonic-dialout-defaults", "sonic-dialout-report-type-default-unverified"),
        ("sonic-client-grpc-insecure", "sonic-grpc-client-plaintext-review-required"),
        ("sonic-client-grpc-unsupported", "sonic-grpc-client-ycabled-auth-level-unsupported"),
        (
            "sonic-hft-insecure-endpoint-review",
            "sonic-high-frequency-telemetry-insecure-endpoint-review-required",
        ),
    ],
)
def test_review_codes(case_id, flag):
    assert flag in check_device("sonic", CASES[case_id]["native"]).candidate.issues


def test_documented_example_is_the_input_seen_by_the_guest():
    source = (BASE / "examples/sonic-telemetry-client.json").read_text()
    assert json.loads(source) == safe_fixture(CASES["sonic-dialout-periodic"])
    rendered = translate("sonic", parse("sonic", source))
    result = check_device("sonic", source, readback=rendered)
    assert result.comparison == "equivalent-model"
    assert "sonic-dialout-collector-and-data-delivery-unverified" in result.candidate.issues


def test_combined_tables_and_omitted_defaults():
    source = {}
    for case_id in (
        "sonic-dialout-defaults",
        "sonic-client-gnmi-certs",
        "sonic-client-grpc-server",
        "sonic-hft-port-basic",
    ):
        source.update(json.loads(CASES[case_id]["native"]))
    doc = parse("sonic", json.dumps(source))
    cfg = doc[ROOT][DIAL]
    assert "global" not in cfg
    assert not {"report-interval", "report-type"} & cfg["subscription"][0].keys()
    assert json.loads(translate("sonic", doc)) == source
