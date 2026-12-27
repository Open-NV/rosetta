import json
from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.vyos_cloud import VyOSCloudConfig, parse, render, to_candidate

ROOT = Path(__file__).parents[2]


def test_ordered_commands_translate_through_project_vyos_parser():
    source = (
        "#cloud-config\n"
        "vyos_config_commands:\n"
        "  - set system host-name 'vyos-lab'\n"
        "  - set service ntp server '192.0.2.123'\n"
        "  - delete service ntp server '192.0.2.124'\n"
    )
    profile = parse(source)
    assert profile.commands == (
        "set system host-name 'vyos-lab'",
        "set service ntp server '192.0.2.123'",
        "delete service ntp server '192.0.2.124'",
    )
    assert render(profile) == source
    assert profile.commands[2] == "delete service ntp server '192.0.2.124'"
    with pytest.raises(ConfigError, match="Invalid or unsupported VyOS cloud-config"):
        to_candidate(profile)
    assert to_candidate(
        parse(
            "#cloud-config\nvyos_config_commands:\n"
            "  - set system host-name 'vyos-lab'\n"
            "  - set service ntp server '192.0.2.123'\n"
        )
    ) == {
        "opennv-rosetta:device": {
            "system": {
                "config": {
                    "hostname": "vyos-lab",
                    "ntp-server": ["192.0.2.123"],
                }
            }
        }
    }


@pytest.mark.parametrize(
    "source",
    [
        "vyos_config_commands:\n  - set system host-name lab\n",
        "#cloud-config\nvyos_config_commands:\n  - set system host-name lab\n  - set system host-name other\nvyos_config_commands:\n  - set system host-name third\n",
        "#cloud-config\nwrite_files: []\n",
        "#cloud-config\nvyos_config_commands: [set system host-name lab]\n",
        "#cloud-config\nvyos_config_commands:\n  - *commands\n",
        "#cloud-config\nvyos_config_commands:\n  - &commands set system host-name lab\n",
        "#cloud-config\nvyos_config_commands:\n  - !tag set system host-name lab\n",
        "#cloud-config\nvyos_config_commands:\n   - set system host-name lab\n",
        "#cloud-config\nvyos_config_commands:\n  - set system host-name lab # comment\n",
        "#cloud-config\nvyos_config_commands:\n  - set system host-name: lab\n",
        "#cloud-config\nvyos_config_commands:\n  - set system host-name lab:\n",
        "#cloud-config\n%YAML 1.2\nvyos_config_commands:\n  - set system host-name lab\n",
        "#cloud-config\n---\nvyos_config_commands:\n  - set system host-name lab\n",
        "#cloud-config\nvyos_config_commands:\n  - set system host-name 'unfinished\n",
        "#cloud-config\nvyos_config_commands:\n  - set system not-a-real-node x\n",
        "#cloud-config\nvyos_config_commands:\n  - run show configuration\n",
        "#cloud-config\nvyos_config_commands:\n  - set system host-name lab\n\t- set system host-name other\n",
        "#cloud-config\nvyos_config_commands:\n  - set system host-name lab\u2028  - set system host-name other\n",
        "#cloud-config\nvyos_config_commands:\n  - set system host-name lab\x85other\n",
        "#cloud-config\nvyos_config_commands:\n  - set system host-name lab\x01other\n",
    ],
)
def test_rejects_unsupported_or_ambiguous_yaml_and_cli(source):
    with pytest.raises(ConfigError, match="Invalid or unsupported VyOS cloud-config"):
        parse(source)


def test_errors_do_not_echo_supplied_values():
    value = "sensitive-example"
    with pytest.raises(ConfigError) as caught:
        parse(f"#cloud-config\nvyos_config_commands:\n  - set system host-name '{value}\n")
    assert value not in str(caught.value)


def test_fixture_is_synthetic_and_round_trips():
    path = ROOT / "fixtures" / "host" / "vyos" / "cloud-init-user-data.json"
    fixture = json.loads(path.read_text(encoding="utf-8"))
    profile = parse(fixture["content"])
    assert fixture["path"] == "cloud-init user-data payload"
    assert len(profile.commands) == 3
    assert render(profile) == fixture["content"]


def test_rejects_forged_profile_before_rendering():
    with pytest.raises(ConfigError):
        to_candidate(VyOSCloudConfig(("run show configuration",)))
    with pytest.raises(ConfigError):
        render(VyOSCloudConfig(("set system host-name lab\n  - set system host-name injected",)))
    with pytest.raises(ConfigError):
        render(VyOSCloudConfig((42,)))


@pytest.mark.parametrize("slug", ["dual-stack", "ntp-replacement"])
def test_other_provisioning_cases(slug):
    path = ROOT / f"fixtures/host/vyos/cloud-init-{slug}.json"
    text = json.loads(path.read_text())["content"]
    case = parse(text)
    assert render(case) == text
    if slug == "ntp-replacement":
        assert case.commands[0].startswith("set ") and case.commands[1].startswith("delete ")
        with pytest.raises(ConfigError):
            to_candidate(case)
    else:
        assert "interfaces" in to_candidate(case)["opennv-rosetta:device"]
