"""Offline coverage for the bounded SONiC FRR BGP subset."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, translate
from opennv_rosetta import sonic_frr_bgp as bgp
from opennv_rosetta.cli import main

ROOT = "opennv-sonic-frr-bgp:bgp-config"
LAB = Path(__file__).resolve().parents[2] / "lab/sonic/split/bgp"


@pytest.mark.parametrize(
    ("filename", "families"),
    [
        (
            "flowspec.cfg",
            [
                {
                    "name": "ipv4-flowspec",
                    "activate": ["192.0.2.102"],
                    "local-install": ["Ethernet0"],
                },
                {
                    "name": "ipv6-flowspec",
                    "activate": ["2001:db8:1::2"],
                    "local-install": ["Ethernet0"],
                },
            ],
        ),
        ("link-state.cfg", [{"name": "link-state", "activate": ["192.0.2.106"]}]),
    ],
)
def test_sample_configs_parse_and_render_semantically(filename, families):
    native = (LAB / filename).read_text()
    candidate = bgp.parse(native)

    assert candidate[ROOT]["local-as"] == 64512
    assert candidate[ROOT]["router-id"] == "192.0.2.101"
    assert candidate[ROOT]["default-ipv4-unicast"] is False
    assert candidate[ROOT]["afi-safi"] == families
    assert bgp.parse(bgp.render(candidate)) == candidate
    assert bgp.validate(candidate) is None


def test_neighbor_flags_are_preserved_when_explicit():
    candidate = bgp.parse((LAB / "flowspec.cfg").read_text())

    assert candidate[ROOT]["neighbor"] == [
        {"address": "192.0.2.102", "remote-as": 64512, "passive": True},
        {"address": "2001:db8:1::2", "remote-as": 64512, "passive": True},
    ]


def test_link_state_accepts_both_frr_address_family_spellings():
    prefix = "router bgp 64512\n neighbor 192.0.2.106 remote-as 64512\n"
    one = bgp.parse(
        prefix
        + " address-family link-state\n  neighbor 192.0.2.106 activate\n exit-address-family\nexit\n"
    )
    two = bgp.parse(
        prefix
        + " address-family link-state link-state\n  neighbor 192.0.2.106 activate\n exit-address-family\nexit\n"
    )

    assert one == two
    assert one[ROOT]["afi-safi"] == [{"name": "link-state", "activate": ["192.0.2.106"]}]


def test_cli_parse_and_translate_commands_round_trip(tmp_path, monkeypatch, capsys):
    native = (LAB / "flowspec.cfg").read_text()
    source = tmp_path / "flowspec.cfg"
    source.write_text(native)

    def run(*args):
        monkeypatch.setattr(sys, "argv", ["rosetta", *map(str, args)])
        main()
        return capsys.readouterr().out

    data = json.loads(run("parse-sonic-frr-bgp", source))
    assert data == bgp.parse(native)
    candidate = tmp_path / "candidate.json"
    candidate.write_text(json.dumps(data))
    assert bgp.parse(run("translate-sonic-frr-bgp", candidate)) == data


def test_candidate_mutation_renders_and_reparses():
    candidate = bgp.parse((LAB / "flowspec.cfg").read_text())
    candidate[ROOT]["neighbor"][0]["passive"] = False
    candidate[ROOT]["afi-safi"][0]["local-install"] = ["any"]

    assert bgp.parse(bgp.render(candidate)) == candidate


@pytest.mark.parametrize(
    "native",
    [
        "router bgp 0\nexit\n",
        "router bgp 4294967296\nexit\n",
        "router bgp 64512\n neighbor 192.0.2.1 remote-as 64513\n neighbor 192.0.2.1 remote-as 64513\nexit\n",
        "router bgp 64512\n address-family ipv4 flowspec\n  neighbor 192.0.2.9 activate\n exit-address-family\nexit\n",
        "router bgp 64512\n neighbor 192.0.2.1 remote-as 64513\n neighbor 192.0.2.1 passive\n neighbor 192.0.2.1 passive\nexit\n",
    ],
)
def test_rejects_invalid_asn_duplicate_or_unresolved_statements(native):
    with pytest.raises(ConfigError):
        bgp.parse(native)


@pytest.mark.parametrize(
    "edit",
    [
        lambda data: data[ROOT].update({"router-id": "not-an-ip"}),
        lambda data: data[ROOT].update({"unexpected": True}),
        lambda data: data[ROOT]["neighbor"].append({"address": "192.0.2.102", "remote-as": 64512}),
        lambda data: data[ROOT]["afi-safi"].append(
            {"name": "ipv4-multicast", "activate": ["192.0.2.102"]}
        ),
    ],
)
def test_validate_rejects_mutated_or_injected_structured_data(edit):
    candidate = bgp.parse((LAB / "flowspec.cfg").read_text())
    edit(candidate)

    with pytest.raises(ConfigError):
        bgp.validate(candidate)


def test_frr_bgp_candidate_does_not_convert_as_config_db_or_another_profile():
    native = (LAB / "flowspec.cfg").read_text()
    candidate = bgp.parse(native)
    config_db = '{"BGP_NEIGHBOR": {"192.0.2.102": {"rrclient": "0"}}}'

    with pytest.raises(ConfigError):
        bgp.parse(config_db)
    with pytest.raises(ConfigError):
        translate("sonic", candidate)
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)


@pytest.mark.parametrize("identifier", [None, "0", "100", "18446744073709551615"])
def test_fabric_is_explicit_even_without_instance_id(identifier):
    native = (LAB / "fabric.cfg").read_text()
    suffix = f" instance-id {identifier}" if identifier is not None else ""
    native = native.replace(" instance-id 100", suffix)
    data = bgp.parse(native)
    expected = {"instance-id": identifier} if identifier is not None else {}
    assert data[ROOT]["afi-safi"][0]["fabric"] == expected
    assert bgp.render(data) == native


@pytest.mark.parametrize("value", [True, 100, "-1", "01", "18446744073709551616", "1\nexit"])
def test_instance_id_requires_uint64_json_string(value):
    data = bgp.parse((LAB / "fabric.cfg").read_text())
    data[ROOT]["afi-safi"][0]["fabric"]["instance-id"] = value
    with pytest.raises(ConfigError):
        bgp.render(data)


@pytest.mark.parametrize(
    "ports",
    [
        [],
        ["any", "Ethernet0"],
        ["Ethernet0", "Ethernet0"],
        ["Ethernet1\nexit"],
        ["Ethernet00"],
        ["eth0"],
        ["Ethernet*"],
    ],
)
def test_reject_lossy_or_invalid_install_ports(ports):
    data = bgp.parse((LAB / "flowspec.cfg").read_text())
    data[ROOT]["afi-safi"][0]["local-install"] = ports
    with pytest.raises(ConfigError):
        bgp.render(data)


@pytest.mark.parametrize(
    ("source", "replacement"),
    [
        ("router bgp 64512", "router bgp 64512 vrf red"),
        ("router bgp 64512", "router bgp 0"),
        ("router bgp 64512", "router bgp 4294967296"),
        ("router bgp 64512", "router bgp 64512\nrouter bgp 64513"),
        ("192.0.2.101", "192.0.2.101\n bgp router-id 192.0.2.102"),
        ("192.0.2.106", "224.0.0.1"),
        ("192.0.2.106", "fe80::1%eth0"),
        ("link-state link-state", "ipv4 flowspec"),
        ("instance-id 100", "instance-id 100\n  distribute bgp-fabric-link-state"),
        ("instance-id 100", "instance-id 100\n  local-install Ethernet0"),
        (" activate", " activate\n  neighbor 192.0.2.106 activate"),
        (" activate", " activate\n  neighbor 192.0.2.105 activate"),
        (" exit-address-family", " exit"),
        (" exit-address-family", " exit-address-family\n  local-install Ethernet0"),
        (" exit-address-family", " address-family ipv6 flowspec"),
        ("exit\n", "exit\n show running-config\n"),
        ("exit\n", "exit\n! ignored command\n"),
    ],
)
def test_reject_commands_outside_the_supported_scope(source, replacement):
    native = (LAB / "fabric.cfg").read_text()
    assert source in native
    with pytest.raises(ConfigError):
        bgp.parse(native.replace(source, replacement))


@pytest.mark.parametrize("filename", ["rpki.cfg", "bad-family.cfg"])
def test_negative_files_stay_outside_typed_profile(filename):
    with pytest.raises(ConfigError):
        bgp.parse((LAB / filename).read_text())


def test_multiple_ports_and_peer_activations_keep_their_family():
    data = bgp.parse((LAB / "flowspec.cfg").read_text())
    data[ROOT]["default-ipv4-unicast"] = True
    data[ROOT]["neighbor"].append({"address": "192.0.2.103", "remote-as": 4200000000})
    data[ROOT]["afi-safi"][0]["activate"].append("192.0.2.103")
    data[ROOT]["afi-safi"][0]["local-install"].append("Ethernet4")
    assert bgp.parse(bgp.render(data)) == data


@pytest.mark.parametrize("action", ["parse-sonic-frr-bgp", "translate-sonic-frr-bgp"])
def test_cli_errors_omit_private_input_and_paths(action, tmp_path, monkeypatch, capsys):
    private = tmp_path / "private-branch"
    private.write_text("unrecognized-sensitive-input")
    monkeypatch.setattr(sys, "argv", ["rosetta", action, str(private)])
    with pytest.raises(SystemExit) as failure:
        main()
    output = capsys.readouterr()
    assert failure.value.code == 2
    assert output.out == ""
    assert "private-branch" not in output.err and private.read_text() not in output.err
    assert "standalone SONiC FRR BGP" in output.err
