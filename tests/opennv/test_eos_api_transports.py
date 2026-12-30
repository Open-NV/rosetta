"""Bounded management API projections from real and deliberately malformed fragments."""

from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.model import ROOT
from opennv_rosetta.telemetry import validate

CAPTURES = Path(__file__).resolve().parents[2] / "fixtures/captures/eos"
G = "management api gnmi\n"
T = "   transport grpc RPC\n"
R = "management api restconf\n   transport https WEB\n"


@pytest.mark.parametrize(
    "group,phase",
    [
        (group, phase)
        for group, phases in [
            ("apis", "named changed restored additional"),
            ("bindings", "access parallel resumed profiles"),
        ]
        for phase in phases.split()
    ],
)
def test_full_captured_management_scopes(group, phase):
    native = (CAPTURES / group / (phase + ".cfg")).read_text()
    model = parse("eos", native)
    assert parse("eos", translate("eos", model)) == model
    dev = model[ROOT]
    api = dev["telemetry"]["eos-gnmi"]
    assert "enabled" not in api and "transport" not in api
    rpc, *others = api["grpc-transport"]
    ssh = dev["management-apis"]["eos-netconf-ssh"]
    web = dev["management-apis"]["eos-restconf-https"]
    assert rpc["vrf"] == ssh["vrf"] == web["vrf"] == "LAB-API"
    assert (rpc["name"], ssh["name"], web["name"]) == ("LABRPC", "LABSSH", "LABHTTPS")
    step = int(phase == "changed")
    assert (rpc["port"], ssh["port"], web["port"]) == (16030 + step, 10830 + step, 16020 + step)
    assert rpc["ip-access-group"] == "LAB-OPS"
    assert rpc["authorization-requests"] is True
    assert rpc.get("shutdown") is (True if phase == "parallel" else None)
    assert others == ([{"name": "default", "port": 16032}] if phase == "additional" else [])
    assert web.get("ip-access-group") == ("LAB-OPS" if group == "bindings" else None)
    assert (
        rpc.get("ssl-profile")
        == web.get("ssl-profile")
        == ("LAB-TLS" if phase == "profiles" else None)
    )
    result = check_device("eos", native).candidate
    assert {issue.code for issue in result.unresolved} == (
        {"eos-gnmi-ssl-profile", "eos-restconf-ssl-profile"} if phase == "profiles" else set()
    )
    assert "management-api-exposure-review-required" in result.issues
    assert "telemetry-transport-authentication-and-access-review-required" in result.issues


def test_reference_ownership_and_acl_kinds():
    native = (
        G
        + T
        + "      vrf default\n   transport grpc OPS\n      vrf OPS\n      ip access-group READ\n"
        + R
        + "      vrf MGMT\n      ip access-group READ\n"
    )
    result = check_device("eos", native).candidate
    assert {(i.code, i.item) for i in result.unresolved} == {
        ("eos-gnmi-vrf", 2),
        ("eos-restconf-vrf", 1),
        ("eos-gnmi-standard-acl", 2),
        ("eos-restconf-standard-acl", 1),
    }
    ext = "ip access-list READ\n   10 permit ip any any\n"
    result = check_device("eos", native + ext, implicit_vrfs=("OPS", "MGMT")).candidate
    assert {i.code for i in result.unresolved} == {
        "eos-gnmi-standard-acl",
        "eos-restconf-standard-acl",
    }
    assert not check_device(
        "eos",
        native + "ip access-list standard READ\n   10 deny any\n",
        implicit_vrfs=("OPS", "MGMT"),
    ).candidate.unresolved


def test_shutdown_scope_and_backward_compatibility():
    for cfg, expected in [("", None), ("      no shutdown\n", False), ("      shutdown\n", True)]:
        native = G + T + cfg
        m = parse("eos", native)
        assert m[ROOT]["telemetry"]["eos-gnmi"]["grpc-transport"][0].get("shutdown") is expected
        assert translate("eos", m) == native
    for suffix in ("", "   no shutdown\n"):
        native = G + "   transport grpc default\n" + suffix
        m = parse("eos", native)
        assert m[ROOT]["telemetry"]["eos-gnmi"] == {
            "transport": "grpc-default",
            **({"enabled": True} if suffix else {}),
        }
        assert translate("eos", m) == native
        issues = check_device("eos", native).candidate.issues
        assert ("eos-gnmi-api-no-shutdown-release-review-required" in issues) == bool(suffix)


