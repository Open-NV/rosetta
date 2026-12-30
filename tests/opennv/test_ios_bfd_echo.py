import pytest

from opennv_rosetta import ROOT, check_device, parse, translate
from opennv_rosetta.bfd import BFD, render, validate, validate_parents
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect


def project(platform, native):
    parser = BFD()
    for stmt in inspect(platform, native).statements:
        if (
            parser.cli(platform, stmt) is False
            and stmt.parents
            and stmt.command.startswith(("bfd ", "no bfd "))
        ):
            raise AssertionError(f"unhandled BFD command: {stmt}")
    return parser.data()


@pytest.mark.parametrize(
    "platform,interface", [("ios", "Ethernet0/1"), ("iosxe", "GigabitEthernet0/0/1")]
)
@pytest.mark.parametrize(
    "echo_line,expected",
    [("bfd echo", True), ("no bfd echo", False), (None, None)],
)
def test_ios_ethernet_echo_state_is_explicit_and_round_trips(
    platform, interface, echo_line, expected
):
    lines = [
        f"interface {interface}",
        " no ip redirects",
        " bfd interval 300 min_rx 400 multiplier 4",
    ]
    if echo_line:
        lines.append(" " + echo_line)
    data = project(platform, "\n".join(lines))
    row = data["setting"][0]
    assert row["profile"] == platform
    assert row["interface"] == interface
    assert row.get("echo-mode") is expected
    output = render(platform, data)
    assert output == [
        f"interface {interface}",
        " bfd interval 300 min_rx 400 multiplier 4",
        *([" " + echo_line] if echo_line else []),
    ]


def device(platform, data, interface, redirects=False):
    config = {}
    if redirects is not None:
        config["ipv4-icmp"] = {"profile": platform, "redirects-enabled": redirects}
    return {
        "routing": {"bfd": data},
        "interfaces": {"interface": [{"name": interface, "config": config}]},
    }


def test_explicit_echo_enable_requires_interface_redirects_disabled():
    interface = "Ethernet0/1"
    data = project(
        "ios", f"interface {interface}\n bfd interval 300 min_rx 400 multiplier 4\n bfd echo"
    )
    with pytest.raises(ConfigError, match="no ip redirects"):
        validate_parents(device("ios", data, interface, redirects=None))
    validate_parents(device("ios", data, interface, redirects=False))


def test_iosxe_explicit_echo_enable_rejects_interface_urpf():
    interface = "GigabitEthernet0/0/1"
    data = project(
        "iosxe",
        f"interface {interface}\n no ip redirects\n bfd interval 300 min_rx 400 multiplier 4\n bfd echo",
    )
    configured = device("iosxe", data, interface, redirects=False)
    configured["interfaces"]["interface"][0]["config"]["urpf"] = {
        "profile": "iosxe",
        "ipv4": {"mode": "loose"},
    }
    with pytest.raises(ConfigError, match="incompatible with interface uRPF"):
        validate_parents(configured)


def test_iosxe_explicit_echo_disable_can_coexist_with_urpf():
    interface = "GigabitEthernet0/0/1"
    data = project(
        "iosxe",
        f"interface {interface}\n bfd interval 300 min_rx 400 multiplier 4\n no bfd echo",
    )
    configured = device("iosxe", data, interface, redirects=None)
    configured["interfaces"]["interface"][0]["config"]["urpf"] = {
        "profile": "iosxe",
        "ipv4": {"mode": "loose"},
    }
    validate_parents(configured)


def test_c8000v_style_single_number_interface_full_translation_round_trip():
    native = """interface GigabitEthernet1
 no ip redirects
 bfd interval 300 min_rx 400 multiplier 4
 bfd echo
"""
    data = parse("iosxe", native)
    row = data["opennv-rosetta:device"]["routing"]["bfd"]["setting"][0]
    assert row["interface"] == "GigabitEthernet1"
    assert row["echo-mode"] is True
    rendered = translate("iosxe", data)
    assert rendered.index("no ip redirects") < rendered.index("bfd echo")
    assert parse("iosxe", rendered) == data


def test_classic_ios_full_translation_keeps_explicit_disabled_echo():
    native = """interface Ethernet0/1
 bfd interval 300 min_rx 400 multiplier 4
 no bfd echo
"""
    data = parse("ios", native)
    row = data["opennv-rosetta:device"]["routing"]["bfd"]["setting"][0]
    assert row["echo-mode"] is False
    assert parse("ios", translate("ios", data)) == data


def test_explicit_echo_disable_does_not_require_redirect_prerequisite():
    interface = "Ethernet0/1"
    data = project(
        "ios", f"interface {interface}\n bfd interval 300 min_rx 400 multiplier 4\n no bfd echo"
    )
    validate_parents(device("ios", data, interface, redirects=None))


@pytest.mark.parametrize(
    "native",
    [
        "interface Ethernet0/1\n bfd interval 300 min_rx 400 multiplier 4\n bfd echo\n no bfd echo",
        "interface Ethernet0/1\n bfd interval 300 min_rx 400 multiplier 4\n bfd echo\n bfd echo",
    ],
)
def test_duplicate_or_conflicting_echo_state_is_rejected(native):
    with pytest.raises(ConfigError, match="Duplicate BFD setting"):
        project("ios", native)


def test_echo_outside_ethernet_scope_is_rejected():
    stmt = inspect("ios", "interface Loopback0\n no bfd echo").statements[-1]
    with pytest.raises(ConfigError, match="Ethernet"):
        BFD().cli("ios", stmt)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "fragment", [" no bfd echo", " bfd echo", "!\nip route static bfd Ethernet 0/1 192.0.2.2"]
)
def test_preserve_independent_settings_but_flag_missing_timers(profile, fragment):
    source = f"interface Ethernet0/1\n no ip redirects\n{fragment}\n"
    model = parse(profile, source)
    rendered = translate(profile, model)
    assert "bfd interval" not in rendered
    assert parse(profile, rendered) == model
    report = check_device(profile, source)
    assert "bfd-interface-timers-missing-review-required" in report.candidate.issues
    data = model[ROOT]["routing"]["bfd"]
    row = data["setting"][0]
    row["multiplier"] = 3
    with pytest.raises(ConfigError, match="Invalid BFD timer fields"):
        validate(data)
    for field in ("static-neighbor", "echo-mode", "multiplier"):
        row.pop(field, None)
    with pytest.raises(ConfigError, match="Invalid BFD timer fields"):
        validate(data)


def test_unknown_echo_variants_remain_unhandled():
    stmt = inspect("ios", "interface Ethernet0/1\n bfd echo accept").statements[-1]
    assert BFD().cli("ios", stmt) is False
