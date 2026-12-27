import pytest

from opennv_rosetta.model import ConfigError, merge, validate
from opennv_rosetta.native import inspect
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate


def translated(profile, native):
    candidate = parse(profile, native)
    return candidate, translate(profile, candidate)


@pytest.mark.parametrize(
    ("profile", "native"),
    [
        (
            "ios",
            "router isis CORE\n net 49.0001.0000.0000.0001.00\n is-type level-1-2\n"
            " metric-style wide\n passive-interface Loopback0\n"
            "interface Ethernet0/0\n ip router isis CORE\n isis metric 40 level-1\n",
        ),
        (
            "iosxe",
            "router isis CORE\n net 49.0001.0000.0000.0001.00\n is-type level-2-only\n"
            "interface GigabitEthernet1\n ip router isis CORE\n isis metric 55\n",
        ),
        (
            "nxos",
            "feature isis\nrouter isis FABRIC\n net 49.0001.0000.0000.0002.00\n"
            " is-type level-2\n address-family ipv4 unicast\n"
            "interface Ethernet1/1\n ip router isis FABRIC\n isis circuit-type level-2\n"
            " isis metric 80 level-2\n medium p2p\n isis passive level-2\n",
        ),
        (
            "eos",
            "router isis CORE\n net 49.0001.0000.0000.0003.00\n is-type level-1-2\n"
            " address-family ipv4 unicast\n passive-interface Loopback0\n"
            "interface Ethernet1\n isis enable CORE\n isis metric 25\n",
        ),
        (
            "iosxr",
            "router isis CORE\n net 49.0001.0000.0000.0004.00\n is-type level-1-2\n"
            " address-family ipv4 unicast\n  metric-style wide\n"
            " interface GigabitEthernet0/0/0/0\n  circuit-type level-1-2\n"
            "  point-to-point\n  address-family ipv4 unicast\n   metric 35\n",
        ),
        (
            "vyos",
            "set protocols isis net 49.0001.0000.0000.0005.00\n"
            "set protocols isis level level-1-2\nset protocols isis metric-style wide\n"
            "set protocols isis interface eth0 circuit-type level-1-2\n"
            "set protocols isis interface eth0 metric 75\n"
            "set protocols isis interface eth0 network point-to-point\n"
            "set protocols isis interface lo passive\n",
        ),
    ],
)
def test_profile_round_trip(profile, native):
    candidate, rendered = translated(profile, native)
    reparsed = parse(profile, rendered)
    assert reparsed == candidate


def test_multiple_nets_must_share_system_id():
    source = "router isis CORE\n net 49.0001.0000.0000.0001.00\n net 49.0001.0000.0000.0002.00\n"
    with pytest.raises(ConfigError, match="system ID"):
        parse("ios", source)


def test_invalid_net_selector_and_length_rejected():
    for net in ("49.0001.0000.0000.0001.01", "49.0001.0000.0000.01"):
        with pytest.raises(ConfigError):
            parse("ios", f"router isis CORE\n net {net}\n")


def test_duplicate_net_with_alternate_separator_layout_rejected():
    with pytest.raises(ConfigError, match="Duplicate IS-IS NET"):
        parse(
            "ios",
            "router isis CORE\n net 49.0001.0000.0000.0001.00\n net 49000100000000000100\n",
        )


def test_xr_wide_metric_style_scope_is_not_broadened():
    native = (
        "router isis CORE\n net 49.0001.0000.0000.0001.00\n"
        " address-family ipv4 unicast\n  metric-style wide\n"
        " address-family ipv6 unicast\n"
    )
    with pytest.raises(ConfigError, match="one address family"):
        parse("iosxr", native)


def test_nxos_requires_feature_isis():
    with pytest.raises(ConfigError, match="feature activation"):
        parse(
            "nxos",
            "router isis FABRIC\n net 49.0001.0000.0000.0001.00\n address-family ipv4 unicast\n",
        )


def test_unknown_or_unscoped_isis_command_fails_closed():
    with pytest.raises(ConfigError, match="outside the typed profile"):
        parse("iosxe", "router isis CORE\n net 49.0001.0000.0000.0001.00\n metric-style narrow\n")


def test_ios_wide_interface_metric_requires_wide_style():
    with pytest.raises(ConfigError, match="wide style"):
        parse(
            "ios",
            "router isis CORE\n net 49.0001.0000.0000.0001.00\n"
            "interface Ethernet0/0\n ip router isis CORE\n isis metric 64\n",
        )


def test_metric_zero_rejected():
    with pytest.raises(ConfigError, match="metric"):
        parse(
            "iosxe",
            "router isis CORE\n net 49.0001.0000.0000.0001.00\n metric-style wide\n"
            "interface GigabitEthernet1\n ip router isis CORE\n isis metric 0\n",
        )


def test_cross_profile_render_rejected():
    candidate = parse("ios", "router isis CORE\n net 49.0001.0000.0000.0001.00\n")
    with pytest.raises(ConfigError, match="profile"):
        translate("iosxe", candidate)


def test_merge_cannot_change_process_profile():
    ios = parse("ios", "router isis CORE\n net 49.0001.0000.0000.0001.00\n")
    iosxe = parse("iosxe", "router isis CORE\n net 49.0001.0000.0000.0001.00\n")
    with pytest.raises(ConfigError, match="process profiles"):
        merge(iosxe, ios)


def test_direct_candidate_unknown_field_rejected():
    candidate = parse("ios", "router isis CORE\n net 49.0001.0000.0000.0001.00\n")
    candidate["opennv-rosetta:device"]["routing"]["isis-process"][0]["mystery"] = True
    with pytest.raises(ConfigError):
        validate(candidate)


def test_statement_context_keeps_router_scope():
    source = "router isis CORE\n net 49.0001.0000.0000.0001.00\n"
    assert inspect("ios", source).statements[1].parents == ("router isis CORE",)
