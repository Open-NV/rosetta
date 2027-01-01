"""Offline tests for the bounded VyOS NTP-over-PTP subset."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import parse, translate
from opennv_rosetta.model import ConfigError, validate_ntp_ptp
from opennv_rosetta.native import inspect
from opennv_rosetta.parsers import Projection
from opennv_rosetta.render import _check_ntp_target, _vyos
from opennv_rosetta.vyos_paths import require_valid

CASES = Path(__file__).resolve().parents[2] / "fixtures/research/vyos.json"


def _system(native):
    parser = Projection("vyos")
    for statement in inspect("vyos", native).statements:
        assert parser.vyos(statement)
    return parser.system


def test_global_port_and_server_transport_round_trip():
    native = (
        "set service ntp ptp\n"
        "set service ntp ptp port 10319\n"
        "set service ntp server 192.0.2.123 ptp\n"
    )
    system = _system(native)
    assert system == {
        "ntp-ptp": True,
        "ntp-ptp-port": 10319,
        "ntp-server": ["192.0.2.123"],
        "ntp-options": [{"address": "192.0.2.123", "config": {"ptp": True}}],
    }
    validate_ntp_ptp(system)
    assert _vyos(system, [], [], {}) == native
    _check_ntp_target("vyos", system)


def test_ptp_and_prefer_children_merge_and_render_as_separate_native_leaves():
    system = _system(
        "set service ntp ptp\n"
        "set service ntp server 192.0.2.123 prefer\n"
        "set service ntp server 192.0.2.123 ptp\n"
    )
    assert system["ntp-options"] == [
        {"address": "192.0.2.123", "config": {"prefer": True, "ptp": True}}
    ]
    assert _vyos(system, [], [], {}) == (
        "set service ntp ptp\n"
        "set service ntp server 192.0.2.123 ptp\n"
        "set service ntp server 192.0.2.123 prefer\n"
    )


def test_ordinary_ntp_intent_remains_unchanged():
    system = _system(
        "set service ntp server 192.0.2.123\nset service ntp server 192.0.2.124 prefer\n"
    )
    assert _vyos(system, [], [], {}) == (
        "set service ntp server 192.0.2.123\nset service ntp server 192.0.2.124 prefer\n"
    )


@pytest.mark.parametrize(
    "native",
    [
        "set service ntp ptp\nset service ntp ptp",
        "set service ntp ptp port 319\nset service ntp ptp port 10319",
        "set service ntp server 192.0.2.123 ptp",
        "set service ntp ptp\nset service ntp ptp port 0",
        "set service ntp ptp\nset service ntp ptp port 65536",
        "set service ntp ptp\nset service ntp server 192.0.2.123 ptp\n"
        "set service ntp server 192.0.2.123 ptp",
    ],
)
def test_invalid_or_duplicate_ptp_settings_reject(native):
    with pytest.raises(ConfigError):
        system = _system(native)
        validate_ntp_ptp(system)


def test_saved_custom_port_implies_the_transport_parent():
    saved = "set service ntp ptp port '10319'\nset service ntp server 192.0.2.123 ptp\n"
    assert _system(saved) == _system("set service ntp ptp\n" + saved)


def test_external_model_checks_global_dependency_and_type():
    for system in (
        {"ntp-ptp-port": 10319},
        {
            "ntp-server": ["192.0.2.123"],
            "ntp-options": [{"address": "192.0.2.123", "config": {"ptp": True}}],
        },
        {"ntp-ptp": True, "ntp-ptp-port": True},
        {"ntp-ptp": False},
    ):
        with pytest.raises(ConfigError):
            validate_ntp_ptp(system)


def test_ptp_transport_is_rejected_for_other_targets():
    with pytest.raises(ConfigError):
        _check_ntp_target("iosxe", {"ntp-ptp": True})
    with pytest.raises(ConfigError):
        _check_ntp_target(
            "eos", {"ntp-options": [{"address": "192.0.2.123", "config": {"ptp": True}}]}
        )


def test_research_examples_use_pinned_native_paths():
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    rows = [row for row in cases if row["feature"] == "ntp-over-ptp"]
    assert len(rows) >= 5
    for case in rows:
        assert require_valid(case["native"]).valid
        model = parse("vyos", case["native"])
        assert parse("vyos", translate("vyos", model)) == model
        with pytest.raises(ConfigError):
            translate("iosxe", model)
