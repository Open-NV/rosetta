"""Manager response envelopes are synthetic. Never echo configuration or diagnostics."""

import json
import sys
from dataclasses import asdict
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, audit_preview
from opennv_rosetta.audit import audit
from opennv_rosetta.cli import main

BASE = Path(__file__).parents[2] / "fixtures" / "manager"
OUTCOMES = {
    "initial-configuration": "no-baseline",
    "formatting-only": "equal",
    "service-vpn": "different",
    "omitted-vpn": "different",
    "site-change": "different",
    "local-acl": "different",
    "transport-change": "different",
    "omp-added": "different",
    "unsupported-parcel": "unsupported-parcels",
    "unsupported-feature": "unsupported-feature-types",
    "deployment-diagnostic": "deployment-error",
    "unmodeled-existing": "existing-unsupported",
    "unmodeled-proposal": "proposed-unsupported",
    "empty-proposal": "proposed-empty",
    "rip-service-network": "different",
    "rip-passive": "different",
    "ripng-partner": "different",
    "ripng-vpn-scope": "proposed-context-dependent",
    "ripng-offset": "different",
    "ripng-invalid-instance": "proposed-unsupported",
    "ripng-invalid-existing": "existing-unsupported",
    "ripng-missing-mode": "proposed-unsupported",
    "icmp-redirect-disable": "different",
    "icmp-redirect-omitted": "different",
    "ipv6-forwarding-disable": "different",
    "ipv6-forwarding-omitted": "different",
    "urpf-cli-addon": "proposed-unsupported",
    "urpf-cli-omitted": "existing-unsupported",
    "bgp-named-limit": "different",
    "bgp-named-limit-outside-af": "proposed-unsupported",
}


def test_all_preview_envelopes_have_an_independent_expectation():
    assert {path.stem for path in BASE.glob("*.json")} == set(OUTCOMES)


@pytest.mark.parametrize("key", OUTCOMES)
def test_saved_preview_audits_and_cli(key, monkeypatch, capsys):
    f = BASE / (key + ".json")
    report = audit_preview(f.read_text())
    output = OUTCOMES[key]
    accepted = output in {"different", "equal", "no-baseline"}
    assert report.accepted is accepted
    assert report.comparison == (output if accepted else "unavailable")
    assert report.findings == (() if accepted else (output,))
    assert (report.existing is None) == (output == "no-baseline")
    monkeypatch.setattr(sys, "argv", ["rosetta", "audit-preview", str(f)])
    if accepted:
        main()
    else:
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == 1
    out, err = capsys.readouterr()
    assert not err
    assert json.loads(out) == json.loads(json.dumps(asdict(report)))
    for forbidden in ("LAB-", "lab-edge", "192.0.2.", "GigabitEthernet", "site-id", "system-ip"):
        assert forbidden not in out


@pytest.mark.parametrize(
    "value",
    [
        "null",
        "[]",
        "{}",
        '{"existingConfig":"","existingConfig":"a","newConfig":"b"}',
        '{"existingConfig":null,"newConfig":"a"}',
        '{"existingConfig":"","newConfig":["invalid"]}',
        '{"existingConfig":"","newConfig":"","REDACTME":true}',
        '{"existingConfig":"","newConfig":"","unsupportedFeatureTypes":null}',
        '{"existingConfig":"","newConfig":"","unsupportedParcels":["REDACTME"]}',
        '{"existingConfig":"","newConfig":"","iOSConfigDeployFailure":false}',
    ],
)
def test_malformed_envelope_does_not_disclose_fields(value):
    with pytest.raises(ConfigError) as err:
        audit_preview(value)
    assert "REDACTME" not in str(err.value)


def test_all_controller_diagnostics_and_native_failures_are_independent():
    report = audit_preview(
        json.dumps(
            {
                "existingConfig": "\n!\n",
                "newConfig": "unhandled REDACTME",
                "unsupportedParcels": [{"arbitrary": "REDACTME"}],
                "unsupportedFeatureTypes": ["REDACTME"],
                "iOSConfigDeployFailure": "REDACTME",
            }
        )
    )
    assert not report.accepted
    assert report.findings == (
        "unsupported-parcels",
        "unsupported-feature-types",
        "deployment-error",
        "existing-empty",
        "proposed-unsupported",
    )
    assert "REDACTME" not in repr(report)


def test_explicit_rpl_set_boundaries_are_independent_audit_units():
    config = "community-set A\n64512:10\nend-set\nas-path-set B\nios-regex '^$'\nend-set\n"
    result = audit("iosxr", config)
    assert result.accepted
    assert [(x.start, x.end) for x in result.stanzas] == [(1, 3), (4, 6)]
