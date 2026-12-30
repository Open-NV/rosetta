import pytest

from opennv_rosetta import arp_inspection
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect


def project(profile, native):
    result = arp_inspection.Projection(profile)
    for statement in inspect(profile, native).statements:
        assert result.cli(statement) is True
    return result.data()


def test_ios_3750x_static_host_acl_and_static_filter_roundtrip():
    native = """arp access-list STATIC-HOSTS
 permit ip host 192.0.2.10 mac host 0000.0000.0010
 permit ip host 192.0.2.11 mac host 0000.0000.0011
ip arp inspection filter STATIC-HOSTS vlan 10-12,20 static"""
    expected = {
        "profile": "ios",
        "arp-acl": [
            {
                "name": "STATIC-HOSTS",
                "permit": [
                    {"ipv4": "192.0.2.10", "mac": "0000.0000.0010"},
                    {"ipv4": "192.0.2.11", "mac": "0000.0000.0011"},
                ],
            }
        ],
        "filter": [{"name": "STATIC-HOSTS", "vlan": [10, 11, 12, 20], "static": True}],
    }
    assert project("ios", native) == expected
    assert arp_inspection.render(expected) == [
        "arp access-list STATIC-HOSTS",
        " permit ip host 192.0.2.10 mac host 0000.0000.0010",
        " permit ip host 192.0.2.11 mac host 0000.0000.0011",
        "ip arp inspection filter STATIC-HOSTS vlan 10-12,20 static",
    ]
    assert arp_inspection.static_vlans(expected) == {10, 11, 12, 20}


def test_iosxe_dhcp_fallback_filter_does_not_mark_static_vlans():
    expected = project(
        "iosxe",
        "arp access-list LAB\n permit ip host 198.51.100.25 mac host 00aa.bbcc.ddee\n"
        "ip arp inspection filter LAB vlan 100-101",
    )
    assert expected["filter"] == [{"name": "LAB", "vlan": [100, 101]}]
    assert arp_inspection.static_vlans(expected) == set()
    assert arp_inspection.render(expected)[-1] == "ip arp inspection filter LAB vlan 100-101"


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_empty_projection(profile):
    assert arp_inspection.Projection(profile).data() == {}


@pytest.mark.parametrize(
    "native",
    [
        "arp access-list A\n permit ip any mac any\nip arp inspection filter A vlan 10",
        "arp access-list A\n permit ip host 192.0.2.1 mac host 0100.0000.0001\n"
        "ip arp inspection filter A vlan 10",
        "arp access-list A\n permit ip host 192.0.2.1 mac host 0000.0000.0001\n"
        "ip arp inspection filter UNKNOWN vlan 10",
        "arp access-list A\n permit ip host 192.0.2.1 mac host 0000.0000.0001\n"
        "ip arp inspection filter A vlan 10\nip arp inspection filter A vlan 11",
        "arp access-list A\n permit ip host 192.0.2.1 mac host 0000.0000.0001\n"
        "ip arp inspection filter A vlan 10-12\nip arp inspection filter A vlan 12-13",
    ],
)
def test_native_rejections(native):
    with pytest.raises(ConfigError):
        project("ios", native)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "iosxr", "arp-acl": [], "filter": []},
        {"profile": "ios", "arp-acl": [], "filter": []},
        {
            "profile": "ios",
            "arp-acl": [{"name": "A", "permit": [{"ipv4": "224.0.0.1", "mac": "0000.0000.0001"}]}],
            "filter": [{"name": "A", "vlan": [10], "static": False}],
        },
        {
            "profile": "iosxe",
            "arp-acl": [{"name": "A", "permit": [{"ipv4": "192.0.2.1", "mac": "0000.0000.0001"}]}],
            "filter": [{"name": "A", "vlan": [10, 10]}],
        },
        {
            "profile": "iosxe",
            "arp-acl": [{"name": "A", "permit": [{"ipv4": "192.0.2.1", "mac": "0000.0000.0001"}]}],
            "filter": [{"name": "MISSING", "vlan": [10]}],
        },
        {
            "profile": "iosxe",
            "arp-acl": [{"name": "A", "permit": [{"ipv4": "192.0.2.1", "mac": "0000.0000.0001"}]}],
            "filter": [{"name": "A", "vlan": [0]}],
        },
    ],
)
def test_invalid_typed_candidates(data):
    with pytest.raises(ConfigError):
        arp_inspection.validate(data)


def test_profile_and_duplicate_rejections():
    with pytest.raises(ConfigError):
        arp_inspection.Projection("nxos")
    with pytest.raises(ConfigError):
        project(
            "iosxe",
            "arp access-list A\n permit ip host 192.0.2.1 mac host 0000.0000.0001\n"
            " permit ip host 192.0.2.1 mac host 0000.0000.0001\n"
            "ip arp inspection filter A vlan 10",
        )
