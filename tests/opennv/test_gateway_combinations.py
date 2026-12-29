"""Combine independently frozen fragments without requiring a running NOS or Git history."""

import json
from itertools import product
from pathlib import Path

import pytest

from opennv_rosetta import (
    ConfigError,
    merge,
    parse,
    parse_xr_session,
    render_xr_session,
    translate,
)
from opennv_rosetta.render import normalized

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
# Explicit IDs keep accidental case deletion visible. The groups are alternatives,
# not simultaneous settings on a single port, group or VPN.
GROUPS = {
    "ios": {
        "existing": ["ios-trunk-allow-list", "ios-vtp-transparent"],
        "switching-vtp": [
            "ios-vtp-transparent-explicit",
            "ios-vtp-transparent-domain",
            "ios-vtp-version-one",
        ],
        "port": ["ios-dtp-auto", "ios-dtp-desirable", "ios-dtp-fixed-trunk-suppressed"],
        "switching-mstp": ["ios-mst-region-map", "ios-mst-priority"],
    },
    "iosxe": {
        "existing": [
            "iosxe-vtp-transparent",
            "iosxe-dtp-disabled-access",
            "iosxe-spanning-tree-mst",
        ],
        "switching-vtp": [
            "iosxe-vtp-transparent-explicit",
            "iosxe-vtp-domain-transparent",
            "iosxe-vtp-version-3",
        ],
        "port": ["iosxe-dtp-auto", "iosxe-dtp-desirable", "iosxe-dtp-suppressed-trunk"],
        "switching-mstp": ["iosxe-mst-region-map", "iosxe-mst-instance-priority"],
    },
    "iosxe_sdwan": {
        "lan-ipv6": [
            "iosxe-sdwan-lan-ipv6-unicast-routing",
            "iosxe-sdwan-lan-ipv6-unicast-routing-disable",
        ],
        "dns-server": ["iosxe-sdwan-lan-dns-server", "iosxe-sdwan-lan-dns-server-disable"],
        "dns-proxy": ["iosxe-sdwan-lan-dns-proxy", "iosxe-sdwan-lan-dns-proxy-disable"],
        "lan-pim": [
            "iosxe-sdwan-lan-pim-rp-candidate",
            "iosxe-sdwan-lan-pim-rp-candidate-7",
            "iosxe-sdwan-lan-pim-rp-candidate-8",
            "iosxe-sdwan-lan-pim-rp-candidate-9",
            "iosxe-sdwan-lan-pim-rp-candidate-10",
            "iosxe-sdwan-lan-pim-rp-candidate-11",
            "iosxe-sdwan-lan-pim-rp-candidate-12",
            "iosxe-sdwan-lan-pim-rp-candidate-13",
        ],
        "lan-ipv6-nd": [
            "iosxe-sdwan-lan-nd-prefix",
            "iosxe-sdwan-lan-nd-prefix-suppress",
            "iosxe-sdwan-lan-nd-flags",
            "iosxe-sdwan-lan-nd-prefix-and-flags",
        ],
        "bfd-alarms": ["iosxe-sdwan-lan-bfd-state-syslog"],
        "hardware": [
            "iosxe-sdwan-bfd-syslog",
            "iosxe-sdwan-dns-forward",
            "iosxe-sdwan-ip-nd",
            "iosxe-sdwan-ip-ipv6",
            "iosxe-sdwan-ip-rp",
        ],
    },
    "nxos": {
        "existing": ["nxos-vtp-transparent-domain"],
        "switching-vtp": [
            "nxos-vtp-version-one",
            "nxos-vtp-version-two",
            "nxos-vtp-named-version-two",
        ],
        "switching-mstp": [
            "nxos-mst-region-map",
            "nxos-mst-region-second-map",
            "nxos-mst-instance-priority",
        ],
        "port": ["nxos-fixed-access", "nxos-fixed-trunk"],
    },
    "iosxr": {
        "gateway": [
            "iosxr-hsrp-v1-default-group",
            "iosxr-hsrp-v2-group-255",
            "iosxr-hsrp-v2-group-256",
            "iosxr-hsrp-preempt-delay-zero",
            "iosxr-hsrp-priority-200",
            "iosxr-hsrp-track-one",
            "iosxr-hsrp-track-two",
            "iosxr-hsrp-ipv6-autoconfig",
            "iosxr-vrrp-ipv4-min-priority",
            "iosxr-vrrp-ipv4-max-priority",
            "iosxr-vrrpv3-explicit-version",
            "iosxr-vrrp-advertisement-one",
            "iosxr-vrrp-advertisement-10",
            "iosxr-vrrp-preempt-delay",
            "iosxr-vrrp-track-interface",
            "iosxr-vrrp-ipv6-linklocal",
        ],
        "dhcp-relay": [
            "iosxr-dhcpv4-relay-vrf-helper",
            "iosxr-dhcpv4-relay-giaddr",
            "iosxr-dhcpv4-relay-multiple-helpers",
            "iosxr-dhcpv4-relay-profile-shared-binding",
            "iosxr-dhcpv4-relay-mixed-vrfs",
        ],
    },
    "eos": {"gateway": ["eos-vrrp-ethernet-enabled", "eos-vrrp-ethernet-disabled"]},
    "vyos": {"gateway": ["vyos-vrrp-ethernet-enabled", "vyos-vrrp-ethernet-disabled"]},
}


