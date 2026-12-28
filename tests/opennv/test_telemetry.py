from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate

ROOT = Path(__file__).resolve().parents[2]


def fixture_rows(profile):
    rows = json.loads((ROOT / "fixtures/research" / f"{profile}.json").read_text())
    return [
        row
        for row in rows
        if row["feature"] in {"telemetry", "gnmi-and-openconfig", "flow-telemetry"}
        and ("telemetry" in row["id"] or "gnmi" in row["id"])
        and row["id"]
        not in {
            "iosxr-telemetry-subscription",
            "iosxr-telemetry-event-driven",
            "nxos-telemetry-subscription",
        }
    ]


@pytest.mark.parametrize("profile", ["iosxe", "iosxr", "nxos", "eos"])
def test_documented_telemetry_examples_parse_and_roundtrip(profile):
    rows = fixture_rows(profile)
    assert rows
    for row in rows:
        candidate = parse(profile, row["native"])
        assert candidate["opennv-rosetta:device"]["telemetry"]["profile"] == profile
        rendered = translate(profile, candidate)
        assert parse(profile, rendered) == candidate


def test_iosxe_subscription_and_gnmi_are_independent():
    native = """gnxi server
telemetry ietf subscription 101
 encoding encode-kvgpb
 filter xpath /interfaces/interface
 source-address 192.0.2.1
 stream yang-push
 update-policy periodic 10000
 receiver ip address 192.0.2.70 57500 protocol grpc-tcp
"""
    candidate = parse("iosxe", native)
    telemetry = candidate["opennv-rosetta:device"]["telemetry"]
    assert telemetry["gnmi"] == {"server-enabled": True}
    assert telemetry["subscription"][0]["period-centiseconds"] == 10000
    assert parse("iosxe", translate("iosxe", candidate)) == candidate


@pytest.mark.parametrize(
    "native",
    [
        "telemetry ietf subscription 0\n",
        "telemetry ietf subscription 101\n receiver ip address 192.0.2.70 57500 protocol tcp\n",
        "telemetry ietf subscription 101\n filter xpath /../../username\n",
        "telemetry ietf subscription 101\n update-policy periodic 0\n",
        "gnxi server\ngnxi server\n",
        "telemetry ietf subscription 101\n encoding encode-kvgpb\n filter xpath /interfaces/interface\n source-address 192.0.2.1\n stream yang-push\n update-policy periodic 10000\n receiver ip address 192.0.2.70 57500 protocol grpc-tcp\ntelemetry ietf subscription 101\n",
    ],
)
def test_iosxe_rejects_malformed_or_duplicate_settings(native):
    with pytest.raises(ConfigError):
        parse("iosxe", native)


def test_iosxr_references_and_commit_roundtrip():
    native = """telemetry model-driven
 destination-group LAB-COLLECTOR
  address-family ipv4 192.0.2.250 port 50051
   encoding self-describing-gpb
   protocol grpc
 sensor-group LAB-CPU
  sensor-path Cisco-IOS-XR-wdsysmon-fd-oper:system-monitoring/cpu-utilization
 subscription LAB-CPU-STREAM
  sensor-group-id LAB-CPU sample-interval 30000
  destination-id LAB-COLLECTOR
  source-interface MgmtEth0/RP0/CPU0/0
commit
"""
    candidate = parse("iosxr", native)
    assert parse("iosxr", translate("iosxr", candidate)) == candidate


def test_iosxr_separate_destination_sensor_and_subscription_examples_compose():
    native = """telemetry model-driven
 destination-group LAB-COLLECTOR
  address-family ipv4 192.0.2.250 port 50051
   encoding self-describing-gpb
   protocol grpc
 sensor-group LAB-CPU
  sensor-path Cisco-IOS-XR-wdsysmon-fd-oper:system-monitoring/cpu-utilization
 subscription LAB-CPU-STREAM
  sensor-group-id LAB-CPU sample-interval 30000
  destination-id LAB-COLLECTOR
  source-interface MgmtEth0/RP0/CPU0/0
commit
"""
    candidate = parse("iosxr", native)
    assert parse("iosxr", translate("iosxr", candidate)) == candidate


