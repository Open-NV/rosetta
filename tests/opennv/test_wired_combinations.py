"""Vary independent wired admission settings and prove each important change is detectable."""

from itertools import product

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate

CONTROL = "dot1x system-auth-control\n"
HOST = "radius server RAD1\n address ipv4 192.0.2.2\n!\n"
CATALYST = CONTROL + (
    "interface GigabitEthernet1/0/14\n switchport mode access\n"
    " authentication port-control auto\n dot1x pae authenticator\n mab\n"
)
EOS = CONTROL + "interface Ethernet7\n   dot1x pae authenticator\n   dot1x port-control auto\n"
METHODS = ("mab dot1x", "dot1x mab")


def round_trip(profile, native):
    model = parse(profile, native)
    rendered = translate(profile, model)
    assert parse(profile, rendered) == model
    audit = check_device(profile, native, readback=rendered)
    assert audit.comparison in {"identical", "equivalent-model"}
    assert not audit.passed_offline_checks
    assert "dot1x-aaa-and-access-policy-review-required" in audit.candidate.issues
    return audit.candidate


def assert_change(profile, native, before, after):
    assert native.count(before) == 1
    readback = native.replace(before, after)
    assert check_device(profile, native, readback=readback).comparison == "different"


def catalyst_combinations():
    for platform, upper in (("ios", "65535"), ("iosxe", "1073741823")):
        bindings = ["default", "absent"]
        if platform == "iosxe":
            bindings.append("named")
        yield from product(
            [platform],
            ("single-host", "multi-host", "multi-domain", "multi-auth"),
            METHODS,
            METHODS,
            (False, True),
            ("server", "1", "3600", upper),
            bindings,
        )


@pytest.mark.parametrize(
    "platform,mode,order,priority,periodic,seconds,binding", tuple(catalyst_combinations())
)
def test_catalyst_preference_and_activation(
    platform, mode, order, priority, periodic, seconds, binding
):
    auth = "" if binding == "absent" else f"aaa authentication dot1x {binding} group radius\n"
    on = " authentication periodic\n" if periodic else ""
    timer = f" authentication timer reauthenticate {seconds}\n"
    native = (
        "aaa new-model\n"
        + HOST
        + auth
        + CATALYST
        + f" authentication host-mode {mode}\n authentication order {order}\n"
        + f" authentication priority {priority}\n"
        + on
        + timer
    )
    audit = round_trip(platform, native)
    references = {item.code for item in audit.unresolved}
    assert ("dot1x-default-authentication" in references) == (binding != "default")
    assert ("wired-aaa-method-list-binding-review-required" in audit.issues) == (binding == "named")
    assert ("dot1x-reauthentication-activation-review-required" in audit.issues) == (not periodic)
    extended = seconds.isdecimal() and int(seconds) > 65535
    assert ("iosxe-reauthentication-release-review-required" in audit.issues) == extended
    reverse = " ".join(reversed(priority.split()))
    assert_change(platform, native, f"priority {priority}", f"priority {reverse}")
    toggled = "" if periodic else " authentication periodic\n"
    assert_change(platform, native, on + timer, toggled + timer)


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
@pytest.mark.parametrize("name", ["default", "DOTACCT"])
@pytest.mark.parametrize("first,second", [("EAST", "WEST"), ("WEST", "EAST")])
def test_accounting_fallback_and_broadcast(platform, name, first, second):
    groups = (
        "aaa new-model\n" + HOST + "radius server RAD2\n address ipv4 192.0.2.3\n!\n"
        "aaa group server radius EAST\n server name RAD1\n!\n"
        "aaa group server radius WEST\n server name RAD2\n!\n"
    )
    order = f"group {first} group {second}"
    native = groups + f"aaa accounting dot1x {name} start-stop {order}\n" + CATALYST
    parallel = native.replace("start-stop", "start-stop broadcast")
    flag = "wired-accounting-broadcast-review-required"
    assert flag not in round_trip(platform, native).issues
    assert flag in round_trip(platform, parallel).issues
    assert_change(platform, native, "start-stop", "start-stop broadcast")
    assert_change(platform, native, order, f"group {second} group {first}")


@pytest.mark.parametrize("mode", ["multi-host authenticated", "single-host", "multi-host"])
@pytest.mark.parametrize("period", ["server", "1", "65535"])
@pytest.mark.parametrize("always", [True, False])
@pytest.mark.parametrize("idle", ["10", "300", "65535"])
@pytest.mark.parametrize("configured", [True, False])
def test_eos_mac_authentication_mode(mode, period, always, idle, configured):
    server = "radius-server host 192.0.2.6\n" if configured else ""
    mab = "   dot1x mac based authentication"
    before = mab + (" always" if always else "") + "\n"
    after = mab + ("" if always else " always") + "\n"
    native = (
        server + EOS + f"   dot1x host-mode {mode}\n   dot1x reauthentication\n"
        f"   dot1x timeout reauth-period {period}\n   dot1x timeout idle-host {idle} seconds\n"
        + before
    )
    row = round_trip("eos", native)
    assert ("dot1x-radius-server" in {i.code for i in row.unresolved}) == (not configured)
    assert_change("eos", native, before, after)


def invalid_intervals():
    for platform, limit in (("ios", 65535), ("iosxe", 1073741823)):
        for field, high in (
            ("authentication timer reauthenticate", limit),
            ("dot1x max-reauth-req", 10),
            ("dot1x timeout tx-period", 65535),
            ("dot1x timeout quiet-period", 65535),
        ):
            for value in ("0", "-1", "01", "1.0", str(high + 1)):
                yield platform, f"{field} {value}"
    for timer in ("quiet-period", "tx-period", "reauth-period", "idle-host"):
        idle = timer == "idle-host"
        for value in ("9" if idle else "0", "65536", "-1", "01", "1.0"):
            suffix = " seconds" if idle else ""
            yield "eos", f"dot1x timeout {timer} {value}{suffix}"


@pytest.mark.parametrize("platform,command", tuple(invalid_intervals()))
def test_invalid_timer_values(platform, command):
    base = EOS if platform == "eos" else CATALYST
    with pytest.raises(ConfigError):
        parse(platform, base + " " + command + "\n")
