from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate

FIXTURE = Path(__file__).parents[2] / "fixtures/devices/appnav/iosxe.cfg"
NATIVE = FIXTURE.read_text(encoding="utf-8")


def test_iosxe_appnav_native_projection_and_check_device_round_trip():
    model = parse("iosxe", NATIVE)
    app = model[ROOT]["xe-appnav"]
    assert app == {
        "profile": "iosxe",
        "controller-group": {"name": "LAB-ACG", "controller-address": ["192.0.2.1"]},
        "node-group": [
            {"name": "PRIMARY", "node-address": ["198.51.100.11"]},
            {"name": "BACKUP", "node-address": ["198.51.100.12"]},
        ],
        "traffic-class": [
            {
                "name": "LAB-MAPI",
                "match-mode": "match-any",
                "appnav-match": [{"kind": "protocol", "value": "mapi"}],
            }
        ],
        "traffic-policy": [
            {
                "name": "LAB-OPT",
                "rule": [
                    {
                        "class-name": "LAB-MAPI",
                        "distribute": ["PRIMARY", "BACKUP"],
                        "monitor-load": "mapi",
                    }
                ],
            }
        ],
        "waas-context": [
            {
                "id": 1,
                "enabled": True,
                "node-group": ["PRIMARY", "BACKUP"],
                "controller-group": "LAB-ACG",
                "service-policy": "LAB-OPT",
            }
        ],
        "wan-interface": [{"name": "GigabitEthernet1", "enabled": True}],
    }
    readback = translate("iosxe", model)
    assert parse("iosxe", readback) == model
    result = check_device("iosxe", NATIVE, readback=readback)
    assert result.comparison == "equivalent-model"
    assert result.candidate.round_trip


def test_appnav_is_not_accepted_by_other_profiles():
    with pytest.raises(ConfigError):
        parse("eos", NATIVE)
    model = parse("iosxe", NATIVE)
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", model)


def test_rejects_unsupported_appnav_protocol_syntax():
    with pytest.raises(ConfigError):
        parse("iosxe", NATIVE.replace("match protocol mapi", "match protocol http"))


def test_rejects_mixing_standalone_appnav_with_managed_appqoe():
    standalone = parse("iosxe", NATIVE)
    managed = parse("iosxe_sdwan", "sdwan\n appqoe\n  tcpopt enable\n!\n")
    with pytest.raises(ConfigError):
        translate("iosxe", merge(standalone, managed))


@pytest.mark.parametrize(
    "old,new,code",
    [
        ("appnav-controller 192.0.2.1", "appnav-controller 192.0.2.9", "appnav-local-controller"),
        ("service-policy LAB-OPT", "service-policy MISSING", "appnav-context-policy"),
        ("service-node-group BACKUP", "service-node-group MISSING", "appnav-policy-group"),
        (" class LAB-MAPI", " class OTHER", "appnav-policy-class"),
        ("\n service-node-group BACKUP\n", "\n", "appnav-context-distribution"),
        (" enable", " no enable", "appnav-wan-context"),
        ("match protocol mapi", "match access-group name UNKNOWN", "appnav-class-acl"),
        (" enable", " vrf name UNKNOWN\n enable", "appnav-context-vrf"),
        (
            "appnav-controller-group LAB-ACG",
            "appnav-controller-group OTHER",
            "appnav-context-controller",
        ),
    ],
)
def test_unresolved_names_are_preserved_and_reported(old, new, code):
    result = check_device("iosxe", NATIVE.replace(old, new, 1))
    assert result.candidate.round_trip
    assert not result.passed_offline_checks
    assert code in {item.code for item in result.candidate.unresolved}


@pytest.mark.parametrize(
    "old,new",
    [
        ("appnav-controller 192.0.2.1", "appnav-controller 192.0.2.999"),
        ("appnav-controller 192.0.2.1", "appnav-controller 127.0.0.1"),
        ("match protocol mapi", "match peer aa:bb:cc:dd:ee"),
        ("match protocol mapi", "match access-group 2700"),
        ("monitor-load mapi", "monitor-load unknown"),
        ("monitor-load mapi", "monitor-load mapi\n  monitor-load cifs"),
        ("monitor-load mapi", "pass-through"),
        ("monitor-load mapi", "distribute service-node-group THIRD"),
        ("service-node 198.51.100.11", "service-node 198.51.100.11\n service-node 198.51.100.11"),
        ("service-policy LAB-OPT", "authentication sha1 key REDACTED"),
    ],
)
def test_rejects_invalid_values_and_conflicting_rules(old, new):
    with pytest.raises(ConfigError):
        parse("iosxe", NATIVE.replace(old, new, 1))


@pytest.mark.parametrize("delay", [119, 120, 450, 451])
def test_reload_delay_and_controller_limits_are_checked_for_structured_input(delay):
    model = parse("iosxe", NATIVE)
    group = model[ROOT]["xe-appnav"]["controller-group"]
    group["controller-address"].extend(["192.0.2.9", "192.0.2.10", "192.0.2.11"])
    group["reload-delay"] = delay
    if 120 <= delay <= 450:
        native = translate("iosxe", model)
        assert parse("iosxe", native) == model
        assert (
            "appnav-xe-reload-delay-routing-impact-review-required"
            in check_device("iosxe", native).candidate.issues
        )
        group["controller-address"].append("192.0.2.12")
    with pytest.raises(ConfigError):
        translate("iosxe", model)


def test_local_address_precedes_controller_and_policy_precedes_interception():
    model = parse("iosxe", NATIVE)
    text = translate("iosxe", model)
    assert text.index("ip address 192.0.2.1") < text.index("appnav-controller 192.0.2.1")
    assert (
        text.index("policy-map")
        < text.index("service-context")
        < text.index("service-insertion waas")
    )
    assert text.index("group PRIMARY") < text.index("group BACKUP")
    model[ROOT]["xe-appnav"]["traffic-policy"][0]["rule"][0]["distribute"].reverse()
    altered = translate("iosxe", model)
    assert altered.index("distribute service-node-group BACKUP") < altered.index(
        "distribute service-node-group PRIMARY"
    )
    assert check_device("iosxe", NATIVE, readback=altered).comparison != "equivalent-model"


def test_guest_plan_matches_the_rendered_commands_and_scope_order():
    import json

    root = FIXTURE.parents[3]
    cases = json.loads((root / "fixtures/research/iosxe.json").read_text())
    probe = next(row["native"] for row in cases if row["id"] == "iosxe-appnav-c8000v-probe")
    lines = ["interface Loopback0", " ip address 192.0.2.1 255.255.255.255"]
    levels = {"global": 0}
    for row in (root / "lab/c8000v/appnav.psv").read_text().splitlines():
        name, parent, command, _ = row.split("|")
        if parent == "global":
            lines.append("!")
        lines.append(" " * levels[parent] + command)
        levels[name] = levels[parent] + 1
    assert probe == "\n".join(lines) + "\n!\n"
    assert translate("iosxe", parse("iosxe", probe)) == probe
    assert {r.code for r in check_device("iosxe", probe).candidate.unresolved} == {
        "appnav-wan-context"
    }
