"""CLI coverage for offline Cisco capture setup parsing and translation."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, capture_setup
from opennv_rosetta.cli import main
from tools.case_review import CAPTURE_PLANS

ROOT = Path(__file__).resolve().parents[2]


def invoke(action: str, profile: str, path: Path, monkeypatch, capsys) -> str:
    monkeypatch.setattr(sys, "argv", ["rosetta", action, profile, str(path)])
    main()
    out, err = capsys.readouterr()
    assert not err
    return out


def reject(action: str, profile: str, path: Path, monkeypatch, capsys) -> str:
    monkeypatch.setattr(sys, "argv", ["rosetta", action, profile, str(path)])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
    out, err = capsys.readouterr()
    assert out == ""
    assert "Cannot read or validate the Cisco capture setup" in err
    return err


def test_all_review_capture_plans_round_trip_through_the_cli(tmp_path, monkeypatch, capsys):
    by_profile = {}
    for profile, identifier in sorted(CAPTURE_PLANS):
        if profile not in by_profile:
            fixture = ROOT / f"fixtures/research/{profile}.json"
            by_profile[profile] = {c["id"]: c for c in json.loads(fixture.read_bytes())}
        case = by_profile[profile][identifier]
        native_path = tmp_path / f"{identifier}.native"
        native_path.write_text(case["native"], encoding="ascii")

        parsed = json.loads(
            invoke("parse-capture-setup", profile, native_path, monkeypatch, capsys)
        )
        assert parsed == capture_setup.parse(profile, case["native"])

        json_path = tmp_path / f"{identifier}.json"
        json_path.write_text(json.dumps(parsed), encoding="ascii")
        rendered = invoke("translate-capture-setup", profile, json_path, monkeypatch, capsys)
        assert capture_setup.parse(profile, rendered) == parsed
        assert not any(
            command in rendered.lower()
            for command in (" start", " stop", " show", " export", " clear", " packet ")
        )


@pytest.mark.parametrize(
    "profile,source",
    [
        ("ios", "monitor capture LAB-CAP start\n"),
        ("iosxe", "monitor capture LAB-CAP export location disk0:private.pcap\n"),
        ("iosxe_sdwan", "monitor capture edge6 stop\n"),
        ("iosxe", "configure terminal\nmonitor capture LAB-CAP interface GigabitEthernet0/0 in\n"),
        ("iosxe", "monitor capture LAB-CAP match ipv4 any any\nshow monitor capture\n"),
        ("iosxe", "monitor capture LAB-CAP match ipv4 host PRIVATE-HOST any\n"),
    ],
)
def test_cli_parse_rejects_execution_stage_and_raw_data(
    profile, source, tmp_path, monkeypatch, capsys
):
    path = tmp_path / "PRIVATE_LOCATION"
    path.write_text(source, encoding="ascii")
    error = reject("parse-capture-setup", profile, path, monkeypatch, capsys)
    assert "PRIVATE" not in error


def test_translate_rejects_unknown_fields_malformed_yang_and_wrong_profile(
    tmp_path, monkeypatch, capsys
):
    native = """monitor capture LAB-CAP interface GigabitEthernet0/0 in
