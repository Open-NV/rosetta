import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.references import check_references
from opennv_rosetta.render import translate


def round_trip(profile, native):
    candidate = parse(profile, native)
    rendered = translate(profile, candidate)
    assert parse(profile, rendered) == candidate
    return candidate, rendered


@pytest.mark.parametrize("interface", ["Ethernet1/2", "ethernet 1/3"])
def test_nxos_isis_ethernet_aliases_attach_and_render(interface):
    native = (
        "feature isis\nrouter isis FABRIC\n"
        " net 49.0001.0000.0000.0002.00\n is-type level-2\n"
        " address-family ipv4 unicast\n address-family ipv6 unicast\n"
        f"interface {interface}\n ip router isis FABRIC\n"
        " isis metric 120 level-2\n isis passive level-2\n medium p2p\n"
    )
    candidate, rendered = round_trip("nxos", native)
    process = candidate["opennv-rosetta:device"]["routing"]["isis-process"][0]
    assert process["address-family"] == ["ipv4-unicast", "ipv6-unicast"]
    assert process["interface"][0]["enabled"] is True
    assert process["interface"][0]["metric-level-2"] == 120
    assert process["interface"][0]["passive-level"] == "level-2-only"
    assert "ip router isis FABRIC" in rendered
    assert "isis metric 120 level-2" in rendered


def test_nxos_rejects_unsupported_levels_parents_and_nested_af_commands():
    cases = [
        "feature isis\nrouter isis FABRIC\n net 49.0001.0000.0000.0002.00\n is-type level-3\n",
        "feature isis\nrouter isis FABRIC\n net 49.0001.0000.0000.0002.00\n address-family ipv4 unicast\n metric-style wide\n",
        "feature isis\nrouter isis FABRIC\n net 49.0001.0000.0000.0002.00\n address-family ipv4 unicast\n address-family ipv4 unicast\n",
        "feature isis\nrouter isis FABRIC\n net 49.0001.0000.0000.0002.00\n address-family ipv4 unicast\n",
    ]
    for native in cases[:3]:
        with pytest.raises(ConfigError):
            parse("nxos", native)
    with pytest.raises(ConfigError, match="outside the typed profile"):
        parse("nxos", cases[3] + "interface Ethernet1/8\n isis passive\n")


def test_nxos_ipv6_activation_is_preserved_and_requires_ipv6_family():
    base = (
        "feature isis\nrouter isis FABRIC6\n net 49.0001.0000.0000.0006.00\n"
        " address-family ipv4 unicast\n address-family ipv6 unicast\n"
        "interface ethernet 1/3\n ipv6 router isis FABRIC6\n"
    )
    candidate, rendered = round_trip("nxos", base)
    assert "ipv6 router isis FABRIC6" in rendered
    process = candidate["opennv-rosetta:device"]["routing"]["isis-process"][0]
    assert process["interface"][0]["activation-family"] == ["ipv6"]
    with pytest.raises(ConfigError, match="requires the IPv6 address family"):
        parse("nxos", base.replace(" address-family ipv6 unicast\n", ""))


@pytest.mark.parametrize(
    "activations",
    [
        "ip router isis DUAL\n ipv6 router isis DUAL\n",
        "ipv6 router isis DUAL\n ip router isis DUAL\n",
    ],
)
def test_nxos_dual_stack_interface_activations_round_trip_in_either_order(activations):
    native = (
        "feature isis\nrouter isis DUAL\n"
        " net 49.0001.0000.0000.0010.00\n net 49.0002.0000.0000.0010.00\n"
        " is-type level-1-2\n address-family ipv4 unicast\n address-family ipv6 unicast\n"
        " set-overload-bit on-startup 60\n"
        "interface Ethernet1/4\n "
        + activations.replace("\n ", "\n ")
        + " isis metric 40 level-1\n isis metric 60 level-2\n"
    )
    candidate, rendered = round_trip("nxos", native)
    row = candidate["opennv-rosetta:device"]["routing"]["isis-process"][0]
    assert row["net"] == ["49.0001.0000.0000.0010.00", "49.0002.0000.0000.0010.00"]
    assert row["overload-mode"] == "on-startup"
    assert row["overload-seconds"] == 60
    assert row["interface"][0]["activation-family"] == ["ipv4", "ipv6"]
    assert row["interface"][0]["metric-level-1"] == 40
    assert row["interface"][0]["metric-level-2"] == 60
    assert rendered.count("\nrouter isis DUAL\n") == 1
    assert "ip router isis DUAL" in rendered
    assert "ipv6 router isis DUAL" in rendered


@pytest.mark.parametrize(
    ("activation", "expected"),
    [("ip router isis SINGLE", ["ipv4"]), ("ipv6 router isis SINGLE", ["ipv6"])],
)
def test_nxos_single_family_activation_forms_are_independent(activation, expected):
    native = (
        "feature isis\nrouter isis SINGLE\n net 49.0001.0000.0000.0011.00\n"
        " address-family ipv4 unicast\n address-family ipv6 unicast\n"
        f"interface Ethernet1/5\n {activation}\n"
    )
    candidate, rendered = round_trip("nxos", native)
    row = candidate["opennv-rosetta:device"]["routing"]["isis-process"][0]["interface"][0]
    assert row["activation-family"] == expected
    assert activation in rendered


