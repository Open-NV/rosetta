"""Stand-alone IOS XE dial-in and dial-out settings with independent ownership."""

from copy import deepcopy

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.telemetry import validate as validate_telemetry

PLAIN = "gnxi\ngnxi server\ngnxi port 50000\n"
SECURE = """gnxi secure-trustpoint LAB-CA
gnxi secure-server
gnxi secure-client-auth
gnxi secure-port 50001
"""
CA = "crypto pki trustpoint LAB-CA\n enrollment terminal\n"
TLS = """telemetry protocol grpc profile LAB-PROFILE
 ca-trustpoint LAB-CA
 id-trustpoint LAB-ID
"""
PEER = """telemetry receiver protocol LAB-COLLECTOR
 host name collector.example.invalid 57500
 protocol grpc-tls profile LAB-PROFILE
"""
CHANGE = """telemetry ietf subscription 142
 encoding encode-kvgpb
 filter xpath /iosxe-oper:ios-oper-db/hwidb-table
 source-vrf OPS
 receiver-type protocol
 stream yang-push
 update-policy on-change
 receiver name LAB-COLLECTOR
"""
DIRECT = """telemetry ietf subscription 101
 encoding encode-kvgpb
 filter xpath /interfaces/interface
 source-address 192.0.2.1
 stream yang-push
 update-policy periodic 10000
 receiver ip address 192.0.2.70 57500 protocol grpc-tcp
"""


def model(text):
    candidate = parse("iosxe", text)
    assert parse("iosxe", translate("iosxe", candidate)) == candidate
    return candidate[ROOT]["telemetry"]


def test_separate_process_and_endpoints():
    assert model("gnxi\n")["gnmi"] == {"process-enabled": True}
    assert model("gnxi server\n")["gnmi"] == {"server-enabled": True}
    agent = model(SECURE + PLAIN)["gnmi"]
    assert agent == {
        "process-enabled": True,
        "server-enabled": True,
        "port": 50000,
        "secure-trustpoint": "LAB-CA",
        "secure-server-enabled": True,
        "secure-client-auth": True,
        "secure-port": 50001,
    }
    partial = model("no gnxi server\nno gnxi secure-server\n")["gnmi"]
    assert partial == {"server-enabled": False, "secure-server-enabled": False}
    result = check_device("iosxe", PLAIN + SECURE.replace("50001", "50000")).candidate
    assert "iosxe-gnxi-cleartext-listener" in result.issues
    assert "iosxe-gnxi-listener-port-conflict" in result.issues
    assert "iosxe-gnxi-trustpoint" in {i.code for i in result.unresolved}
    assert not check_device("iosxe", CA + SECURE).candidate.unresolved


def test_secure_defaults_are_not_assumed():
    issues = check_device("iosxe", "gnxi secure-server\n").candidate.issues
    assert "iosxe-gnxi-client-authentication-not-explicit" in issues
    assert "iosxe-gnxi-trustpoint-unspecified" in issues
    assert "iosxe-gnxi-cleartext-listener" not in issues
    assert (
        "iosxe-gnxi-listener-port-conflict"
        in check_device(
            "iosxe", "gnxi server\ngnxi port 9339\ngnxi secure-server\n"
        ).candidate.issues
    )


def test_named_and_inline_do_not_share_settings():
    data = model(CHANGE + DIRECT + PEER + TLS)
    named, inline = data["subscription"]
    assert named["receiver-name"] == "LAB-COLLECTOR"
    assert named["on-change"] is True
    assert "period-centiseconds" not in named and "receiver" not in named
    assert "receiver-name" not in inline and "on-change" not in inline
    assert inline["period-centiseconds"] == 10000
    assert data["protocol-receiver"] == [
        {
            "name": "LAB-COLLECTOR",
            "hostname": "collector.example.invalid",
            "port": 57500,
            "protocol": "grpc-tls",
            "grpc-profile": "LAB-PROFILE",
        }
    ]
    assert data["grpc-profile"] == [
        {"name": "LAB-PROFILE", "ca-trustpoint": "LAB-CA", "id-trustpoint": "LAB-ID"}
    ]
    assert model(CHANGE.replace(" source-vrf OPS\n", "")) != model(CHANGE)


