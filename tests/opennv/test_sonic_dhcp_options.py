"""Customized DHCP option review using the public native parser."""

import json

from opennv_rosetta import ROOT, parse
from opennv_rosetta.sonic_dhcp_options import issues


def _device(options, refs, *, state="enabled"):
    native = {
        "DHCP_SERVER_IPV4": {
            "Vlan100": {
                "lease_time": "3600",
                "mode": "PORT",
                "netmask": "255.255.255.0",
                "state": state,
                "customized_options": refs,
            }
        },
        "DHCP_SERVER_IPV4_CUSTOMIZED_OPTIONS": options,
    }
    return parse("sonic", json.dumps(native))[ROOT]["sonic-dhcp"]


def test_supported_custom_code_and_default_string_type_are_accepted():
    cfg = _device({"LAB": {"id": "147", "value": "hello"}}, ["LAB"])
    assert issues(cfg, cfg["vlan-server"][0]) == set()


def test_reserved_224_is_unsupported_only_when_referenced():
    cfg = _device(
        {"BAD": {"id": "224", "value": "x"}, "OK": {"id": "147", "value": "ok"}},
        ["OK"],
    )
    assert issues(cfg, cfg["vlan-server"][0]) == set()
    cfg["vlan-server"][0]["customized-options"] = ["BAD"]
    assert issues(cfg, cfg["vlan-server"][0]) == {"sonic-dhcp-option-unsupported"}


def test_standard_option_type_override_and_value_use_expected_wire_type():
    cfg = _device({"DNS": {"id": "6", "type": "string", "value": "not-an-ip"}}, ["DNS"])
    assert issues(cfg, cfg["vlan-server"][0]) == {
        "sonic-dhcp-option-type-mismatch",
        "sonic-dhcp-option-value-invalid",
    }


def test_duplicate_codes_are_checked_within_referenced_server_options():
    cfg = _device(
        {"FIRST": {"id": "147", "value": "one"}, "SECOND": {"id": "147", "value": "two"}},
        ["FIRST", "SECOND"],
    )
    assert issues(cfg, cfg["vlan-server"][0]) == {"sonic-dhcp-option-duplicate-code"}


def test_disabled_server_options_are_not_reviewed():
    cfg = _device({"BAD": {"id": "224", "value": "x"}}, ["BAD"], state="disabled")
    assert issues(cfg, cfg["vlan-server"][0]) == set()


def test_upper_custom_codes_and_adjacent_reserved_or_assigned_codes():
    for code in (219, 220, 221, 222, 223, 224):
        cfg = _device({"LAB": {"id": str(code), "value": "x"}}, ["LAB"])
        findings = issues(cfg, cfg["vlan-server"][0])
        assert findings == ({"sonic-dhcp-option-unsupported"} if code in (220, 221, 224) else set())
