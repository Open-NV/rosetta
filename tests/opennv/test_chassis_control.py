"""Exercise hardware-only features through public conversion and review paths."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import (
    ROOT,
    ConfigError,
    check_device,
    parse,
    parse_cli_addon,
    render_cli_addon,
    translate,
    validate,
)
from opennv_rosetta.managed_ha_pair import check_managed_ha_pair
from opennv_rosetta.references import check_references


def cases(profile):
    folder = Path(__file__).resolve().parents[2] / "fixtures/hardware"
    return {
        row["id"]: row["native"] for row in json.loads((folder / f"{profile}.json").read_text())
    }


MANAGED = {
    key: value
    for key, value in cases("iosxe_sdwan").items()
    if key.startswith("iosxe-sdwan-ha-") and not key.endswith("-application-scope")
}


@pytest.mark.parametrize("case", list(MANAGED))
def test_manager_addon_modes_are_balanced_and_profile_specific(case):
    text = MANAGED[case]
    model = parse("iosxe_sdwan", text)
    assert model[ROOT]["managed-ha"]["profile"] == "iosxe_sdwan"
    rendered = render_cli_addon(model)
    assert parse_cli_addon(rendered) == model
    assert all(
        rendered.count("interface " + binding["interface"] + "\n") == 1
        for binding in model[ROOT]["managed-ha"].get("rii", [])
    )
    assert (
        "sdwan-ha-manager-preview-and-peer-review-required"
        in check_device(
            "iosxe_sdwan", text, readback=translate("iosxe_sdwan", model)
        ).candidate.issues
    )
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    with pytest.raises(ConfigError):
        parse_cli_addon(rendered.rsplit("exit", 1)[0])


def test_ha_controller_and_synchronization_dependencies():
    left, right = (
        MANAGED["iosxe-sdwan-ha-pair-active-standby-" + side] for side in ("left", "right")
    )
    assert check_managed_ha_pair(left, right).passed_pair_checks
    model = parse("iosxe_sdwan", left)
    assert not check_references(model)
    partial = left.partition("\n!\nvrf definition 3")[0]
    assert {issue.code for issue in check_references(parse("iosxe_sdwan", partial))} == {
        "sdwan-ha-asymmetric-interface",
        "sdwan-ha-control-interface",
        "sdwan-ha-data-interface",
        "sdwan-ha-service-vpn",
    }
    readback = translate("iosxe_sdwan", model)
    result = check_device("iosxe_sdwan", left, readback=readback)
    assert not result.passed_offline_checks
    assert "sdwan-ha-tracker-ownership-and-failover-review-required" in result.candidate.issues


@pytest.mark.parametrize(
    "source",
    [
        "redundancy",
        "redundancy\n application redundancy",
        "redundancy\n application redundancy\n  group 1",
        "redundancy\n application redundancy\n  group 1\n   vpn 512",
        "redundancy\n application redundancy\n  group 1\n   vpn 65531",
        "interface GigabitEthernet1\n redundancy rii 301\ninterface GigabitEthernet2\n redundancy rii 301",
        "interface GigabitEthernet1\n redundancy rii 301\n  no shutdown",
        "interface GigabitEthernet6\n redundancy rii 301\nredundancy\n application redundancy\n  group 1\n   data GigabitEthernet6",
    ],
)
def test_invalid_ha_scope_is_never_silently_dropped(source):
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", source)


@pytest.mark.parametrize(
    ("profile", "commands", "state"),
    [
        ("nxos", "poweroff module 1", "disabled"),
        ("nxos", "no poweroff module 18", "enabled"),
        ("eos", "power enable module supervisor 2", "enabled"),
        ("eos", "no power enable module linecard 3", "disabled"),
        ("eos", "no power enable module fabric 1", "disabled"),
        ("eos", "default power enable module switchcard 2", "default"),
    ],
)
def test_module_power_polarity_and_shutdown_review(profile, commands, state):
    model = parse(profile, commands)
    row = model[ROOT]["chassis-control"]["module-power"][0]
    assert row["state"] == state
    rendered = translate(profile, model)
    assert rendered.strip() == commands
    result = check_device(profile, commands, readback=rendered)
    assert not result.passed_offline_checks
    assert "chassis-power-budget-and-redundancy-review-required" in result.candidate.issues
    assert ("chassis-module-shutdown-review-required" in result.candidate.issues) == (
        state == "disabled"
    )
    with pytest.raises(ConfigError):
        translate("eos" if profile == "nxos" else "nxos", model)
    row["slot"] = True
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize("prefix", ["", "no "])
@pytest.mark.parametrize("mode", ["insrc-redundant", "ps-redundant"])
def test_redundancy_modes_keep_the_configured_polarity(prefix, mode):
    text = prefix + "power redundancy-mode " + mode
    model = parse("nxos", text)
    assert model[ROOT]["chassis-control"]["supply-redundancy"] == {
        "mode": mode,
        "negated": bool(prefix),
    }
    assert translate("nxos", model).strip() == text


@pytest.mark.parametrize(
    ("profile", "source"),
    [
        ("nxos", "poweroff module 0"),
        ("nxos", "poweroff module 19"),
        ("nxos", "poweroff module 1\nno poweroff module 1"),
        ("nxos", "no power redundancy-mode ps-redundant\npower redundancy-mode insrc-redundant"),
        ("nxos", "power enable module linecard 4"),
        ("eos", "poweroff module 3"),
        ("eos", "power enable module module 3"),
        ("eos", "power enable module fabric 01"),
        ("eos", "power enable module fabric 256"),
        ("eos", "power enable module linecard 3\ndefault power enable module linecard 3"),
        ("iosxe", "redundancy"),
        ("ios", "switch virtual domain 42"),
        ("iosxe", "stackwise-virtual"),
        ("ios", "switch 2 priority 14"),
        ("iosxe", "switch 2 priority 14"),
    ],
)
def test_reject_duplicate_inapplicable_and_nonpersistent_hardware_settings(profile, source):
    with pytest.raises(ConfigError):
        parse(profile, source)


@pytest.mark.parametrize(
    "profile,prefix,sides",
    [
        ("iosxr", "iosxr-iccp-attachment-", ("1", "2")),
        ("iosxe_sdwan", "iosxe-sdwan-ha-pair-active-standby-", ("left", "right")),
    ],
)
def test_redundancy_cli_reports_review_limits_and_sanitizes_mismatches(
    profile, prefix, sides, monkeypatch, capsys, tmp_path
):
    import sys

    from opennv_rosetta.cli import main

    folder = Path(__file__).resolve().parents[2] / "docs/examples/redundancy"
    a, b = (folder / f"{profile}-{side}.cfg" for side in ("left", "right"))
    fixtures = cases(profile)
    for suffix, path in zip(sides, (a, b)):
        assert fixtures[prefix + suffix].strip() == path.read_text().strip()
    command = ["rosetta", "check-pair", profile, str(a)]
    monkeypatch.setattr(sys, "argv", command + [str(b)])
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["platform"] == profile and result["passed_pair_checks"]
    assert result["reviews"] and result["issues"] == []
    invalid = tmp_path / "sensitive-name.cfg"
    invalid.write_text("private-command-123\n")
    for bad in (a, invalid):
        monkeypatch.setattr(sys, "argv", command + [str(bad)])
        with pytest.raises(SystemExit) as error:
            main()
        assert error.value.code == 1
        output = capsys.readouterr().out
        assert (
            "private-command-123" not in output
            and "sensitive-name" not in output
            and "192.0.2" not in output
        )
        assert json.loads(output)["issues"]


@pytest.mark.parametrize("member", [1, 2])
def test_stackwise_domain_and_link_numbers_are_independent(member):
    raw = cases("iosxe")[f"iosxe-c9500-40x-svl-dad-switch-{member}"]
    model = parse("iosxe", raw)
    data = model[ROOT]
    assert data["chassis-control"]["stackwise-domain"] == 10
    link1, link2, detection = data["stackwise-ports"]["interface"]
    assert link1["stackwise-virtual-link"] == link2["stackwise-virtual-link"] == 1
    assert detection["dual-active-detection"] and detection["name"] != link2["name"]
    assert not check_references(model)
    native = translate("iosxe", model)
    assert native.startswith("stackwise-virtual\n domain 10\n")
    assert native.count("interface TenGigabitEthernet") == 3
    assert parse("iosxe", native) == model
    assert (
        "stackwise-virtual-reload-and-physical-peer-review-required"
        in check_device("iosxe", native).candidate.issues
    )
    for other in ("ios", "iosxe_sdwan", "eos"):
        with pytest.raises(ConfigError):
            translate(other, model)
        with pytest.raises(ConfigError):
            parse(other, raw)


def test_standalone_assignment_requires_a_domain_and_a_dedicated_port():
    prefix = "interface TenGigabitEthernet1/0/38\n"
    body = prefix + " stackwise-virtual link 1\n"
    assert {r.code for r in check_references(parse("iosxe", body))} == {"stackwise-virtual-domain"}
    assert "stackwise-port-shutdown" in check_device("iosxe", body + " shutdown\n").candidate.issues
    for conflict in (
        " stackwise-virtual dual-active-detection",
        " ip address 192.0.2.1 255.255.255.252",
        " channel-group 1 mode active",
        "interface TenGigabitEthernet1/0/38.10\n encapsulation dot1Q 10",
    ):
        with pytest.raises(ConfigError):
            parse("iosxe", body + conflict + "\n")