@pytest.mark.parametrize(
    "native",
    [
        "telemetry model-driven\n subscription S\n  sensor-group-id MISSING sample-interval 30000\n  destination-id MISSING\ncommit\n",
        "telemetry model-driven\n sensor-group G\n  sensor-path ../../danger\ncommit\n",
        "grpc\n server LAB\n  services ssh\n  port 9340\n  vrf MGMT\ncommit\n",
        "telemetry model-driven\n destination-group C\n  address-family ipv4 192.0.2.1 port 65536\ncommit\n",
    ],
)
def test_iosxr_rejects_missing_references_and_invalid_values(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)


def test_iosxr_duplicate_named_groups_are_rejected():
    native = "telemetry model-driven\n sensor-group CPU\n  sensor-path /system/cpu\n sensor-group CPU\n  sensor-path /system/cpu\ncommit\n"
    with pytest.raises(ConfigError):
        parse("iosxr", native)


def test_iosxr_multiple_transaction_commits_are_not_collapsed():
    with pytest.raises(ConfigError):
        parse(
            "iosxr", "grpc\n server LAB\n  services gNMI\n  port 9340\n  vrf MGMT\ncommit\ncommit\n"
        )


def test_iosxr_empty_model_driven_transaction_is_rejected():
    with pytest.raises(ConfigError):
        parse("iosxr", "telemetry model-driven\ncommit\n")


def test_nxos_dialout_references_and_gnmi_features():
    native = """feature telemetry
feature grpc
feature openconfig
telemetry
 destination-group 33
  ip address 192.0.2.250 port 50051 protocol gRPC encoding GPB
 sensor-group 6
  data source YANG
  path Cisco-NX-OS-Syslog-oper:syslog/messages
 subscription 33
  snsr-grp 6 sample-interval 10000
  dst-grp 33
"""
    candidate = parse("nxos", native)
    device = candidate["opennv-rosetta:device"]
    assert device["system"]["config"]["nxos-feature"] == ["telemetry"]
    assert "telemetry-enabled" not in device["telemetry"]["gnmi"]
    with pytest.raises(ConfigError):
        parse("nxos", native.removeprefix("feature telemetry\n"))
    assert candidate["opennv-rosetta:device"]["telemetry"]["nxos-subscription"] == [
        {"id": 33, "sensor-id": 6, "sample-interval": 10000, "destination-id": 33}
    ]
    assert parse("nxos", translate("nxos", candidate)) == candidate


def test_nxos_gnmi_dialin_limit_has_documented_bounds():
    native = "feature grpc\ngrpc gnmi max-concurrent-call 16\n"
    candidate = parse("nxos", native)
    assert candidate["opennv-rosetta:device"]["telemetry"]["gnmi"]["max-concurrent-call"] == 16
    assert parse("nxos", translate("nxos", candidate)) == candidate
    for invalid in (
        "feature grpc\ngrpc gnmi max-concurrent-call 0\n",
        "feature grpc\ngrpc gnmi max-concurrent-call 17\n",
        "grpc gnmi max-concurrent-call 8\n",
    ):
        with pytest.raises(ConfigError):
            parse("nxos", invalid)


@pytest.mark.parametrize(
    "native",
    [
        "telemetry\n subscription 33\n  snsr-grp 6 sample-interval 10000\n  dst-grp 33\n",
        "feature openconfig\n",
        "feature telemetry\ntelemetry\n destination-group 1\n  ip address 192.0.2.1 port 70000 protocol gRPC encoding GPB\n",
        "telemetry\n sensor-group 2\n  data source YANG\n  path /x\n subscription 1\n  snsr-grp 2 sample-interval 1\n  dst-grp 3\n",
        "telemetry\n destination-group 1\n  ip address 192.0.2.1 port 50051 protocol gRPC encoding GPB\n sensor-group 2\n  data source YANG\n  path /x\n subscription 1\n  snsr-grp 2 sample-interval 1\n  dst-grp 1\n",
        "feature telemetry\ntelemetry\n destination-group 1\n destination-group 1\n",
        "telemetry\n",
    ],
)
def test_nxos_rejects_incomplete_or_unresolved_telemetry(native):
    with pytest.raises(ConfigError):
        parse("nxos", native)


def test_eos_gnmi_server_modes_roundtrip():
    for native in (
        "management api gnmi\n   no shutdown\n",
        "management api gnmi\n   transport grpc default\n   no shutdown\n",
    ):
        candidate = parse("eos", native)
        assert parse("eos", translate("eos", candidate)) == candidate


