import json
from pathlib import Path

import pytest

from opennv_rosetta.device_check import check_device
from opennv_rosetta.model import ROOT, ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import normalized, translate

ROOTDIR = Path(__file__).parents[2]
CASES = json.loads((ROOTDIR / "fixtures/research/iosxe_sdwan.json").read_text())
IDS = [r for r in CASES if r["id"].startswith("iosxe-sdwan-lan-")]


def test_research_cases_map_exactly_and_roundtrip():
    mapping = dict(
        row.split("|") for row in (ROOTDIR / "inventory/research-map.psv").read_text().splitlines()
    )
    assert len(IDS) == 18
    assert all(row["id"] in mapping for row in IDS)
    for row in IDS:
        assert set(row) == {"id", "feature", "source", "assumption", "native"}
        model = parse("iosxe_sdwan", row["native"])
        assert normalized(parse("iosxe_sdwan", translate("iosxe_sdwan", model))) == normalized(
            model
        )
        assert "manager-preview" in " ".join(
            check_device("iosxe_sdwan", row["native"]).candidate.issues
        )


def test_managed_lan_extensions_are_profile_bound():
    for native in (
        "ipv6 unicast-routing\n",
        "ip pim vrf 34 rp-candidate GigabitEthernet3 interval 60 priority 10\n",
        "interface GigabitEthernet3\n ipv6 nd prefix 2001:db8:34::/64\n",
    ):
        model = parse("iosxe_sdwan", native)
        with pytest.raises(ConfigError):
            translate("iosxe", model)


def test_invalid_managed_lan_shapes_and_ranges_fail_closed():
    for native in (
        "ip pim vrf 512 rp-candidate GigabitEthernet3\n",
        "ip pim vrf 34 rp-candidate Loopback3\n",
        "ip pim vrf 34 rp-candidate GigabitEthernet3 interval 16384\n",
        "interface GigabitEthernet3\n ipv6 nd prefix 2001:db8::/129\n",
        "interface Loopback3\n ipv6 nd prefix 2001:db8::/64\n",
        "ip dns proxy\n",
        "ipv6 unicast-routing extra\n",
    ):
        with pytest.raises(ConfigError):
            parse("iosxe_sdwan", native)


def test_direct_model_corruption_is_rejected():
    model = parse(
        "iosxe_sdwan", "ip pim vrf 34 rp-candidate GigabitEthernet3 interval 60 priority 10\n"
    )
    model[ROOT]["iosxe-sdwan-lan-ip"]["rp-candidate"][0]["priority"] = 256
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", model)


@pytest.mark.parametrize("vrf", ["0", "01", "512", "65531", "abc"])
def test_invalid_service_vpn(vrf):
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", f"ip pim vrf {vrf} rp-candidate GigabitEthernet1")


def test_rp_without_optional_fields_and_alarms_keep_system_scope():
    native = (
        "system\n host-name lab-system\n alarms alarm bfd-state-change syslog\n!\n"
        "ip pim vrf 513 rp-candidate GigabitEthernet1\n"
    )
    model = parse("iosxe_sdwan", native)
    text = translate("iosxe_sdwan", model)
    assert "interval" not in text and "priority" not in text
    assert text.splitlines().count("system") == 1
    assert parse("iosxe_sdwan", text) == model


def test_nd_rejects_host_bits():
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", "interface GigabitEthernet1\n ipv6 nd prefix 2001:db8::1/64")
