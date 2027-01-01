"""Offline public API coverage for managed SD-WAN AppQoE controls."""

import copy

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

PROFILE = "iosxe_sdwan"


@pytest.mark.parametrize(
    "source,key,value",
    [
        ("sdwan\n appqoe tcpopt enable\n", "tcp-optimization", True),
        ("sdwan\n no appqoe tcpopt enable\n", "tcp-optimization", False),
        ("sdwan\n appqoe dreopt enable\n", "dre-optimization", True),
        ("sdwan\n no appqoe dreopt enable\n", "dre-optimization", False),
        (
            "sdwan\n appqoe http-connect enable server-port 80 8080 8088\n",
            "http-connect",
            {"enabled": True, "server-port": [80, 8080, 8088]},
        ),
        (
            "sdwan\n no appqoe http-connect enable server-port 80\n",
            "http-connect",
            {"enabled": False, "server-port": [80]},
        ),
        ("sdwan\n appqoe\n  tcpopt enable\n  dreopt enable\n", "tcp-optimization", True),
        ("sdwan\n appqoe\n  tcpopt enable\n  dreopt enable\n", "dre-optimization", True),
        (
            "sdwan\n appqoe http-connect enable 8088 80\n",
            "http-connect",
            {"enabled": True, "server-port": [8088, 80]},
        ),
        ("sdwan appqoe dreopt enable\n", "dre-optimization", True),
        ("sdwan appqoe\n dreopt enable\n", "dre-optimization", True),
        ("sdwan appqoe\n no dreopt\n", "dre-optimization", False),
        ("sdwan\n appqoe\n  no tcpopt enable\n", "tcp-optimization", False),
        ("no sdwan appqoe dreopt enable\n", "dre-optimization", False),
    ],
)
def test_appqoe_controls_parse_translate_and_check(source, key, value):
    model = parse(PROFILE, source)
    appqoe = model[ROOT]["managed-services"]["appqoe"]
    assert appqoe[key] == value
    cli = translate(PROFILE, model)
    assert parse(PROFILE, cli) == model
    assert check_device(PROFILE, source).candidate.round_trip


def test_absent_control_is_distinct_from_explicitly_disabled_control():
    absent = parse(PROFILE, "sslproxy\n no enable\n")
    disabled = parse(PROFILE, "sdwan\n no appqoe tcpopt enable\n")
    assert "appqoe" not in absent[ROOT]["managed-services"]
    assert disabled[ROOT]["managed-services"]["appqoe"] == {"tcp-optimization": False}


@pytest.mark.parametrize(
    "source",
    [
        "sdwan\n appqoe http-connect enable server-port 80 80\n",
        "sdwan\n appqoe http-connect enable server-port 0\n",
        "sdwan\n appqoe http-connect enable server-port 65536\n",
        "sdwan\n appqoe tcpopt enable\n appqoe tcpopt enable\n",
        "sdwan\n appqoe\n  tcpopt enable\n  tcpopt enable\n",
        "sdwan\n appqoe http-connect enable server-port 80\n appqoe http-connect enable server-port 8080\n",
    ],
)
def test_duplicate_and_invalid_appqoe_controls_are_refused(source):
    with pytest.raises(ConfigError):
        parse(PROFILE, source)


def test_direct_appqoe_model_is_validated_and_profile_scoped():
    model = parse(PROFILE, "sdwan\n appqoe dreopt enable\n")
    bad = copy.deepcopy(model)
    bad[ROOT]["managed-services"]["appqoe"]["dre-optimization"] = "yes"
    with pytest.raises(ConfigError):
        translate(PROFILE, bad)
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    with pytest.raises(ConfigError):
        parse("iosxe", "sdwan\n appqoe dreopt enable\n")


@pytest.mark.parametrize(
    "overlay",
    [
        "sslproxy\n settings minimum-tls-ver tlsv1.2\n settings failure-mode close\n",
        "sdwan\n omp\n  no shutdown\n",
    ],
)
def test_appqoe_composes_with_other_managed_sdwan_features(overlay):
    source = "sdwan\n appqoe tcpopt enable\n" + overlay
    model = parse(PROFILE, source)
    cli = translate(PROFILE, model)
    assert parse(PROFILE, cli) == model
    assert model[ROOT]["managed-services"]["appqoe"]["tcp-optimization"] is True


@pytest.mark.parametrize(
    "control", ["tcpopt enable", "dreopt enable", "http-connect enable server-port 80"]
)
def test_appqoe_conflicts_with_existing_service_chain_form(control):
    source = (
        f"sdwan\n appqoe {control}\n"
        " service-chain SC16\n  service-chain-description LAB-16\n"
        "  service-chain-vrf 101\n  service-chain-enable\n"
        "  service firewall\n   sequence 1\n"
        "   service-transport-ha-pair 1\n"
        "    active tx ipv4 192.0.2.50 GigabitEthernet 2\n"
    )
    with pytest.raises(ConfigError):
        parse(PROFILE, source)
