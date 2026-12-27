import pytest

from opennv_rosetta.bfd import BFD, render, validate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect


def project(platform, native):
    result = BFD()
    for stmt in inspect(platform, native).statements:
        if platform == "vyos":
            accepted = result.vyos(stmt)
        else:
            accepted = result.cli(platform, stmt)
        if accepted is False and (not stmt.parents or stmt.command == "commit"):
            continue
        assert accepted
    return result.data()


def test_eos_interface_timer_fields_are_milliseconds_and_not_activation():
    data = project("eos", "interface ethernet 3\n bfd interval 300 min-rx 600 multiplier 5")
    assert data["setting"] == [
        {
            "id": "interface-Ethernet3",
            "profile": "eos",
            "kind": "interface-timers",
            "interface": "Ethernet3",
            "transmit-interval-ms": 300,
            "receive-interval-ms": 600,
            "multiplier": 5,
        }
    ]
    assert render("eos", data) == [
        "interface ethernet 3",
        " bfd interval 300 min-rx 600 multiplier 5",
    ]


def test_iosxe_ospf_protocol_activation_is_not_timer_configuration():
    data = project("iosxe", "router ospf 120\n bfd all-interfaces")
    row = data["setting"][0]
    assert row["kind"] == "protocol-binding"
    assert row["scope"] == "all-interfaces"
    assert "transmit-interval-ms" not in row
    assert render("iosxe", data) == ["router ospf 120", " bfd all-interfaces"]


def test_xr_interface_fast_detect_can_combine_mode_and_family():
    data = project(
        "iosxr",
        "interface Bundle-Ether10\n bfd mode ietf\n bfd address-family ipv4 fast-detect\ncommit",
    )
    assert data["setting"] == [
        {
            "id": "interface-Bundle-Ether10",
            "profile": "iosxr",
            "kind": "interface-detection",
            "interface": "Bundle-Ether10",
            "mode": "ietf",
            "ipv4-fast-detect": True,
        }
    ]
    assert render("iosxr", data) == [
        "interface Bundle-Ether10",
        " bfd mode ietf",
        " bfd address-family ipv4 fast-detect",
    ]


def test_vyos_peer_and_named_profile_are_distinct():
    data = project(
        "vyos",
        """set protocols bfd profile LAB interval transmit 300
set protocols bfd profile LAB interval receive 450
set protocols bfd profile LAB interval multiplier 4
set protocols bfd peer 192.0.2.9 multihop
set protocols bfd peer 192.0.2.9 source address 192.0.2.1
set protocols bfd peer 192.0.2.9 interval transmit 250
set protocols bfd peer 192.0.2.9 interval receive 400
set protocols bfd peer 192.0.2.9 interval multiplier 5
""",
    )
    assert len(data["setting"]) == 2
    profile, peer = data["setting"]
    assert profile["kind"] == "named-profile" and profile["transmit-interval-ms"] == 300
    assert peer["kind"] == "peer-session" and peer["multihop"] is True
    assert peer["peer"] == "192.0.2.9" and peer["source-address"] == "192.0.2.1"
    assert render("vyos", data) == [
        "set protocols bfd profile LAB interval transmit 300",
        "set protocols bfd profile LAB interval receive 450",
        "set protocols bfd profile LAB interval multiplier 4",
        "set protocols bfd peer 192.0.2.9 multihop",
        "set protocols bfd peer 192.0.2.9 interval transmit 250",
        "set protocols bfd peer 192.0.2.9 interval receive 400",
        "set protocols bfd peer 192.0.2.9 interval multiplier 5",
        "set protocols bfd peer 192.0.2.9 source address 192.0.2.1",
    ]


@pytest.mark.parametrize(
    "native",
    [
        "interface ethernet 3\n bfd interval 49 min-rx 300 multiplier 3",
        "interface ethernet 3\n bfd interval 300 min-rx 300 multiplier 2",
        "interface ethernet 3\n bfd interval 300 min-rx 300 multiplier 3 echo",
        "router ospf 120\n bfd all-interfaces strict-mode",
    ],
)
def test_cli_rejects_invalid_or_unmodeled_forms(native):
    platform = "iosxe" if native.startswith("router") else "eos"
    parser = BFD()
    statements = inspect(platform, native).statements
    assert parser.cli(platform, statements[0]) is False
    try:
        accepted = parser.cli(platform, statements[1])
    except ConfigError:
        return
    assert accepted is False


def test_vyos_rejects_invalid_peer_and_unknown_leaf():
    for native in (
        "set protocols bfd peer 999.999.999.999 interval transmit 300",
        "set protocols bfd peer 192.0.2.1 unknown-setting 250",
        "set protocols bfd peer 192.0.2.1 interval transmit 1",
    ):
        stmt = inspect("vyos", native).statements[0]
        if "999.999" in native or native.endswith("transmit 1"):
            with pytest.raises(ConfigError):
                BFD().vyos(stmt)
        else:
            assert BFD().vyos(stmt) is False


def test_model_rejects_cross_profile_missing_and_unknown_fields():
    valid = {
        "setting": [
            {
                "id": "p",
                "profile": "eos",
                "kind": "interface-timers",
                "interface": "Ethernet1",
                "transmit-interval-ms": 300,
                "receive-interval-ms": 300,
                "multiplier": 3,
            }
        ]
    }
    with pytest.raises(ConfigError):
        validate(valid, expected_profile="nxos")
    with pytest.raises(ConfigError):
        validate({"setting": [{"id": "p", "profile": "eos", "kind": "interface-timers"}]})
    with pytest.raises(ConfigError):
        validate(
            {
                "setting": [
                    {
                        "id": "p",
                        "profile": "eos",
                        "kind": "interface-timers",
                        "interface": "Ethernet1",
                        "transmit-interval-ms": 300,
                        "receive-interval-ms": 300,
                        "multiplier": 3,
                        "peer": "192.0.2.2",
                    }
                ]
            },
        )


def test_duplicate_native_timer_and_peer_fields_fail_closed():
    parser = BFD()
    statements = inspect(
        "eos",
        "interface Ethernet3\n bfd interval 300 min-rx 300 multiplier 3\n bfd interval 400 min-rx 400 multiplier 4",
    ).statements
    assert parser.cli("eos", statements[0]) is False
    parser.cli("eos", statements[1])
    with pytest.raises(ConfigError):
        parser.cli("eos", statements[2])

    parser = BFD()
    first, second = inspect(
        "vyos",
        "set protocols bfd peer 192.0.2.1 interval transmit 300\nset protocols bfd peer 192.0.2.1 interval transmit 400",
    ).statements
    parser.vyos(first)
    with pytest.raises(ConfigError):
        parser.vyos(second)


def test_vyos_multihop_requires_source_and_ipv6_peer_requires_source():
    with pytest.raises(ConfigError):
        validate(
            {
                "setting": [
                    {
                        "id": "peer-192.0.2.1",
                        "profile": "vyos",
                        "kind": "peer-session",
                        "peer": "192.0.2.1",
                        "multihop": True,
                    }
                ]
            }
        )
    with pytest.raises(ConfigError):
        validate(
            {
                "setting": [
                    {
                        "id": "peer-2001:db8::2",
                        "profile": "vyos",
                        "kind": "peer-session",
                        "peer": "2001:db8::2",
                        "transmit-interval-ms": 300,
                    }
                ]
            }
        )
