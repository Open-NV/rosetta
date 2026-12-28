"""Monitoring targets, peer activation and local table flags are different resources."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, ROOT, ConfigError, merge, parse, translate, validate
from opennv_rosetta.vyos_paths import require_valid

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
XE_PREFIX = "router bgp 64512\n bmp server 1\n  address 192.0.2.1 port-number 5000\n"
TARGET = "set system frr bmp\nset protocols bgp bmp target TEST address 2001:db8::1\n"


def settings(data):
    return data[ROOT]["routing"]["bmp"]


@pytest.mark.parametrize("platform", ["ios", "iosxe", "nxos", "iosxr", "vyos", "sonic"])
def test_research_replay_requires_explicit_original_profile(platform):
    cases = json.loads((FIXTURES / f"research/{platform}.json").read_text())
    inputs = [c["native"] for c in cases if c["feature"] == "bgp-monitoring"]
    assert inputs
    for native in inputs:
        model = parse(platform, native)
        assert settings(model)["profile"] == platform
        rendered = translate(platform, model)
        assert parse(platform, rendered) == model
        if platform == "vyos":
            require_valid(rendered)
        for other in set(PLATFORMS) - {platform}:
            with pytest.raises(ConfigError):
                translate(other, model)


def test_sonic_local_table_switches_preserve_false_and_merge_omission():
    source = FIXTURES / "captures/sonic/campaigns/sonic-services-37/sonic-bmp-table-switch.json"
    observation = json.loads(source.read_text())
    assert observation["status"] == "passed"
    model = parse("sonic", json.dumps(observation["sanitized_readback_config"]))
    assert settings(model) == {
        "profile": "sonic",
        "neighbors": True,
        "rib-in": True,
        "rib-out": False,
    }
    assert json.loads(translate("sonic", model)) == observation["expected_config"]
    patch = parse("sonic", '{"BMP":{"table":{"bgp_neighbor_table":"false"}}}')
    assert settings(merge(patch, model)) == {**settings(model), "neighbors": False}
    with pytest.raises(ConfigError):
        merge(model, parse("vyos", TARGET))


@pytest.mark.parametrize("family", ["ipv4-unicast", "ipv6-unicast"])
@pytest.mark.parametrize("stage", ["pre-policy", "post-policy", "local-rib"])
def test_vyos_frr_event_selection(family, stage):
    native = TARGET + f"set protocols bgp bmp target TEST monitor {family} {stage}\n"
    model = parse("vyos", native)
    assert settings(model)["bmp-target"] == [
        {"name": "TEST", "address": "2001:db8::1", "monitor": [{"family": family, "stage": stage}]}
    ]
    assert translate("vyos", model) == native
    require_valid(native)


def test_explicit_session_configuration_and_order_independence():
    model = parse(
        "iosxe",
        XE_PREFIX
        + "  activate\n exit-bmp-server-mode\n neighbor 192.0.2.2 bmp-activate server 1\n neighbor 192.0.2.2 remote-as 64513",
    )
    assert settings(model)["monitored-peer"] == [{"address": "192.0.2.2", "target": "1"}]
    assert settings(model)["bmp-target"][0]["activate"] is True
    rendered = translate("iosxe", model)
    assert (
        rendered.index("exit-bmp-server-mode")
        < rendered.index("remote-as")
        < rendered.index("bmp-activate")
    )
    settings(model)["monitored-peer"][0]["target"] = "2"
    with pytest.raises(ConfigError):
        validate(model)


def test_xr_global_endpoints_do_not_require_bgp_process_or_invent_activation():
    model = parse(
        "iosxr",
        "bmp server 8 initial-delay 3600\nbmp server 8 host 2001:db8::25 port 65535\nbmp server 1 host 192.0.2.1 port 1",
    )
    rendered = translate("iosxr", model)
    assert "router bgp" not in rendered and "activate" not in rendered
    assert parse("iosxr", rendered) == model


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", XE_PREFIX + "  initial-delay 30"),
        ("iosxe_sdwan", XE_PREFIX),
        ("iosxe", "router bgp 64512\n exit-bmp-server-mode"),
        ("iosxe", XE_PREFIX + "  activate\n  activate"),
        ("iosxe", XE_PREFIX + " neighbor 192.0.2.2 bmp-activate server 1"),
        (
            "iosxe",
            XE_PREFIX
            + " neighbor 192.0.2.2 remote-as 64513\n neighbor 192.0.2.2 bmp-activate server 2",
        ),
        ("nxos", XE_PREFIX + "  activate"),
        ("nxos", XE_PREFIX + "  stats-reporting-period 29"),
        ("nxos", XE_PREFIX + "  initial-delay 721"),
        ("nxos", XE_PREFIX + "  failure-retry-delay 30"),
        ("nxos", XE_PREFIX.replace("server 1", "server 3")),
        ("iosxr", "bmp server 9 host 192.0.2.1 port 5000"),
        ("iosxr", "bmp server 8 initial-delay 35"),
        ("iosxr", "bmp server 1 host 192.0.2.1 port 0"),
        ("iosxr", "bmp server 1 host REDACTME port 5000"),
        ("iosxr", "bmp server 1\n host 192.0.2.1\n port 5000"),
        ("vyos", "set protocols bgp bmp target A address 192.0.2.1"),
        ("vyos", "set system frr bmp\nset protocols bgp bmp target A port 5000"),
        ("vyos", TARGET + "set protocols bgp bmp target TEST monitor ipv4-unicast unknown"),
        ("sonic", '{"BMP":{"table":{"bgp_neighbor_table":true}}}'),
        ("sonic", '{"BMP":{"table":{"bgp_rib_in_table":"TRUE"}}}'),
        ("sonic", '{"BMP":{"table":{"REDACTME":"true"}}}'),
        ("sonic", '{"BMP":{"table":{}}}'),
    ],
)
def test_incomplete_incompatible_and_ambiguous_bmp_inputs(profile, native):
    with pytest.raises(ConfigError) as error:
        parse(profile, native)
    assert "REDACTME" not in str(error.value)
