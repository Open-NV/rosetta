import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.nxos_otv import Projection, lines, render, validate


def project(native):
    p = Projection("nxos")
    for statement in inspect("nxos", native).statements:
        p.consume(statement)
    return p.data()


def test_basic_nexus7k_overlay_round_trip():
    native = (
        "feature otv\notv site-vlan 100\notv site-identifier 0x1234\n"
        "interface overlay 1\n otv join-interface ethernet 2/1\n"
        " otv control-group 239.1.1.1\n otv extend-vlan 220\n no shutdown\n"
    )
    data = project(native)
    assert data == {
        "profile": "nxos",
        "site-vlan": 100,
        "site-identifier": "0x1234",
        "overlay-interface": [
            {
                "id": 1,
                "join-interface": "ethernet 2/1",
                "control-group": "239.1.1.1",
                "extend-vlan": [220],
                "enabled": True,
            }
        ],
    }
    assert render("nxos", data) == (
        "otv site-vlan 100\notv site-identifier 0x1234\ninterface overlay 1\n"
        " otv join-interface ethernet 2/1\n otv control-group 239.1.1.1\n"
        " otv extend-vlan 220\n no shutdown\n"
    )


def test_ranges_and_multicast_data_groups():
    data = project(
        "otv site-identifier 0x2\ninterface overlay 3\n"
        " otv join-interface port-channel 22\n otv control-group 239.1.1.3\n"
        " otv data-group 232.1.1.0/28\n otv data-group 232.1.2.0/24\n"
        " otv extend-vlan 2,5-7,4048\n"
    )
    row = data["overlay-interface"][0]
    assert row["extend-vlan"] == [2, 5, 6, 7, 4048]
    assert row["data-group"] == ["232.1.1.0/28", "232.1.2.0/24"]
    assert " otv extend-vlan 2,5-7,4048" in lines(data)


@pytest.mark.parametrize(
    "native",
    [
        "interface overlay 65536\n",
        "otv site-identifier 0x0\n",
        "interface overlay 1\n otv join-interface ethernet 2/1 extra\n",
        "interface overlay 1\n otv control-group 192.0.2.1\n",
        "interface overlay 1\n otv extend-vlan 10-2\n",
        "interface overlay 1\n otv extend-vlan 4094\n",
        "otv site-vlan 100\ninterface overlay 1\n otv extend-vlan 100\n",
        "otv site-identifier 0x1\ninterface overlay 1\n otv extend-vlan add 10\n otv extend-vlan 11\n",
    ],
)
def test_malformed_or_ambiguous_config_rejected(native):
    with pytest.raises(ConfigError):
        project(native)


def test_duplicate_overlay_and_site_commands_rejected():
    for native in (
        "otv site-vlan 100\notv site-vlan 101\n",
        "interface overlay 1\ninterface overlay 1\n",
    ):
        with pytest.raises(ConfigError):
            project(native)


def test_profile_must_be_nxos():
    with pytest.raises(ConfigError):
        validate({"profile": "iosxe"})


BASE = (
    "feature otv\notv site-identifier 0x1234\notv site-vlan 100\n"
    "interface overlay 3\n otv join-interface ethernet 2/1\n"
    " otv control-group 239.1.1.3\n"
)


def test_overlay_deltas_require_a_base_and_resolve_only_the_supplied_membership():
    from opennv_rosetta import check_device, parse, translate

    native = (
        BASE + " otv extend-vlan 5-7\n otv extend-vlan add 11,19-20\n otv extend-vlan remove 7,19\n"
    )
    candidate = parse("nxos", native)
    output = translate("nxos", candidate)
    assert " otv extend-vlan 5-6,11,20\n" in output
    assert parse("nxos", output) == candidate
    result = check_device("nxos", native).candidate
    assert result.round_trip and not result.passed
    assert {r.code for r in result.unresolved} == {
        "nxos-otv-site-vlan",
        "nxos-otv-join-interface",
        "nxos-otv-extended-vlans",
    }
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)
    missing = check_device("nxos", native.removeprefix("feature otv\n")).candidate
    assert "nxos-otv-feature" in {r.code for r in missing.unresolved}


@pytest.mark.parametrize(
    "extra",
    [
        "extend-vlan add 220",
        "extend-vlan remove 220",
        "extend-vlan 1\n otv extend-vlan remove 1",
        "extend-vlan 1\n otv extend-vlan remove 2",
        "extend-vlan 1\n otv extend-vlan add 1",
        "extend-vlan 3967-4048",
        "extend-vlan 1-4093",
        "extend-vlan 99-101",
        "extend-vlan " + "9" * 4500,
        "data-group 232.0.0.0/24\n otv data-group 232.0.0.0/26",
    ],
)
def test_vlans_and_groups_reject_unknown_or_conflicting_state(extra):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse("nxos", BASE + " otv " + extra + "\n")


def test_site_identifier_mac_form_is_still_32_bit():
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse("nxos", BASE.replace("0x1234", "0001.0000.0000"))