monitor capture LAB-CAP match ipv4 any any
monitor capture LAB-CAP buffer circular size 5
"""
    valid = capture_setup.parse("iosxe", native)
    root = "opennv-cisco-capture-setup:capture-setup"
    key = "iosxe"
    mutations = []
    unknown_root = json.loads(json.dumps(valid))
    unknown_root[root][key]["unrecognized"] = True
    mutations.append(unknown_root)
    unknown_capture = json.loads(json.dumps(valid))
    unknown_capture[root][key]["capture"][0]["private-field"] = "PRIVATE"
    mutations.append(unknown_capture)
    wrong_size_type = json.loads(json.dumps(valid))
    wrong_size_type[root][key]["capture"][0]["buffer"]["size-mb"] = "5"
    mutations.append(wrong_size_type)
    wrong_direction = json.loads(json.dumps(valid))
    wrong_direction[root][key]["capture"][0]["direction"] = "sideways"
    mutations.append(wrong_direction)
    wrong_match_family = json.loads(json.dumps(valid))
    match = wrong_match_family[root][key]["capture"][0]["match"]
    match["family"] = "ipv6"
    match["source"] = {"kind": "host", "address": "192.0.2.1"}
    mutations.append(wrong_match_family)

    for index, value in enumerate(mutations):
        path = tmp_path / f"invalid-{index}.json"
        path.write_text(json.dumps(value), encoding="ascii")
        error = reject("translate-capture-setup", "iosxe", path, monkeypatch, capsys)
        assert "PRIVATE" not in error

    wrong_profile = tmp_path / "wrong-profile.json"
    wrong_profile.write_text(json.dumps(valid), encoding="ascii")
    error = reject("translate-capture-setup", "ios", wrong_profile, monkeypatch, capsys)
    assert "PRIVATE" not in error


def test_classic_buffer_association_must_match_buffer_name(tmp_path, monkeypatch, capsys):
    source = """monitor capture buffer LABBUF size 256 max-size 192 circular
monitor capture point ip cef LABPOINT FastEthernet0/1 both
monitor capture point associate LABPOINT OTHERBUF
"""
    path = tmp_path / "buffer-association.txt"
    path.write_text(source, encoding="ascii")
    reject("parse-capture-setup", "ios", path, monkeypatch, capsys)


def test_managed_ipv6_filter_rejects_an_ipv4_endpoint(tmp_path, monkeypatch, capsys):
    source = "monitor capture edge6 match ipv6 host 192.0.2.1 host 2001:db8::2\n"
    path = tmp_path / "family-mismatch.txt"
    path.write_text(source, encoding="ascii")
    reject("parse-capture-setup", "iosxe_sdwan", path, monkeypatch, capsys)


def test_iosxe_duration_and_packet_limits_round_trip_and_reject_out_of_range(
    tmp_path, monkeypatch, capsys
):
    source = """monitor capture LIMITS interface GigabitEthernet0/0 in