def test_eos_duplicate_configuration_is_rejected():
    with pytest.raises(ConfigError):
        parse("eos", "management api gnmi\n   no shutdown\n   no shutdown\n")


def test_profiles_cannot_be_changed_during_translation():
    candidate = parse("iosxe", "gnxi server\n")
    with pytest.raises(ConfigError):
        translate("nxos", candidate)


@pytest.mark.parametrize("value", [100, 1000, 10000, 4294967295])
def test_xe_period_keeps_centiseconds(value):
    native = next(
        row["native"] for row in fixture_rows("iosxe") if row["id"] == "iosxe-telemetry-periodic"
    )
    native = native.replace("periodic 10000", f"periodic {value}")
    result = parse("iosxe", native)
    subscription = result["opennv-rosetta:device"]["telemetry"]["subscription"][0]
    assert subscription["period-centiseconds"] == value
    assert f"update-policy periodic {value}\n" in translate("iosxe", result)


@pytest.mark.parametrize("value", [0, 1, 99, 4294967296])
def test_xe_period_range_checked_in_both_directions(value):
    native = next(
        row["native"] for row in fixture_rows("iosxe") if row["id"] == "iosxe-telemetry-periodic"
    )
    with pytest.raises(ConfigError):
        parse("iosxe", native.replace("periodic 10000", f"periodic {value}"))
    result = parse("iosxe", native)
    result["opennv-rosetta:device"]["telemetry"]["subscription"][0]["period-centiseconds"] = value
    with pytest.raises(ConfigError):
        translate("iosxe", result)


@pytest.mark.parametrize("profile", ["iosxe", "iosxr", "nxos", "eos"])
def test_telemetry_configuration_requires_transport_and_access_review(profile):
    from opennv_rosetta import check_device

    for row in fixture_rows(profile):
        result = check_device(profile, row["native"], readback=row["native"])
        assert (
            "telemetry-transport-authentication-and-access-review-required"
            in result.candidate.issues
        )
        assert not result.passed_offline_checks


def test_xr_named_server_fields_keep_exact_parents_and_explicit_commit():
    first = "grpc\n server LAB\n  services gNMI\n  vrf default\n  port 9340\n"
    second = " server OTHER\n  services gNMI\n  vrf LAB\n  port 9740\n"
    for ending in ("", "commit\n"):
        model = parse("iosxr", first + second + ending)
        output = translate("iosxr", model)
        assert output.endswith("commit\n") == bool(ending)
        assert parse("iosxr", output) == model
    for bad in [
        first.replace("  port", " port"),
        first.replace("  vrf", " vrf"),
        first + "commit\n" + first.replace("LAB", "TWO"),
    ]:
        with pytest.raises(ConfigError):
            parse("iosxr", bad)


def test_xr_subscription_source_interface_and_reference():
    from opennv_rosetta.references import check_references

    native = """telemetry model-driven
 destination-group TEST
  address-family ipv4 192.0.2.5 port 50051
   encoding self-describing-gpb
   protocol grpc
 sensor-group CPU
  sensor-path /system/cpu
 subscription STREAM
  sensor-group-id CPU sample-interval 30000
  destination-id TEST
  source-interface GigabitEthernet0/0/0/1
"""
    assert "telemetry-source-interface" in {
        r.code for r in check_references(parse("iosxr", native))
    }
    complete = "interface GigabitEthernet0/0/0/1\n description SRC\n" + native
    assert "telemetry-source-interface" not in {
        r.code for r in check_references(parse("iosxr", complete))
    }
    for name in ("GigabitEthernetBogus", "MgmtEthunknown", "TenGigE0/0/", "Management../../"):
        with pytest.raises(ConfigError):
            parse("iosxr", native.replace("GigabitEthernet0/0/0/1", name))


def test_zero_interval_is_scoped_to_dme_and_invalid_sources_fail_closed():
    native = next(
        row["native"] for row in fixture_rows("nxos") if row["id"] == "nxos-telemetry-dme-51"
    )
    result = parse("nxos", native)
    assert "sample-interval 0\n" in translate("nxos", result)
    for bad in [
        native.replace("sys/fm", "sys/../fm"),
        native.replace("DME", "YANG").replace("sys/fm", "/interfaces/interface"),
    ]:
        with pytest.raises(ConfigError):
            parse("nxos", bad)
