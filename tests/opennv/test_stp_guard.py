"""Native profile-scoped STP guard controls on physical switchports."""

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.model import ROOT, merge

PORTS = {
    "ios": "GigabitEthernet1/0/10",
    "iosxe": "GigabitEthernet1/0/10",
    "nxos": "Ethernet1/1",
    "eos": "Ethernet1",
}


def native(profile, commands, mode="access"):
    return f"interface {PORTS[profile]}\n switchport mode {mode}\n" + "".join(
        f" {command}\n" for command in commands
    )


def config(candidate):
    return candidate[ROOT]["interfaces"]["interface"][0]["config"]


@pytest.mark.parametrize("profile", PORTS)
@pytest.mark.parametrize("mode", ["root", "loop", "none"])
def test_guard_round_trip(profile, mode):
    candidate = parse(profile, native(profile, [f"spanning-tree guard {mode}"]))
    assert config(candidate)["stp-guard"] == {"profile": profile, "mode": mode}
    assert parse(profile, translate(profile, candidate)) == candidate


@pytest.mark.parametrize("profile", ["nxos", "eos"])
def test_loop_guard_rejects_edge_ports(profile):
    edge = "spanning-tree port type edge" if profile == "nxos" else "spanning-tree portfast"
    with pytest.raises(ConfigError, match="Loop guard"):
        parse(profile, native(profile, [edge, "spanning-tree guard loop"]))


def test_nxos_bpdu_guard_explicit_overrides_round_trip():
    for state in ("enable", "disable"):
        candidate = parse("nxos", native("nxos", [f"spanning-tree bpduguard {state}"]))
        assert config(candidate)["nxos-bpdu-guard"] is (state == "enable")
        assert parse("nxos", translate("nxos", candidate)) == candidate


@pytest.mark.parametrize("profile", PORTS)
@pytest.mark.parametrize(
    "commands",
    [
        ["spanning-tree guard root", "spanning-tree guard loop"],
        ["no spanning-tree guard"],
        ["spanning-tree guard edge"],
    ],
)
def test_guard_rejects_duplicates_unknown_and_automatic_reset(profile, commands):
    with pytest.raises(ConfigError):
        parse(profile, native(profile, commands))


@pytest.mark.parametrize(
    "interface,mode",
    [("Port-channel10", "access"), ("Loopback1", "access"), ("Ethernet1/1", None)],
)
def test_guard_requires_physical_switchport(interface, mode):
    commands = " spanning-tree guard root\n"
    body = f"interface {interface}\n"
    if mode:
        body += f" switchport mode {mode}\n"
    body += commands
    with pytest.raises(ConfigError):
        parse("nxos", body)


@pytest.mark.parametrize("profile", PORTS)
def test_guard_rejects_routed_or_unscoped_ports(profile):
    with pytest.raises(ConfigError):
        parse(profile, f"interface {PORTS[profile]}\n no switchport\n spanning-tree guard root\n")
    with pytest.raises(ConfigError):
        parse(profile, f"interface {PORTS[profile]}\n spanning-tree guard root\n")


def test_nxos_bpdu_guard_scope_and_reset_rejection():
    with pytest.raises(ConfigError):
        parse("nxos", native("nxos", ["no spanning-tree bpduguard"]))
    with pytest.raises(ConfigError):
        parse(
            "nxos",
            native("nxos", ["spanning-tree bpduguard enable", "spanning-tree bpduguard disable"]),
        )
    with pytest.raises(ConfigError):
        parse(
            "nxos",
            "interface port-channel10\n switchport mode trunk\n spanning-tree bpduguard enable\n",
        )


@pytest.mark.parametrize("profile", PORTS)
def test_native_guard_cannot_translate_between_profiles(profile):
    candidate = parse(profile, native(profile, ["spanning-tree guard root"]))
    for target in set(PORTS) - {profile}:
        with pytest.raises(ConfigError):
            translate(target, candidate)


def test_guard_changes_require_reviewed_replacement():
    root = parse("nxos", native("nxos", ["spanning-tree guard root"]))
    loop = parse("nxos", native("nxos", ["spanning-tree guard loop"]))
    with pytest.raises(ConfigError, match="Review changes"):
        merge(root, loop)
