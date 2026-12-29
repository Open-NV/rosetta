"""Bounded VyOS bonding EVPN-MH parsing and rendering."""

import shlex
from copy import deepcopy

import pytest

from opennv_rosetta import (
    ROOT,
    ConfigError,
    parse,
    translate,
    vyos_bonding,
)
from opennv_rosetta import validate as validate_model
from opennv_rosetta.vyos_paths import require_valid
from tools.vyos_evpn_vectors import vectors

BASE = (
    "set interfaces bonding bond42 mode 802.3ad\n"
    "set interfaces bonding bond42 member interface eth1\n"
)


def project(lines):
    config = {"name": "bond42", "vyos-bonding": {}}
    for line in lines.splitlines():
        fields = shlex.split(line)
        assert fields[:4] == ["set", "interfaces", "bonding", "bond42"]
        assert vyos_bonding.consume("bond42", fields[4:], config)
    return config


def validate(config):
    vyos_bonding.validate_interfaces([{"name": "bond42", "config": config}])


def test_numeric_esi_and_system_mac_df_preference_and_uplink_round_trip():
    config = project(
        BASE + "set interfaces bonding bond42 evpn es-id 42\n"
        "set interfaces bonding bond42 evpn es-sys-mac 02:00:00:00:00:42\n"
        "set interfaces bonding bond42 evpn es-df-pref 100\n"
        "set interfaces bonding bond42 evpn uplink\n"
    )
    validate(config)
    expected = [
        "set interfaces bonding bond42 mode 802.3ad",
        "set interfaces bonding bond42 evpn es-id 42",
        "set interfaces bonding bond42 evpn es-sys-mac 02:00:00:00:00:42",
        "set interfaces bonding bond42 evpn es-df-pref 100",
        "set interfaces bonding bond42 evpn uplink",
        "set interfaces bonding bond42 member interface eth1",
    ]
    rendered = vyos_bonding.render("set interfaces bonding bond42", config["vyos-bonding"])
    assert rendered == expected
    require_valid("\n".join(rendered))
    reparsed = project("\n".join(rendered))
    validate(reparsed)
    assert reparsed == config


def test_parent_lab_vector_has_exact_order_and_full_model_round_trip():
    rows = list(vectors("vyos", lambda case_id, native, **model: (case_id, native, model)))
    case_id, native, model = rows[0]
    assert case_id == "vyos-evpn-mh-bond-numeric-esi"
    assert native.splitlines() == [
        "set interfaces bonding bond0 mode 802.3ad",
        "set interfaces bonding bond0 member interface eth1",
        "set interfaces bonding bond0 evpn es-id 42",
        "set interfaces bonding bond0 evpn es-sys-mac 02:01:01:01:01:01",
        "set interfaces bonding bond0 evpn es-df-pref 10",
    ]
    require_valid(native)
    candidate = parse("vyos", native)
    validate_model(candidate)
    assert candidate[ROOT]["interfaces"] == model["interfaces"]
    assert parse("vyos", translate("vyos", candidate)) == candidate


def test_explicit_ten_byte_esi_is_a_separate_supported_form():
    native = BASE + "set interfaces bonding bond42 evpn es-id 00:11:22:33:44:55:66:77:88:99\n"
    config = project(native)
    validate(config)
    assert config["vyos-bonding"]["evpn-mh"] == {"es-id": "00:11:22:33:44:55:66:77:88:99"}
    require_valid(native)


@pytest.mark.parametrize(
    "lines",
    [
        "set interfaces bonding bond42 evpn es-id 42",
        "set interfaces bonding bond42 evpn es-sys-mac 02:00:00:00:00:42",
        "set interfaces bonding bond42 evpn es-id 00:11:22:33:44:55:66:77:88:99\nset interfaces bonding bond42 evpn es-sys-mac 02:00:00:00:00:42",
        "set interfaces bonding bond42 evpn es-id 65536\nset interfaces bonding bond42 evpn es-sys-mac 02:00:00:00:00:42",
        "set interfaces bonding bond42 evpn es-id 0\nset interfaces bonding bond42 evpn es-sys-mac 02:00:00:00:00:42",
        "set interfaces bonding bond42 evpn es-id 00:00:00:00:00:00:00:00:00:00",
        "set interfaces bonding bond42 evpn es-id ff:ff:ff:ff:ff:ff:ff:ff:ff:ff",
        "set interfaces bonding bond42 evpn es-id 42\nset interfaces bonding bond42 evpn es-sys-mac 00:00:00:00:00:00",
        "set interfaces bonding bond42 evpn es-id 42\nset interfaces bonding bond42 evpn es-sys-mac 01:00:00:00:00:42",
        "set interfaces bonding bond42 evpn es-id 42\nset interfaces bonding bond42 evpn es-sys-mac not-a-mac",
        "set interfaces bonding bond42 evpn es-df-pref 1",
        "set interfaces bonding bond42 evpn es-id 42\nset interfaces bonding bond42 evpn es-sys-mac 02:00:00:00:00:42\nset interfaces bonding bond42 evpn es-df-pref 0",
    ],
)
def test_incomplete_or_invalid_evpn_mh_config_rejects(lines):
    try:
        config = project(BASE + lines)
    except ConfigError:
        return
    with pytest.raises(ConfigError):
        validate(config)


def test_evpn_mh_requires_8023ad_bonding():
    config = project(
        BASE + "set interfaces bonding bond42 evpn es-id 42\n"
        "set interfaces bonding bond42 evpn es-sys-mac 02:00:00:00:00:42"
    )
    config["vyos-bonding"]["mode"] = "active-backup"
    with pytest.raises(ConfigError, match="802.3ad"):
        validate(config)


def test_duplicate_and_conflicting_tokens_are_handled_without_silent_overwrite():
    config = project(
        BASE + "set interfaces bonding bond42 evpn es-id 42\n"
        "set interfaces bonding bond42 evpn es-id 42\n"
        "set interfaces bonding bond42 evpn es-sys-mac 02:00:00:00:00:42\n"
        "set interfaces bonding bond42 evpn uplink\n"
        "set interfaces bonding bond42 evpn uplink"
    )
    validate(config)
    with pytest.raises(ConfigError, match="identifier"):
        project(
            BASE + "set interfaces bonding bond42 evpn es-id 42\n"
            "set interfaces bonding bond42 evpn es-id 43"
        )


def test_malformed_nested_model_values_raise_config_error():
    base = project(
        BASE + "set interfaces bonding bond42 evpn es-id 42\n"
        "set interfaces bonding bond42 evpn es-sys-mac 02:00:00:00:00:42"
    )
    for key, value in (("es-df-pref", True), ("es-id", None), ("es-sys-mac", None)):
        malformed = deepcopy(base)
        malformed["vyos-bonding"]["evpn-mh"][key] = value
        with pytest.raises(ConfigError):
            validate(malformed)
    malformed = deepcopy(base)
    malformed["vyos-bonding"]["evpn-mh"] = None
    with pytest.raises(ConfigError):
        validate(malformed)
