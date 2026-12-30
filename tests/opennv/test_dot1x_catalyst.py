"""IOS and IOS XE wired authenticator interface extensions."""

import copy

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.dot1x import consume, lines, validate


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_host_mode_priority_and_timers_render_independently(profile):
    interface = "GigabitEthernet1/0/10"
    config = {}
    commands = [
        "authentication port-control auto",
        "dot1x pae authenticator",
        "mab",
        "authentication host-mode multi-auth",
        "authentication order mab dot1x",
        "authentication priority dot1x mab",
        "authentication periodic",
        "authentication timer reauthenticate server",
        "dot1x timeout tx-period 15",
        "dot1x timeout quiet-period 30",
        "dot1x max-reauth-req 4",
    ]
    for command in commands:
        assert consume(profile, interface, command, config)

    system = {"dot1x": {"profile": profile, "system-auth-control": True}}
    rows = [{"name": interface, "config": config}]
    assert validate(system, rows)
    rendered = lines(profile, interface, config)
    assert "authentication order mab dot1x\n" in rendered
    assert "authentication priority dot1x mab\n" in rendered
    assert rendered.index("authentication order") < rendered.index("authentication priority")
    assert "authentication timer reauthenticate server\n" in rendered
    assert "dot1x timeout tx-period 15\n" in rendered
    assert "dot1x timeout quiet-period 30\n" in rendered
    assert "dot1x max-reauth-req 4\n" in rendered


@pytest.mark.parametrize(
    ("command", "value"),
    [
        ("authentication host-mode single-host", "single-host"),
        ("authentication host-mode multi-host", "multi-host"),
        ("authentication host-mode multi-domain", "multi-domain"),
        ("authentication timer reauthenticate 1", 1),
        ("authentication timer reauthenticate 65535", 65535),
        ("dot1x timeout tx-period 1", 1),
        ("dot1x timeout tx-period 65535", 65535),
        ("dot1x timeout quiet-period 1", 1),
        ("dot1x timeout quiet-period 65535", 65535),
        ("dot1x max-reauth-req 1", 1),
        ("dot1x max-reauth-req 10", 10),
    ],
)
def test_supported_numeric_boundaries_and_host_modes(command, value):
    config = {"dot1x": {"profile": "iosxe", "port-control": "auto", "pae": "authenticator"}}
    assert consume("iosxe", "GigabitEthernet1/0/10", command, config)
    key = next(
        key
        for prefix, key in (
            ("authentication timer reauthenticate ", "reauthenticate"),
            ("dot1x timeout tx-period ", "tx-period"),
            ("dot1x timeout quiet-period ", "quiet-period"),
            ("dot1x max-reauth-req ", "max-reauth-req"),
            ("authentication host-mode ", "host-mode"),
        )
        if command.startswith(prefix)
    )
    assert config["dot1x"][key] == value


@pytest.mark.parametrize(
    "command",
    [
        "authentication host-mode multi-auth",
        "authentication priority dot1x",
        "authentication periodic",
        "authentication timer reauthenticate server",
        "dot1x timeout tx-period 3",
        "dot1x timeout quiet-period 3",
        "dot1x max-reauth-req 3",
    ],
)
def test_duplicate_interface_settings_are_rejected(command):
    config = {"dot1x": {"profile": "iosxe", "port-control": "auto", "pae": "authenticator"}}
    consume("iosxe", "GigabitEthernet1/0/10", command, config)
    with pytest.raises(ConfigError):
        consume("iosxe", "GigabitEthernet1/0/10", command, config)