def test_receiver_and_trust_bindings():
    def missing(text):
        return {i.code for i in check_device("iosxe", text).candidate.unresolved}

    assert missing(CHANGE) == {"iosxe-telemetry-source-vrf", "iosxe-telemetry-receiver"}
    cfg = CHANGE.replace(" source-vrf OPS\n", "") + PEER
    assert missing(cfg) == {"iosxe-telemetry-grpc-profile"}
    assert missing(cfg + TLS) == {"iosxe-grpc-ca-trustpoint", "iosxe-grpc-id-trustpoint"}
    assert missing(cfg + TLS + CA) == {"iosxe-grpc-id-trustpoint"}
    full = cfg + TLS + CA + CA.replace("LAB-CA", "LAB-ID")
    assert not missing(full)
    assert (
        "iosxe-telemetry-on-change-path-review-required"
        in check_device("iosxe", full).candidate.issues
    )


@pytest.mark.parametrize(
    "bad",
    [
        "gnxi\ngnxi\n",
        "gnxi server\nno gnxi server\n",
        SECURE + "gnxi secure-port 1\n",
        "gnxi port 0\n",
        "gnxi port 01\n",
        "gnxi secure-port 65536\n",
        "gnxi\n gnxi server\n",
        "gnxi secure-trustpoint a b\n",
        "gnxi secure-client-auth false\n",
        PEER + PEER,
        TLS + TLS,
        CHANGE + CHANGE,
        CHANGE + " update-policy periodic 5000\n",
        CHANGE + " receiver ip address 192.0.2.12 1000 protocol grpc-tcp\n",
        CHANGE.replace(" receiver-type protocol\n", ""),
        CHANGE.replace(" receiver name LAB-COLLECTOR\n", ""),
        CHANGE.replace("source-vrf OPS", "source-vrf OPS more"),
        CHANGE + " source-vrf LAB\n",
        CHANGE.replace(" receiver name", "  receiver name"),
        PEER.replace("collector.example.invalid", "-bad..name"),
        PEER.replace("57500", "0"),
        PEER.replace("host name collector.example.invalid", "host ip 239.1.2.3"),
        PEER + " host ip 192.0.2.1 50000\n",
        PEER.replace("grpc-tls", "grpc-tcp"),
        PEER.replace(" profile LAB-PROFILE", ""),
        TLS.replace(" ca-trustpoint LAB-CA\n", ""),
        TLS + " id-trustpoint LAB-ID\n",
        TLS.replace(" id-trustpoint", "  id-trustpoint"),
    ],
)
def test_reject_ambiguous_or_incomplete_settings(bad):
    with pytest.raises(ConfigError):
        parse("iosxe", bad)


@pytest.mark.parametrize(
    "field,value",
    [
        ("server-enabled", 1),
        ("secure-server-enabled", None),
        ("process-enabled", False),
        ("secure-client-auth", 0),
        ("port", True),
        ("secure-port", 0),
        ("secure-trustpoint", "a\nb"),
    ],
)
def test_invalid_direct_model(field, value):
    with pytest.raises(ConfigError):
        validate_telemetry({"profile": "iosxe", "gnmi": {field: value}})


def test_direct_changes_cannot_cross_dialects_or_mix_receivers():
    data = parse("iosxe", CHANGE + PEER + TLS)
    bad = deepcopy(data)
    bad[ROOT]["telemetry"]["subscription"][0]["receiver"] = model(DIRECT)["subscription"][0][
        "receiver"
    ]
    with pytest.raises(ConfigError):
        validate(bad)
    for profile in ("ios", "iosxr", "iosxe_sdwan", "eos", "nxos"):
        with pytest.raises(ConfigError):
            translate(profile, data)