def load_cases():
    cases = {}
    for platform, groups in GROUPS.items():
        for folder, baseline in (("research", "baseline"), ("hardware", "hardware-baseline")):
            filename = platform + ".json"
            native = {
                r["id"]: r["native"] for r in json.loads((FIXTURES / folder / filename).read_text())
            }
            frozen = json.loads((FIXTURES / baseline / filename).read_text())
            for group, identifiers in groups.items():
                if (group == "hardware") != (folder == "hardware"):
                    continue
                for key in identifiers:
                    assert key not in cases
                    row = frozen[key]
                    session = row.get("xr_session")
                    model = session["candidate"] if session else row["typed"]
                    assert model is not None
                    text = native[key].rstrip() + "\n"
                    if session:
                        assert platform == "iosxr" and text.endswith("\ncommit\n")
                        text = text.removesuffix("commit\n")
                    cases[key] = (platform, text, model, bool(session))
    return cases


CASES = load_cases()


@pytest.mark.parametrize("identifier", CASES)
def test_gateway_and_campus_boundary_variations(identifier):
    platform, text, model, session = CASES[identifier]
    alternate = text.replace("\n", "\r\n")
    unknown = ("set " if platform == "vyos" else "") + "unknown-opennv-test-directive\n"
    if session:
        view = parse_xr_session(alternate + "commit\r\n")
        assert view.boundary == "commit\r\n"
        actual = parse_xr_session(render_xr_session(view)).candidate
        with pytest.raises(ConfigError):
            parse_xr_session(text + unknown + "commit\n")
    else:
        actual = parse(platform, alternate)
        with pytest.raises(ConfigError):
            parse(platform, text + unknown)
    assert normalized(actual) == normalized(model)


def combinations():
    campus = ("switching-vtp", "port", "switching-mstp")
    for platform, fields in (
        ("ios", campus),
        ("iosxe", campus),
        ("nxos", campus),
        ("iosxr", ("gateway", "dhcp-relay")),
        (
            "iosxe_sdwan",
            ("lan-ipv6", "dns-server", "dns-proxy", "lan-pim", "lan-ipv6-nd", "bfd-alarms"),
        ),
    ):
        for ids in product(*(GROUPS[platform][key] for key in fields)):
            yield pytest.param(platform, ids, id="+".join(ids))


@pytest.mark.parametrize("platform,identifiers", list(combinations()))
def test_reordered_independent_gateway_and_lan_sections(platform, identifiers):
    """Each combination is a parser stress case. No topology or device acceptance is implied."""
    inputs = [CASES[key] for key in identifiers]
    expected = inputs[0][2]
    for _, _, model, _ in inputs[1:]:
        expected = merge(model, expected)
    for order in (inputs, reversed(inputs)):
        native = "".join(text for _, text, _, _ in order)
        actual = parse(platform, native)
        assert normalized(actual) == normalized(expected)
        rendered = translate(platform, actual)
        assert normalized(parse(platform, rendered)) == normalized(expected)