@pytest.mark.parametrize(
    "command",
    [
        "authentication host-mode multi-auth extra",
        "authentication priority dot1x dot1x",
        "authentication priority webauth mab",
        "authentication order dot1x webauth dot1x",
        "authentication open",
        "authentication port-control force-authorized",
        "dot1x timeout tx-period 0",
        "dot1x timeout tx-period 65536",
        "dot1x timeout quiet-period 65536",
        "dot1x max-reauth-req 0",
        "dot1x max-reauth-req 11",
        "authentication timer reauthenticate 0",
        "authentication timer reauthenticate 1073741824",
        "authentication timer reauthenticate 12x",
    ],
)
def test_unsupported_commands_and_numeric_values_fail_closed(command):
    with pytest.raises(ConfigError):
        consume("iosxe", "GigabitEthernet1/0/10", command, {})


def test_priority_is_distinct_from_order_and_must_reference_order_methods():
    config = {
        "dot1x": {"profile": "ios", "port-control": "auto", "pae": "authenticator", "mab": True}
    }
    consume("ios", "GigabitEthernet1/0/10", "authentication order mab dot1x", config)
    consume("ios", "GigabitEthernet1/0/10", "authentication priority dot1x mab", config)
    system = {"dot1x": {"profile": "ios", "system-auth-control": True}}
    assert validate(system, [{"name": "GigabitEthernet1/0/10", "config": config}])
    invalid = copy.deepcopy(config)
    invalid["dot1x"]["method-order"] = ["mab"]
    with pytest.raises(ConfigError):
        validate(system, [{"name": "GigabitEthernet1/0/10", "config": invalid}])


def test_nxos_rejects_catalyst_periodic_command():
    with pytest.raises(ConfigError):
        consume("nxos", "Ethernet1/1", "authentication periodic", {})


@pytest.mark.parametrize("profile,limit", [("ios", 65535), ("iosxe", 1073741823)])
def test_release_scoped_reauth_upper_bound(profile, limit):
    prefix = "dot1x system-auth-control\ninterface GigabitEthernet1/0/9\n authentication port-control auto\n dot1x pae authenticator\n authentication periodic\n authentication timer reauthenticate "
    for seconds in (1, 65535, limit):
        native = prefix + str(seconds) + "\n"
        candidate = parse(profile, native)
        assert parse(profile, translate(profile, candidate)) == candidate
        flags = check_device(profile, native).candidate.issues
        assert ("iosxe-reauthentication-release-review-required" in flags) == (seconds > 65535)
    for invalid in (str(limit + 1), "01", "0", "1.0", "8" * 5500):
        with pytest.raises(ConfigError):
            parse(profile, prefix + invalid)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_dormant_timer_and_explicit_priority_with_implicit_order(profile):
    native = (
        "dot1x system-auth-control\ninterface GigabitEthernet1/0/9\n"
        " authentication port-control auto\n dot1x pae authenticator\n mab\n"
        " authentication priority dot1x mab\n authentication timer reauthenticate server\n"
    )
    candidate = parse(profile, native)
    rendered = translate(profile, candidate)
    assert "authentication periodic" not in rendered
    assert "authentication order" not in rendered
    assert "authentication timer reauthenticate server" in rendered
    assert "authentication priority dot1x mab" in rendered
    assert (
        "dot1x-reauthentication-activation-review-required"
        in check_device(profile, native).candidate.issues
    )


def test_default_dot1x_selection_is_distinct_from_login_and_named_lists():
    aaa = (
        "aaa new-model\nradius server RAD1\n address ipv4 192.0.2.7\n"
        "aaa authentication login default group radius local\n"
        "aaa authentication dot1x WIRED group radius\n"
    )
    interface = (
        "dot1x system-auth-control\ninterface GigabitEthernet1/0/10\n"
        " authentication port-control auto\n dot1x pae authenticator\n"
    )
    result = check_device("iosxe", aaa + interface).candidate
    assert [(issue.code, issue.item) for issue in result.unresolved] == [
        ("dot1x-default-authentication", 1)
    ]
    assert "wired-aaa-method-list-binding-review-required" in result.issues
    result = check_device(
        "iosxe", aaa + "aaa authentication dot1x default group radius\n" + interface
    ).candidate
    assert result.unresolved == ()
    assert "aaa-access-review-required" in result.issues
