"""Cross-profile tests for Ethernet client bindings, trunk scope and readback."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.model import merge

ACCESS = " switchport\n switchport mode access\n switchport access vlan 231\n"
ADDR = "192.0.2.31"
MAC = "0200.0000.0031"
VLAN = "vlan 231\n!\n"
OPTION = "ip dhcp snooping information option\n"
SNOOP = "ip dhcp snooping\n"
BRIDGE = "ip dhcp snooping bridging\n"
SCOPE = "ip dhcp snooping vlan 231\n"
PORTS = {
    "ios": "GigabitEthernet0/3",
    "iosxe": "GigabitEthernet1/0/3",
    "nxos": "Ethernet1/3",
    "eos": "Ethernet3",
}
FIXTURES = Path(__file__).parents[2] / "fixtures"


def binding(profile):
    port = PORTS[profile]
    value = f"{MAC} vlan 231 {ADDR}" if profile in ("ios", "iosxe") else f"{ADDR} {MAC} vlan 231"
    return (
        ("feature dhcp\n" if profile == "nxos" else "")
        + VLAN
        + f"ip source binding {value} interface {port}\ninterface {port}\n"
        + ACCESS
    )


@pytest.mark.parametrize("profile", PORTS)
def test_complete_binding_identity_and_conflicts(profile):
    native = binding(profile)
    candidate = parse(profile, native)
    assert candidate[ROOT]["l2-protection"]["source-binding"] == [
        {"interface": PORTS[profile], "mac": MAC, "ipv4": ADDR, "vlan": 231}
    ]
    assert parse(profile, translate(profile, candidate)) == candidate
    assert merge(candidate, candidate) == candidate
    assert not check_device(profile, native).passed_offline_checks
    edited = parse(profile, native.replace(ADDR, "192.0.2.33"))
    with pytest.raises(ConfigError):
        merge(candidate, edited)
    with pytest.raises(ConfigError):
        translate(next(p for p in PORTS if p != profile), candidate)
    assert check_device(profile, native.replace(VLAN, "")).candidate.unresolved


@pytest.mark.parametrize("profile", PORTS)
@pytest.mark.parametrize(
    "bad", ["wrong-vlan", "no-port", "trusted", "implicit-mode", "missing-switchport", "routed"]
)
def test_attachment_is_never_inferred(profile, bad):
    raw = binding(profile)
    native = {
        "wrong-vlan": raw.replace("access vlan 231", "access vlan 239"),
        "no-port": raw.replace("interface " + PORTS[profile] + "\n" + ACCESS, ""),
        "trusted": raw.replace(
            VLAN,
            VLAN
            + SNOOP
            + (OPTION if profile == "eos" else "")
            + SCOPE
            + "ip arp inspection vlan 231\n",
        )
        + " ip arp inspection trust\n",
        "implicit-mode": raw.replace(" switchport mode access\n", ""),
        "missing-switchport": raw.replace(" switchport\n", ""),
        "routed": raw.replace(ACCESS, " no switchport\n"),
    }[bad]
    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize(
    "address", ["0.0.0.1", "127.0.0.1", "224.1.2.3", "240.0.0.1", "255.255.255.255"]
)
def test_non_client_address_not_admitted(address):
    with pytest.raises(ConfigError):
        parse("eos", binding("eos").replace(ADDR, address))
    with pytest.raises(ConfigError):
        parse(
            "ios",
            f"arp access-list CLIENT\n permit ip host {address} mac host {MAC}\n!\nip arp inspection filter CLIENT vlan 231 static\nip arp inspection vlan 231\n",
        )


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos"])
def test_eos_readback_spelling_is_profile_specific(profile):
    with pytest.raises(ConfigError):
        parse(profile, binding(profile).replace(MAC, "02:00:00:00:00:31"))


@pytest.mark.parametrize("profile", ["nxos", "eos"])
def test_binding_satisfies_only_its_own_guarded_scope(profile):
    base = binding(profile)
    guard = " ip verify source" + (" dhcp-snooping-vlan" if profile == "nxos" else "") + "\n"
    if profile == "nxos":
        with pytest.raises(ConfigError):
            parse(profile, base + guard)
        base = base.replace(VLAN, VLAN + SNOOP)
    assert parse(profile, base + guard)[ROOT]["l2-protection"]["source-binding"]
    with pytest.raises(ConfigError):
        parse(profile, base + "!\ninterface " + PORTS[profile][:-1] + "4\n" + ACCESS + guard)
    with pytest.raises(ConfigError):
        parse(
            profile,
            base.replace(
                ACCESS,
                " switchport\n switchport mode trunk\n switchport trunk allowed vlan 231-232\n",
            )
            + guard,
        )


@pytest.mark.parametrize("profile", ["nxos", "eos"])
def test_exemption_does_not_implicitly_disable_other_vlans(profile):
    nx = profile == "nxos"
    guard = " ip verify source" + (" dhcp-snooping-vlan" if nx else "") + "\n"
    skip = "ip dhcp snooping ipsg-excluded vlan " if nx else "no ip verify source vlan "
    raw = (
        ("feature dhcp\n" if nx else "")
        + VLAN
        + "vlan 232\n!\n"
        + SNOOP
        + ("" if nx else OPTION)
        + SCOPE
        + skip
        + "232\ninterface "
        + PORTS[profile]
        + "\n switchport\n switchport mode trunk\n switchport trunk allowed vlan 231-232\n"
        + guard
    )
    out = parse(profile, raw)
    assert out[ROOT]["l2-protection"]["guard-excluded-vlan"] == [232]
    assert parse(profile, translate(profile, out)) == out
    assert (
        "l2-protection-trunk-bypass-review-required" in check_device(profile, raw).candidate.issues
    )
    for bad in ("239", "231-232", "231", "232,232"):
        with pytest.raises(ConfigError):
            parse(profile, raw.replace(skip + "232", skip + bad))
    with pytest.raises(ConfigError):
        parse(
            profile,
            raw
            + "!\ninterface "
            + PORTS[profile][:-1]
            + "4\n"
            + ACCESS.replace("231", "232")
            + guard,
        )


@pytest.mark.parametrize(
    "text",
    [
        BRIDGE + OPTION,
        BRIDGE + SCOPE,
        SNOOP + BRIDGE + BRIDGE + OPTION + SCOPE,
        BRIDGE + SNOOP + OPTION + SCOPE,
    ],
)
def test_bridging_requires_exact_mode_and_dependent_controls(text):
    with pytest.raises(ConfigError):
        parse("eos", text)


def test_trial_access_readback_uses_explicit_context_and_preserves_identity():
    folder = FIXTURES / "captures/eos/source-guard"
    first = json.loads((folder / "trial-1/observations.json").read_text())
    assert not first["complete"]
    bridge = first["cases"]["dhcp_snooping_bridging"]["after_change"]
    assert bridge["stable"] and not bridge["matches_expected"]
    observed = json.loads((folder / "trial-3/observations.json").read_text())
    assert observed["complete"]
    cases = observed["cases"]
    for name, case in cases.items():
        after = case["after_change"]
        assert after["immediate"] == after["repeat"] and after["matches_expected"]
        if name in {"dai_vlan", "dai_trust", "ip_source_guard"}:
            assert case["attempts"][0]["reason"] == "unavailable_command"
            assert "withdrawal" not in case
        else:
            assert case["withdrawal"]["status"] == "accepted"
            assert (
                case["after_withdrawal"]["matches_expected"] and case["after_withdrawal"]["stable"]
            )
    assert (
        cases["dhcp_snooping"]["after_withdrawal"]["repeat"]
        == observed["prerequisites"]["readback"]["repeat"]
    )
    snapshot = cases["source_binding_global"]["after_change"]["repeat"]
    assert snapshot["binding_spelling"] == [
        "ip source binding 192.0.2.31 02:00:00:00:00:31 vlan 231 interface Ethernet1"
    ]
    lines = [r["line"] for r in snapshot["selected"] if r["context"] == "global"]
    assert SNOOP.strip() not in lines and BRIDGE.strip() in lines
    assert {r["line"] for r in snapshot["selected"] if r["context"] == "interface"} == {
        "switchport access vlan 231"
    }
    native = (
        VLAN
        + SNOOP
        + OPTION
        + SCOPE
        + BRIDGE
        + cases["source_binding_global"]["command"]
        + "\ninterface Ethernet1\n"
        + ACCESS
    )
    readback = (
        "\n".join(
            snapshot["binding_spelling"][0] if line.startswith("ip source binding ") else line
            for line in lines
        )
        + "\n!\ninterface Ethernet1\n"
        + ACCESS
    )
    result = check_device("eos", native, readback=readback)
    assert result.comparison == "equivalent-model" and not result.passed_offline_checks
    rendered = translate("eos", parse("eos", readback))
    assert SNOOP not in rendered and BRIDGE in rendered


def test_ceos_grouped_configuration_does_not_imply_binding_range_support():
    folder = FIXTURES / "captures/eos/source-guard"
    trial = json.loads((folder / "trial-5/observations.json").read_text())
    assert trial["complete"]
    cases = trial["trunk"]
    for step in (
        "bridge_direct",
        "option82",
        "snoop_range",
        "ipsg_trunk",
        "bypass_global",
        "bypass_interface",
        "binding_range",
    ):
        item = cases[step]
        assert item["immediate"] == item["repeat"]
        if step in ("bridge_direct", "option82", "snoop_range"):
            assert item["outcome"]["status"] == "accepted"
        else:
            assert item["outcome"]["reason"] == (
                "invalid_input" if step == "binding_range" else "unavailable_command"
            )
            assert item["repeat"] == cases["snoop_range"]["repeat"]
    assert trial["trunk_baseline"]["selected"][0]["line"] == "vlan 231-232,239"
    trunk = "interface Ethernet1\n switchport\n switchport mode trunk\n switchport trunk allowed vlan 231-232,239\n"
    grouped = "vlan 231-232,239\n!\n" + BRIDGE + OPTION + "ip dhcp snooping vlan 231-232,239\n"
    native = grouped + cases["binding_range"]["command"] + "\n" + trunk
    model = parse("eos", native)
    commands = [
        line
        for line in translate("eos", model).splitlines()
        if line.startswith("ip source binding ")
    ]
    assert commands == [
        f"ip source binding {ADDR} {MAC} vlan {v} interface Ethernet1" for v in (231, 232, 239)
    ]
    assert (
        "l2-protection-eos-multiple-vlan-binding-syntax-review-required"
        in check_device("eos", native).candidate.issues
    )

    trial6 = json.loads((folder / "trial-6/observations.json").read_text())
    assert trial6["complete"]
    latest = trial6["trunk"]
    assert latest["binding_range"]["outcome"]["reason"] == "invalid_input"
    for cmd, v in zip(commands, (231, 232, 239)):
        result = latest[f"binding_{v}"]
        assert result["command"] == cmd and result["outcome"]["status"] == "accepted"
        assert result["immediate"] == result["repeat"]
    snapshot = latest["binding_239"]["repeat"]
    observed = [
        r["line"] for r in snapshot["selected"] if r["line"].startswith("ip source binding ")
    ]
    (observed[0],) = snapshot["binding_spelling"]
    assert [int(line.split()[6]) for line in observed] == [231, 239, 232]
    # Add only the explicit switchport context from setup to the selected rows.
    actual = grouped + "\n".join(observed) + "\n" + trunk
    assert parse("eos", actual) == model
    assert check_device("eos", native, readback=actual).comparison == "equivalent-model"
    models = [
        parse("eos", case["native"])
        for case in json.loads((FIXTURES / "research/eos.json").read_text())
        if case["id"]
        in ("eos-static-source-binding-range-render", "eos-static-source-binding-range-readback")
    ]
    assert models == [model, model]


def test_guests_are_serial_and_terminal_states_match_each_observation():
    from datetime import datetime
    from hashlib import sha256

    previous = None
    for number in range(1, 7):
        path = FIXTURES / f"captures/eos/source-guard/trial-{number}"
        meta = json.loads((path / "provenance.json").read_bytes())
        raw = (path / "observations.json").read_bytes()
        record = json.loads(raw)
        assert meta["trial"] == number and meta["removed"] is True
        assert meta["container"] == {
            "network": "none",
            "cpu_limit": 1,
            "memory_limit_bytes": 3221225472,
            "mounts": 0,
        }
        assert meta["artifact_sha256"] == {"observations.json": sha256(raw).hexdigest()}
        assert meta["plan_sha256"] == record["plan_sha256"]
        assert record["complete"] is (number in {3, 5, 6})
        assert meta["exit_status"] == (0 if record["complete"] else 1)
        start = datetime.fromisoformat(meta["started_utc"].replace("Z", "+00:00"))
        finish = datetime.fromisoformat(meta["finished_utc"].replace("Z", "+00:00"))
        assert start < finish and (previous is None or previous < start)
        previous = finish
