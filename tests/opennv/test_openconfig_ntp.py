"""OpenConfig NTP profile round trips and target capability checks."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

SYSTEM = "openconfig-system:system"


def _system_with_servers(*servers):
    return {
        SYSTEM: {
            "ntp": {
                "servers": {
                    "server": [
                        {"address": address, "config": {"address": address, **config}}
                        for address, config in servers
                    ]
                }
            }
        }
    }


@pytest.mark.parametrize(
    ("platform", "native"),
    [
        (
            "vyos",
            "set service ntp server east.example.org pool\n"
            "set service ntp server west.example.org pool\n"
            "set service ntp server 192.0.2.123 prefer",
        ),
        (
            "sonic",
            json.dumps(
                {
                    "NTP_SERVER": {
                        "east.example.org": {"association_type": "pool"},
                        "west.example.org": {"association_type": "pool"},
                        "192.0.2.123": {"iburst": "on", "version": "4"},
                    }
                }
            ),
        ),
    ],
)
def test_vyos_and_sonic_dns_pools_and_numeric_options_round_trip(platform, native):
    model = parse(platform, native)
    oc = to_openconfig(model, platform=platform)
    servers = oc[SYSTEM]["ntp"]["servers"]["server"]
    by_address = {row["address"]: row["config"] for row in servers}
    assert by_address["east.example.org"]["association-type"] == "POOL"
    assert by_address["west.example.org"]["association-type"] == "POOL"
    assert by_address["192.0.2.123"]["port"] == 123
    assert from_openconfig(oc, platform=platform) == model


def test_dns_pools_convert_between_vyos_and_sonic():
    pools = _system_with_servers(
        ("east.example.org", {"port": 123, "association-type": "POOL"}),
        ("west.example.org", {"port": 123, "association-type": "POOL"}),
    )
    for platform in ("vyos", "sonic"):
        translated = from_openconfig(pools, platform=platform)
        assert to_openconfig(translated, platform=platform) == pools


def test_numeric_prefer_version_and_iburst_are_profile_gated():
    numeric = _system_with_servers(
        ("192.0.2.1", {"prefer": True, "version": 4}),
        ("2001:db8::1", {"iburst": True}),
    )
    with pytest.raises(ConfigError, match="Unsupported NTP option"):
        from_openconfig(numeric, platform="sonic")
    with pytest.raises(ConfigError, match="Unsupported NTP option"):
        from_openconfig(numeric, platform="vyos")

    sonic_numeric = _system_with_servers(("192.0.2.1", {"version": 4, "iburst": True}))
    sonic_model = from_openconfig(sonic_numeric, platform="sonic")
    assert sonic_model[ROOT]["system"]["config"]["ntp-server"] == ["192.0.2.1"]
    assert sonic_model[ROOT]["system"]["config"]["ntp-options"] == [
        {"address": "192.0.2.1", "config": {"version": 4, "iburst": "on"}}
    ]


def test_unrepresentable_settings_are_rejected():
    with pytest.raises(ConfigError, match="Unsupported NTP option"):
        from_openconfig(
            _system_with_servers(("192.0.2.2", {"prefer": True})),
            platform="sonic",
        )
    with pytest.raises(ConfigError, match="symmetric NTP peer"):
        from_openconfig(
            _system_with_servers(("time.example.org", {"association-type": "PEER"})),
            platform="vyos",
        )


def test_stored_sonic_sources_round_trip_or_report_an_unsupported_field():
    root = Path(__file__).parents[2]
    folder = root / "fixtures/captures/sonic/campaigns/sonic-ntp-8"
    cases = sorted(folder.glob("sonic-*.json"))
    assert len(cases) == 8
    for path in cases:
        data = json.loads(path.read_text())["sanitized_readback_config"]
        model = parse("sonic", json.dumps(data))
        if path.stem in {"sonic-ntp-association-named", "sonic-ntp-association-pool"}:
            # Disabled servers and trust or resolver overrides must survive review.
            with pytest.raises(ConfigError):
                to_openconfig(model, platform="sonic")
            continue
        oc = to_openconfig(model, platform="sonic")
        assert json.loads(translate("sonic", from_openconfig(oc, platform="sonic"))) == data
        if path.stem in {"sonic-ntp-portable-pool", "sonic-ntp-two-pools"}:
            vyos = translate("vyos", from_openconfig(oc, platform="vyos"))
            if path.stem == "sonic-ntp-portable-pool":
                assert vyos.strip() == (root / "examples/vyos-ntp-pool.set").read_text().strip()
            assert to_openconfig(parse("vyos", vyos), platform="vyos") == oc


@pytest.mark.parametrize(
    "target", ["ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr", "eos", "sonic", "vyos"]
)
@pytest.mark.parametrize("option,value", [("prefer", True), ("version", 4), ("iburst", False)])
def test_options_reach_native_commands_only_on_supported_targets(target, option, value):
    data = _system_with_servers(("192.0.2.1", {"port": 123, option: value}))
    if (
        (option == "prefer" and target == "sonic")
        or (option == "version" and target in {"eos", "vyos"})
        or (option == "iburst" and target != "sonic")
    ):
        with pytest.raises(ConfigError):
            from_openconfig(data, platform=target)
        return
    output = translate(target, from_openconfig(data, platform=target))
    assert to_openconfig(parse(target, output), platform=target) == data


def test_vyos_does_not_drop_unportable_ntp_settings():
    with pytest.raises(ConfigError):
        from_openconfig({SYSTEM: {"ntp": {"config": {"enabled": False}}}}, platform="vyos")
    for setting in (
        "server time.example.org nts",
        "server 192.0.2.22 noselect",
        "server 192.0.2.22 minpoll 5",
        "timestamp interface eth0",
    ):
        with pytest.raises(ConfigError):
            to_openconfig(parse("vyos", "set service ntp " + setting), platform="vyos")