def test_nxos_duplicate_interface_metric_and_profile_target_isolation():
    native = (
        "feature isis\nrouter isis FABRIC\n net 49.0001.0000.0000.0002.00\n"
        " address-family ipv4 unicast\n"
        "interface Ethernet1/2\n ip router isis FABRIC\n isis metric 20\n"
        " isis metric 30\n"
    )
    with pytest.raises(ConfigError, match="Duplicate IS-IS setting"):
        parse("nxos", native)
    good = native.replace(" isis metric 20\n isis metric 30\n", " isis metric 20\n")
    candidate = parse("nxos", good)
    with pytest.raises(ConfigError):
        translate("eos", candidate)


def test_eos_passive_metric_ipv6_family_and_ethernet_aliases():
    native = (
        "router isis CORE\n net 49.0001.0000.0000.0003.00\n"
        " is-type level-1-2\n address-family ipv4 unicast\n"
        " address-family ipv6 unicast\n"
        "interface Ethernet5\n isis enable CORE\n isis metric 35\n isis passive\n"
    )
    candidate, rendered = round_trip("eos", native)
    process = candidate["opennv-rosetta:device"]["routing"]["isis-process"][0]
    assert process["address-family"] == ["ipv4-unicast", "ipv6-unicast"]
    assert process["interface"][0]["metric"] == 35
    assert process["interface"][0]["passive"] is True
    assert "address-family ipv6 unicast" in rendered
    assert "isis metric 35" in rendered
    assert "isis passive" in rendered
    # cEOS stores both command forms as the same interface setting.
    passive = native.replace(" isis passive\n", "").replace(
        " address-family ipv6 unicast\n", " address-family ipv6 unicast\n passive ethernet 5\n"
    )
    second, _ = round_trip("eos", passive)
    second_process = second["opennv-rosetta:device"]["routing"]["isis-process"][0]
    assert second == candidate
    assert second_process["interface"][0]["passive"] is True
    assert second_process["interface"][0]["enabled"] is True


@pytest.mark.parametrize("interface", ["Ethernet5", "ethernet 6"])
def test_eos_ethernet_aliases(interface):
    native = (
        "router isis CORE\n net 49.0001.0000.0000.0003.00\n"
        " address-family ipv4 unicast\n"
        f"interface {interface}\n isis enable CORE\n isis metric 25\n"
    )
    candidate, rendered = round_trip("eos", native)
    assert "isis enable CORE" in rendered
    assert "isis metric 25" in rendered
    assert (
        candidate["opennv-rosetta:device"]["routing"]["isis-process"][0]["interface"][0]["metric"]
        == 25
    )


def test_isis_interface_reference_checks_only_in_closed_world_mode():
    candidate = parse(
        "nxos",
        "feature isis\nrouter isis FABRIC\n net 49.0001.0000.0000.0002.00\n"
        " address-family ipv4 unicast\ninterface Ethernet1/2\n ip router isis FABRIC\n",
    )
    candidate["opennv-rosetta:device"].pop("interfaces")
    assert [issue.code for issue in check_references(candidate)] == ["isis-interface"]


def test_eos_router_passive_does_not_create_interface_activation():
    native = (
        "router isis EDGE\n net 49.0001.0000.0000.0020.00\n"
        " address-family ipv4 unicast\n address-family ipv6 unicast\n"
        " set-overload-bit on-startup 90\n passive ethernet 9\n"
    )
    candidate, rendered = round_trip("eos", native)
    process = candidate["opennv-rosetta:device"]["routing"]["isis-process"][0]
    assert process.get("interface", []) == []
    (port,) = candidate["opennv-rosetta:device"]["interfaces"]["interface"]
    assert port["config"] == {"name": "Ethernet9", "eos-isis-passive": True}
    assert process["overload-mode"] == "on-startup"
    assert process["overload-seconds"] == 90
    assert "interface Ethernet9\n isis passive" in rendered
    assert "isis enable" not in rendered
    assert "set-overload-bit on-startup 90" in rendered


@pytest.mark.parametrize(
    ("profile", "command", "rendered_command"),
    [
        ("nxos", "set-overload-bit always", "set-overload-bit always"),
        ("eos", "set-overload-bit", "set-overload-bit"),
    ],
)
def test_profile_specific_manual_overload_forms(profile, command, rendered_command):
    header = "feature isis\n" if profile == "nxos" else ""
    native = (
        f"{header}router isis MANUAL\n net 49.0001.0000.0000.0030.00\n"
        " address-family ipv4 unicast\n"
        f" {command}\n"
    )
    candidate, rendered = round_trip(profile, native)
    process = candidate["opennv-rosetta:device"]["routing"]["isis-process"][0]
    assert process["overload-mode"] == "always"
    assert rendered_command in rendered


def test_passive_ethernet_without_activation_is_eos_specific_and_duplicates_fail():
    native = "interface Ethernet2\n isis passive\n"
    model, rendered = round_trip("eos", native)
    assert "isis enable" not in rendered
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    process = "router isis LAB\n net 49.0001.0000.0000.0002.00\n address-family ipv4 unicast\n"
    for text in (
        process + " passive ethernet 2\n" + native,
        process + "interface Ethernet2\n isis enable LAB\n isis enable LAB\n",
        process + " passive ethernet 2\n passive Ethernet2\n",
    ):
        with pytest.raises(ConfigError):
            parse("eos", text)
