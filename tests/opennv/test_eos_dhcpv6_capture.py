"""Replay EOS DHCPv6 server captures against their original fixed manifests."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate

ROOT = Path(__file__).parents[2]
CAPTURES = ROOT / "fixtures/captures/eos/dhcpv6"
MANIFESTS = ROOT / "lab/eos/campaign"
FORBIDDEN_KEYS = {"password", "secret", "credential", "raw_cli_output", "console_output"}


def _keys(value):
    if isinstance(value, dict):
        for key, child in value.items():
            yield str(key).lower()
            yield from _keys(child)
    elif isinstance(value, list):
        for child in value:
            yield from _keys(child)


@pytest.mark.parametrize(
    "trial,version,overall,case_statuses",
    [
        (1, "v1", "mismatches", ["prompt_mismatch", "prompt_mismatch"]),
        (2, "v2", "passed", ["passed", "passed", "passed"]),
    ],
)
def test_eos_dhcpv6_capture_replays_with_its_manifest(trial, version, overall, case_statuses):
    report = json.loads((CAPTURES / f"trial-{trial}.json").read_text())
    manifest = json.loads((MANIFESTS / f"dhcpv6-{version}.json").read_text())
    assert report["case_set_id"] == manifest["case_set_id"]
    assert report["overall_status"] == overall
    assert report["network_mode"] == "none"
    assert report["raw_cli_output_retained"] is False
    assert not (FORBIDDEN_KEYS & set(_keys(report)))
    assert len(report["cases"]) == len(manifest["cases"])
    assert [case["status"] for case in report["cases"]] == case_statuses

    for observed, planned in zip(report["cases"], manifest["cases"], strict=True):
        assert observed["id"] == planned["id"]
        assert observed["expected_readback"] == planned["expected"]
        assert observed["commands"][: len(planned["steps"])] == [
            {
                "index": index,
                "command": step["command"],
                "mode": step["mode"],
                "status": observed["commands"][index]["status"],
                "attempts": observed["commands"][index]["attempts"],
            }
            for index, step in enumerate(planned["steps"])
        ]
        if observed["status"] == "passed":
            assert observed["cli_status"] == "accepted"
            assert all(step["status"] == "accepted" for step in observed["commands"])
            assert observed["readback"] == planned["expected"]
            assert observed["missing"] == []
            native = "\n".join(observed["readback"]) + "\n"
            model = parse("eos", native)
            assert parse("eos", translate("eos", model)) == model


def test_v1_subnet_dns_server_ipv6_spelling_is_rejected_by_canonical_eos_model():
    v1 = json.loads((CAPTURES / "trial-1.json").read_text())
    case = v1["cases"][0]
    assert case["failed_command"] == "dns server ipv6 2001:db8:100::53 2001:db8:100::54"
    assert case["failure_category"] == "unexpected_prompt"
    with pytest.raises(ConfigError):
        parse("eos", "\n".join(case["expected_readback"]) + "\n")
