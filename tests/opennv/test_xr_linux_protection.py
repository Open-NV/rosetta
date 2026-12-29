import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate
from opennv_rosetta.device_check import check_device
from opennv_rosetta.xr_linux_protection import Projection, render, validate

NATIVE = """linux networking
 vrf default
  address-family ipv4
   protection
    protocol tcp local-port 999 default-action deny
     permit interface HundredGigE0/0/0/25
     !
    !
   !
  !
 !
!
"""


def test_cisco_example_projects_roundtrips_and_requires_review():
    candidate = parse("iosxr", NATIVE)
    expected = {
        "profile": "iosxr",
        "linux-protected-service": [
            {
                "protocol": "tcp",
                "local-port": 999,
                "default-action": "deny",
                "permit-interface": ["HundredGigE0/0/0/25"],
            }
        ],
    }
    assert candidate[ROOT]["xr-linux-protection"] == expected
    assert parse("iosxr", translate("iosxr", candidate)) == candidate
    report = check_device("iosxr", NATIVE)
    assert report.candidate.round_trip
    assert "iosxr-app-hosting-linux-traffic-protection-review-required" in report.candidate.issues


def test_merge_requires_review_of_a_changed_linux_protection_unit():
    original = parse("iosxr", NATIVE)
    assert merge(original, original) == original
    for replacement in ("protocol udp local-port 999", "protocol tcp local-port 1000"):
        candidate = parse("iosxr", NATIVE.replace("protocol tcp local-port 999", replacement))
        with pytest.raises(ConfigError, match="xr-linux-protection"):
            merge(candidate, original)


def test_multiple_udp_tcp_ports_and_permit_interfaces():
    native = (
        NATIVE.replace("protocol tcp local-port 999", "protocol tcp local-port 1")
        .replace("     !\n    !", "     permit interface HundredGigE0/0/0/26\n     !\n    !", 1)
        .replace(
            "    !\n   !",
            "    !\n    protocol udp local-port 65535 default-action deny\n     permit interface HundredGigE1/0/0/0\n     !\n   !",
            1,
        )
    )
    model = parse("iosxr", native)[ROOT]["xr-linux-protection"]
    assert [(r["protocol"], r["local-port"]) for r in model["linux-protected-service"]] == [
        ("tcp", 1),
        ("udp", 65535),
    ]
    assert len(model["linux-protected-service"][0]["permit-interface"]) == 2
    assert parse("iosxr", translate("iosxr", parse("iosxr", native))) == parse("iosxr", native)


@pytest.mark.parametrize(
    "native",
    [
        NATIVE.replace("vrf default", "vrf blue"),
        NATIVE.replace("address-family ipv4", "address-family ipv6"),
        NATIVE.replace("default-action deny", "default-action permit"),
        NATIVE.replace("local-port 999", "local-port 0"),
        NATIVE.replace("local-port 999", "local-port 65536"),
        NATIVE.replace("HundredGigE0/0/0/25", "GigabitEthernet0/0/0/25"),
        NATIVE.replace("local-port 999", "local-port all"),
        NATIVE.replace("permit interface HundredGigE0/0/0/25\n", ""),
    ],
)
def test_unsupported_or_incomplete_scope_fails_closed(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "ios", "linux-protected-service": []},
        {"profile": "iosxr", "linux-protected-service": []},
        {
            "profile": "iosxr",
            "linux-protected-service": [
                {
                    "protocol": "icmp",
                    "local-port": 1,
                    "default-action": "deny",
                    "permit-interface": ["HundredGigE0/0/0/0"],
                }
            ],
        },
        {
            "profile": "iosxr",
            "linux-protected-service": [
                {
                    "protocol": "tcp",
                    "local-port": True,
                    "default-action": "deny",
                    "permit-interface": ["HundredGigE0/0/0/0"],
                }
            ],
        },
        {
            "profile": "iosxr",
            "linux-protected-service": [
                {
                    "protocol": "tcp",
                    "local-port": "999",
                    "default-action": "deny",
                    "permit-interface": ["HundredGigE0/0/0/0"],
                }
            ],
        },
        {
            "profile": "iosxr",
            "linux-protected-service": [
                {
                    "protocol": "tcp",
                    "local-port": "9" * 5000,
                    "default-action": "deny",
                    "permit-interface": ["HundredGigE0/0/0/0"],
                }
            ],
        },
        {
            "profile": "iosxr",
            "linux-protected-service": [
                {
                    "protocol": {},
                    "local-port": 1,
                    "default-action": "deny",
                    "permit-interface": ["HundredGigE0/0/0/0"],
                }
            ],
        },
        {
            "profile": "iosxr",
            "linux-protected-service": [
                {
                    "protocol": "tcp",
                    "local-port": 1,
                    "default-action": "deny",
                    "permit-interface": [{}],
                }
            ],
        },
    ],
)
def test_validation_rejects_unsupported_shapes(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_empty_and_render():
    assert Projection("iosxr").data() is None
    assert render("iosxr", parse("iosxr", NATIVE)[ROOT]["xr-linux-protection"]) == NATIVE


@pytest.mark.parametrize(
    "interface",
    [
        "hundredGigE0/0/0/25",
        "HundredGigE00/0/0/25",
        "HundredGigE0/00/0/25",
        "HundredGigE0/0/0/25.1",
        "HundredGigE٠/0/0/25",
    ],
)
def test_interface_names_must_be_canonical_physical_hundredgig_e(interface):
    with pytest.raises(ConfigError):
        parse("iosxr", NATIVE.replace("HundredGigE0/0/0/25", interface))


@pytest.mark.parametrize("port", ["0001", "999999999999999999999999999999999999999999999999999999"])
def test_noncanonical_and_oversized_port_tokens_fail_closed(port):
    with pytest.raises(ConfigError):
        parse("iosxr", NATIVE.replace("local-port 999", f"local-port {port}"))


def test_empty_linux_networking_header_is_not_silently_discarded():
    with pytest.raises(ConfigError):
        parse("iosxr", "linux networking\n")


def test_unrelated_iosxr_configuration_coexists():
    candidate = parse("iosxr", NATIVE + "hw-module cts-enable all\n")
    assert candidate[ROOT]["xr-linux-protection"]["linux-protected-service"][0]["local-port"] == 999
    assert candidate[ROOT]["xr-trustsec"]["cts-enable-all"] is True


@pytest.mark.parametrize("line", [" vrf default", "  address-family ipv4", "   protection"])
def test_an_empty_parent_cannot_be_hidden_before_a_complete_subtree(line):
    with pytest.raises(ConfigError):
        parse("iosxr", NATIVE.replace(line, line + "\n" + line, 1))