monitor capture LIMITS match ipv4 any any
monitor capture LIMITS buffer circular size 1
monitor capture LIMITS limit duration 1000000 packet-length 65535 packets 4294967295 pps 1000000 every 100000
"""
    source_path = tmp_path / "limits.native"
    source_path.write_text(source, encoding="ascii")
    parsed = json.loads(invoke("parse-capture-setup", "iosxe", source_path, monkeypatch, capsys))
    capture = parsed["opennv-cisco-capture-setup:capture-setup"]["iosxe"]["capture"][0]
    assert capture["duration-seconds"] == 1_000_000
    assert capture["packet-length-bytes"] == 65_535
    assert capture["packet-count"] == 4_294_967_295
    assert capture["packets-per-second"] == 1_000_000
    assert capture["sample-every"] == 100_000

    json_path = tmp_path / "limits.json"
    json_path.write_text(json.dumps(parsed), encoding="ascii")
    rendered = invoke("translate-capture-setup", "iosxe", json_path, monkeypatch, capsys)
    assert (
        "limit duration 1000000 every 100000 packet-length 65535 packets 4294967295 pps 1000000"
        in rendered
    )

    invalid = source.replace("duration 1000000", "duration 1000001")
    invalid_path = tmp_path / "out-of-range.native"
    invalid_path.write_text(invalid, encoding="ascii")
    reject("parse-capture-setup", "iosxe", invalid_path, monkeypatch, capsys)
    invalid_packets = source.replace("packets 4294967295", "packets 4294967296")
    invalid_path.write_text(invalid_packets, encoding="ascii")
    reject("parse-capture-setup", "iosxe", invalid_path, monkeypatch, capsys)


def test_cli_rejects_duplicate_json_keys_and_redacts_read_errors(tmp_path, monkeypatch, capsys):
    duplicate = tmp_path / "duplicate.json"
    duplicate.write_text(
        '{"opennv-cisco-capture-setup:capture-setup":{},"opennv-cisco-capture-setup:capture-setup":{}}'
    )
    error = reject("translate-capture-setup", "iosxe", duplicate, monkeypatch, capsys)
    assert "duplicate.json" not in error

    malformed = tmp_path / "PRIVATE_MALFORMED_JSON"
    malformed.write_text('{"PRIVATE":', encoding="ascii")
    error = reject("translate-capture-setup", "iosxe", malformed, monkeypatch, capsys)
    assert "PRIVATE" not in error

    non_ascii = tmp_path / "PRIVATE_NON_ASCII"
    non_ascii.write_bytes(b"monitor capture PRIVATE \xff\n")
    error = reject("parse-capture-setup", "iosxe", non_ascii, monkeypatch, capsys)
    assert "PRIVATE" not in error

    missing = tmp_path / "PRIVATE_LOCATION"
    error = reject("translate-capture-setup", "iosxe", missing, monkeypatch, capsys)
    assert "PRIVATE" not in error


def test_module_errors_are_generic_and_do_not_echo_native_input():
    with pytest.raises(ConfigError, match="Invalid or unsupported embedded packet capture plan"):
        capture_setup.parse("iosxe", "monitor capture PRIVATE start\n")
    with pytest.raises(ConfigError, match="Unsupported capture setup profile"):
        capture_setup.render("nxos", {})


def test_two_parameter_readbacks_redact_changed_values_and_require_both_reads(
    tmp_path, monkeypatch, capsys
):
    requested = ROOT / "fixtures/captures/iosxe/c8000v-epc/trial-1/in1-setup.txt"
    view = (
        requested.read_text()
        .replace("GigabitEthernet 1", "GigabitEthernet1")
        .replace("buffer circular size 5", "buffer size 5 circular")
    )
    first, second = tmp_path / "first", tmp_path / "second"
    first.write_text(view)
    second.write_text(view)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "check-capture-setup",
            "iosxe",
            str(requested),
            "--readbacks",
            str(first),
            str(second),
        ],
    )
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["matched"] and result["deployment_blocked"]
    second.write_text(view.replace("192.0.2.53", "192.0.2.54").replace("size 5", "size 10"))
    with pytest.raises(SystemExit) as stop:
        main()
    assert stop.value.code == 1
    out, err = capsys.readouterr()
    assert not err and "192.0.2." not in out and "IN1" not in out
    result = json.loads(out)
    fields = ["capture.buffer.size-mb", "capture.match.source.address"]
    assert result["changed_fields"] == {"first": [], "second": fields, "between_reads": fields}
    assert not result["matched"] and result["deployment_blocked"]
    first.write_text(view + "monitor capture IN1 start\n")
    with pytest.raises(SystemExit) as stop:
        main()
    assert stop.value.code == 2
    out, err = capsys.readouterr()
    assert not out and "IN1" not in err and "192.0.2." not in err


def test_reordering_points_is_distinct_from_swapping_their_filters():
    wanted = (ROOT / "docs/examples/cisco-capture/iosxe.txt").read_text()
    extra = wanted.replace("IN1", "PRIVATE2").replace("Ethernet1 in", "Ethernet2 out")
    result = capture_setup.compare("iosxe", wanted + extra, extra + wanted, wanted + extra)
    assert result["matched"]
    changed = capture_setup.compare("iosxe", wanted + extra, extra + wanted, wanted)
    assert changed["changed_fields"]["second"] == ["capture.name"]
    assert not changed["matched"] and "PRIVATE2" not in str(changed)


def test_managed_selector_and_classic_association_comparisons():
    for profile, label, old, new in (
        ("ios", "ios", "LABBUF", "OTHER"),
        ("iosxe_sdwan", "managed-xe", "eq 53", "eq 5353"),
    ):
        request = (ROOT / f"docs/examples/cisco-capture/{label}.txt").read_text()
        changed = request.replace(old, new)
        report = capture_setup.compare(profile, request, changed, changed)
        assert not report["matched"] and not report["changed_fields"]["between_reads"]
        assert report["changed_fields"]["first"] == report["changed_fields"]["second"]
