"""Scope and merge regressions for IOS-family OSPFv3 controls."""

import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate
from opennv_rosetta.references import check_references


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_merge_rejects_changing_interface_process(profile):
    base = parse(
        profile,
        """ipv6 router ospf 10
 router-id 192.0.2.10
interface Ethernet0
 ipv6 ospf 10 area 0
 ipv6 ospf cost 25
""",
    )
    candidate = parse(
        profile,
        """ipv6 router ospf 11
 router-id 192.0.2.11
interface Ethernet0
 ipv6 ospf 11 area 0
 ipv6 ospf hello-interval 5
""",
    )

    with pytest.raises(ConfigError):
        merge(candidate, base)


def test_iosxe_address_family_exit_is_matched_and_round_trips():
    native = """router ospfv3 10
 router-id 192.0.2.10
 address-family ipv6 unicast
 exit-address-family
"""

    model = parse("iosxe", native)
    rendered = translate("iosxe", model)

    assert " address-family ipv6 unicast\n exit-address-family\n" in rendered
    assert parse("iosxe", rendered) == model


@pytest.mark.parametrize(
    "native",
    [
        "exit-address-family\n",
        "router ospfv3 10\n address-family ipv6 unicast\nrouter ospfv3 11\n exit-address-family\n",
    ],
)
def test_iosxe_rejects_unmatched_address_family_exit(native):
    with pytest.raises(ConfigError, match="Unmatched address family exit"):
        parse("iosxe", native)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_classic_attachment_accepts_process_qualified_ospfv3_controls(profile):
    native = """ipv6 router ospf 10
 router-id 192.0.2.10
interface Ethernet0
 ipv6 ospf 10 area 0
 ospfv3 10 hello-interval 5
"""

    model = parse(profile, native)
    controls = model[ROOT]["interfaces"]["interface"][0]["config"]["ospfv3"]

    assert controls["ospfv3-options"] == [
        {"scope": "process", "process": "10", "hello-interval": 5}
    ]
    assert parse(profile, translate(profile, model)) == model


def test_references_cover_scoped_process_and_vyos_bfd_profile():
    missing_process = parse("iosxe", "interface Ethernet0\n ospfv3 25 cost 40\n")
    assert [issue.code for issue in check_references(missing_process)] == [
        "interface-ospfv3-process"
    ]

    missing_bfd = parse(
        "vyos",
        """set protocols ospfv3 parameters router-id 192.0.2.3
set protocols ospfv3 interface eth3 area 0
set protocols ospfv3 interface eth3 bfd profile LAB
""",
    )
    assert [issue.code for issue in check_references(missing_bfd)] == ["ospfv3-bfd-profile"]

    resolved_bfd = parse(
        "vyos",
        """set protocols ospfv3 parameters router-id 192.0.2.3
set protocols ospfv3 interface eth3 area 0
set protocols ospfv3 interface eth3 bfd profile LAB
set protocols bfd profile LAB interval transmit 300
set protocols bfd profile LAB interval receive 300
set protocols bfd profile LAB interval multiplier 3
""",
    )
    assert check_references(resolved_bfd) == ()