@pytest.mark.parametrize(
    "bad",
    [
        G,
        G + "   vrf BAD\n",
        G + T + T,
        G + "   transport grpc default\n" * 2,
        G + T + "      shutdown\n      no shutdown\n",
        G + T + "      authorization requests\n" * 2,
        R + "   transport https SECOND\n",
        R + "      authorization requests\n",
        R + "      no shutdown\n",
        "management api netconf\n   transport ssh SSH\n      ip access-group CLIENTS\n",
    ],
)
def test_reject_wrong_parents_and_repeated_commands(bad):
    with pytest.raises(ConfigError):
        parse("eos", bad)


@pytest.mark.parametrize("header", [G + T, R])
@pytest.mark.parametrize(
    "bad",
    [
        "port 0",
        "port 65536",
        "port 080",
        "vrf BAD NAME",
        "ssl profile A B",
        "ip access-group BAD in",
        "port 830\n      port 831",
        "vrf A\n      vrf B",
        "ip access-group A\n      ip access-group B",
        "ssl profile A\n      ssl profile B",
        "ip access-group A\n         port 830",
    ],
)
def test_reject_unknown_or_ambiguous_settings(header, bad):
    with pytest.raises(ConfigError):
        parse("eos", header + "      " + bad + "\n")


@pytest.mark.parametrize(
    "bad",
    [
        {"enabled": False},
        {"transport": "grpc-default", "grpc-transport": [{"name": "RPC"}]},
        {"grpc-transport": [{"name": "default"}]},
        {"grpc-transport": [{"name": "RPC"}] * 2},
        {"grpc-transport": []},
        {"grpc-transport": {}},
        {"grpc-transport": [None]},
        *[
            {"grpc-transport": [{"name": "RPC", key: value}]}
            for key, value in [
                ("name", "test\n"),
                ("port", True),
                ("port", 0),
                ("port", 65536),
                ("port", "123"),
                ("shutdown", 0),
                ("vrf", "bad command"),
                ("ssl-profile", None),
                ("authorization-requests", False),
                ("authorization-requests", 1),
                ("ip-access-group", "x\n"),
                ("ignored", 1),
            ]
        ],
    ],
)
def test_untrusted_direct_models_fail_closed(bad):
    with pytest.raises(ConfigError):
        validate({"profile": "eos", "eos-gnmi-enabled": True, "eos-gnmi": bad})


@pytest.mark.parametrize(
    "transports",
    [
        "",
        "   transport grpc default\n",
        "   transport grpc RPC\n",
        "   transport grpc default\n   transport grpc RPC\n",
    ],
)
def test_eos_native_provider_is_an_independent_gnmi_api_setting(transports):
    native = G + "   provider eos-native\n" + transports
    model = parse("eos", native)
    api = model[ROOT]["telemetry"]["eos-gnmi"]
    assert api["provider-eos-native"] is True
    assert parse("eos", translate("eos", model)) == model
    assert "eos-gnmi-native-origin-review-required" in check_device("eos", native).candidate.issues


def test_eos_native_provider_normalizes_after_transport_input():
    native = G + "   transport grpc RPC\n   provider eos-native\n"
    model = parse("eos", native)
    assert model[ROOT]["telemetry"]["eos-gnmi"]["provider-eos-native"] is True
    assert translate("eos", model) == native
    assert parse("eos", G + "   provider eos-native\n" + T) == model
    assert parse("eos", G + T) != model


@pytest.mark.parametrize(
    "bad",
    [
        G + "   provider eos-native\n   provider eos-native\n",
        G + "   provider unknown\n",
        G + T + "      provider eos-native\n",
        R + "   provider eos-native\n",
    ],
)
def test_reject_duplicate_unsupported_or_misplaced_native_provider(bad):
    with pytest.raises(ConfigError):
        parse("eos", bad)


@pytest.mark.parametrize("value", [False, 1])
def test_untrusted_native_provider_values_fail_closed(value):
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "eos",
                "eos-gnmi-enabled": True,
                "eos-gnmi": {"provider-eos-native": value},
            }
        )
