"""Focused offline tests for bounded DMVPN and NHRP tunnel projection."""

import json
from pathlib import Path

import pytest

from opennv_rosetta.model import ROOT, ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate
from opennv_rosetta.vyos_paths import require_valid


def test_documented_research_cases_round_trip():
    cases = {
        "ios": (
            "ios-dmvpn-mgre-spoke",
            "ios-dmvpn-mgre-hub-ethernet",
            "ios-dmvpn-mgre-spoke-static-hub",
            "ios-dmvpn-nhrp-mgre-base",
        ),
        "iosxe": (
            "iosxe-autonomous-dmvpn-mgre-spoke",
            "iosxe-dmvpn-mgre-hub-ethernet",
            "iosxe-dmvpn-mgre-spoke-nhs-nbma",
        ),
        "vyos": (
            "vyos-phase3-dmvpn-nhrp-hub",
            "vyos-phase3-dmvpn-nhrp-spoke",
            "vyos-dmvpn-nhrp-spoke",
            "vyos-dmvpn-mgre-hub-ethernet",
            "vyos-dmvpn-mgre-spoke-static-nhs",
        ),
    }
    for profile, case_ids in cases.items():
        rows = json.loads(Path(f"fixtures/research/{profile}.json").read_text())
        for case_id in case_ids:
            native = next(row["native"] for row in rows if row["id"] == case_id)
            if profile == "vyos":
                assert require_valid(native).valid
            candidate = parse(profile, native)
            rendered = translate(profile, candidate)
            assert parse(profile, rendered) == candidate
            if profile == "vyos":
                assert require_valid(rendered).valid
            config = candidate[ROOT]["interfaces"]["interface"]
            tunnel = next(
                row["config"]["ip-tunnel"] for row in config if "ip-tunnel" in row["config"]
            )
            assert tunnel["mode"] == "gre-ipv4-multipoint"
            assert tunnel["nhrp"]["network-id"] > 0


def test_mgre_network_id_only_is_valid_and_missing_network_id_fails():
    valid = (
        "interface Ethernet0/0\n ip address 198.51.100.1 255.255.255.0\n"
        "interface Tunnel10\n ip address 10.0.0.1 255.255.255.0\n"
        " tunnel source Ethernet0/0\n tunnel mode gre multipoint\n ip nhrp network-id 10\n"
    )
    candidate = parse("ios", valid)
    tunnel = candidate[ROOT]["interfaces"]["interface"][-1]["config"]["ip-tunnel"]
    assert tunnel["nhrp"] == {"network-id": 10}
    with pytest.raises(ConfigError):
        parse("ios", valid.replace(" ip nhrp network-id 10\n", ""))


def test_cisco_rejects_auth_bad_holdtime_duplicate_map_and_duplicate_id():
    cases = (
        "ip nhrp authentication secret",
        "ip nhrp holdtime 0",
        "ip nhrp map multicast dynamic\n ip nhrp map multicast 198.51.100.1\n ip nhrp map multicast 198.51.100.1",
        "ip nhrp network-id 10\n ip nhrp network-id 10",
    )
    for commands in cases:
        native = (
            "interface Ethernet0/0\n ip address 198.51.100.2 255.255.255.0\n"
            "interface Tunnel10\n tunnel source Ethernet0/0\n tunnel mode gre multipoint\n ip nhrp network-id 10\n "
            + commands.replace("\n", "\n ")
            + "\n"
        )
        with pytest.raises(ConfigError):
            parse("ios", native)


def test_nhrp_rejects_wrong_mode_and_vyos_authentication():
    with pytest.raises(ConfigError):
        parse(
            "ios",
            "interface Tunnel10\n tunnel source Loopback0\n tunnel destination 198.51.100.1\n tunnel mode gre ip\n ip nhrp network-id 10\n",
        )
    native = (
        "set interfaces tunnel tun1 encapsulation gre\n"
        "set interfaces tunnel tun1 source-interface eth0\n"
        "set protocols nhrp tunnel tun1 network-id 1\n"
        "set protocols nhrp tunnel tun1 authentication sensitive\n"
    )
    assert require_valid(native).valid
    with pytest.raises(ConfigError):
        parse("vyos", native)


@pytest.mark.parametrize(
    "command",
    (
        "set protocols nhrp tunnel tun1 holdtime 0",
        "set protocols nhrp tunnel tun1 multicast 198.51.100.1\n"
        "set protocols nhrp tunnel tun1 multicast 198.51.100.1",
        "set protocols nhrp tunnel tun1 nhs tunnel-ip dynamic nbma 198.51.100.1\n"
        "set protocols nhrp tunnel tun1 nhs tunnel-ip dynamic nbma 198.51.100.1",
    ),
)
def test_vyos_rejects_invalid_holdtime_and_duplicate_nhrp_entries(command):
    native = (
        "set interfaces tunnel tun1 encapsulation gre\n"
        "set interfaces tunnel tun1 source-interface eth0\n"
        "set protocols nhrp tunnel tun1 network-id 1\n"
        "set protocols nhrp tunnel tun1 multicast dynamic\n" + command + "\n"
    )
    assert require_valid(native).valid
    with pytest.raises(ConfigError):
        parse("vyos", native)


def test_vyos_nhrp_requires_explicit_gre_regardless_of_input_order():
    source = "set interfaces tunnel tun40 source-interface eth0\n"
    encap = "set interfaces tunnel tun40 encapsulation gre\n"
    network = "set protocols nhrp tunnel tun40 network-id 40\n"
    model = parse("vyos", source + encap + network)
    assert parse("vyos", network + encap + source) == model
    for invalid in ["", encap.replace(" gre", " ip6gre"), encap * 2]:
        for text in [source + invalid + network, network + invalid + source]:
            with pytest.raises(ConfigError):
                parse("vyos", text)
    with pytest.raises(ConfigError):
        parse(
            "vyos",
            source
            + encap
            + "set interfaces tunnel tun40 remote 192.0.2.3\nset interfaces tunnel tun40 enable-multicast\n",
        )


def test_nhrp_rejects_foreign_nhs_flags_and_non_unicast_endpoints():
    native = "interface Tunnel60\n tunnel mode gre multipoint\n tunnel source Ethernet1\n ip nhrp network-id 60\n"
    for host in ("0.0.0.0", "127.0.0.2", "239.0.0.5", "255.255.255.255"):
        with pytest.raises(ConfigError):
            parse("ios", native + " ip nhrp nhs " + host + "\n")
    model = parse("ios", native + " ip nhrp nhs 192.0.2.8\n")
    server = model[ROOT]["interfaces"]["interface"][0]["config"]["ip-tunnel"]["nhrp"]["nhs"][0]
    server["multicast"] = True
    with pytest.raises(ConfigError):
        translate("ios", model)
