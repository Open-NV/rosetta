import json
from pathlib import Path

import pytest

from lab.eos.campaign.run import CampaignError, prompt_matches
from lab.eos.link import acl as probe

GOOD = """ip access-list WEB4
   10 permit tcp 192.0.2.0/24 host 198.51.100.10 eq 443
   20 permit udp host 192.0.2.53 any range 5300 5310
   90 deny ip any any
!
ipv6 access-list WEB6
   10 permit tcp 2001:db8:1::/64 host 2001:db8:2::10 eq 443
   20 permit udp host 2001:db8:1::53 any range 5300 5310
   90 deny ipv6 any any
!
interface Ethernet1
   no switchport
   description ROSETTA-ACL
   ip access-group WEB4 in
   ipv6 access-group WEB6 out
interface Ethernet2
   description unrelated secret
   ip access-group PRIVATE in
end
"""


def test_selector_returns_only_exact_acl_and_ethernet1_rows():
    result = probe.selected(GOOD)
    assert result == GOOD.split("interface Ethernet2")[0].replace("!\n", "")
    assert "unrelated secret" not in result


@pytest.mark.parametrize(
    "mutate",
    [
        lambda text: text.replace("WEB4", "WEB5", 1),
        lambda text: text.replace("90 deny ip any any", "90 permit ip any any"),
        lambda text: text.replace("ip access-group WEB4 in", "ip access-group OTHER in"),
        lambda text: text.replace("description ROSETTA-ACL", "description OTHER"),
        lambda text: text.replace("   no switchport\n", "", 1),
        lambda text: text.replace(
            "   10 permit tcp", "   10 permit tcp EXTRA\n   10 permit tcp", 1
        ),
    ],
)
def test_selector_rejects_incomplete_or_unexpected_test_rows(mutate):
    with pytest.raises(CampaignError):
        probe.selected(mutate(GOOD))


def test_acl_command_requires_exact_named_prompt():
    assert prompt_matches("ROSETTA", "ROSETTA(config-ipv6-acl-WEB6)#", "portable-acl6")
    assert not prompt_matches("ROSETTA", "ROSETTA(config-ipv6-acl-OTHER)#", "portable-acl6")


class FakeCli:
    def __init__(self, _cid, _deadline):
        self.commands = []
        self.closed = False

    def command(self, command, mode):
        self.commands.append((command, mode))
        return GOOD if command == "show running-config" else ""

    def close(self):
        self.closed = True


def test_run_writes_sanitized_readback_and_closes_cli(monkeypatch, tmp_path):
    cli = FakeCli("unused", 0)
    monkeypatch.setattr(probe, "verify_owned_container", lambda _cid: None)
    monkeypatch.setattr(probe, "CampaignCli", lambda *_args: cli)
    monkeypatch.setattr(probe.time, "sleep", lambda _seconds: None)
    monkeypatch.setattr(probe, "aliases", lambda _cli: {})
    output = tmp_path / "acl.json"
    probe.run("a" * 64, output)
    data = json.loads(output.read_text())
    assert data["complete"] is True
    assert data["network_mode"] == "none"
    assert data["selected"] == probe.selected(GOOD)
    assert "unrelated secret" not in output.read_text()
    assert cli.closed


CAPTURE = json.loads(
    (Path(__file__).parents[2] / "fixtures/captures/eos/link/acl.json").read_text()
)


def test_readback_preserves_both_named_lists_binding_directions_and_routed_prerequisite():
    from opennv_rosetta import parse, translate

    output = CAPTURE["selected"]
    assert CAPTURE["complete"] and CAPTURE["network_mode"] == "none"
    assert probe.selected(output) == output
    assert output.count("eq https") == 2
    fixture = (Path(__file__).parents[2] / "fixtures/devices/acl/eos.cfg").read_text()
    assert tuple(line.strip() for line in fixture.splitlines() if line != "!") == probe.translated()
    expected = parse(
        "eos", fixture.replace("interface Ethernet1\n", "interface Ethernet1\n no switchport\n")
    )
    model = parse("eos", output)
    # EOS can show independent lists in a different order. Rules must stay ordered.
    for value in (model, expected):
        value["opennv-rosetta:device"]["access-lists"]["cli-acl"].sort(key=lambda g: g["family"])
    assert model == expected
    assert parse("eos", translate("eos", model)) == model


def test_all_device_service_aliases_round_trip_as_their_numeric_ports():
    from opennv_rosetta import parse, translate

    observed = CAPTURE["services"]
    sent = [
        f"{i * 10} permit {proto} any any eq {port}"
        for i, (proto, port) in enumerate(
            ((proto, port) for proto, ports in probe.SERVICES.items() for port in ports), 1
        )
    ]
    assert observed["input"] == sent
    assert sum(a != b for a, b in zip(sent, observed["output"], strict=True)) == 30
    for family, title, base in (("ipv4", probe.ACL4, "ip"), ("ipv6", probe.ACL6, "ipv6")):

        def rules(lines):
            return (
                title
                + "\n"
                + "".join(f" {line}\n" for line in lines)
                + f" 900 deny {base} any any\n"
            )

        native = parse("eos", rules(sent))
        assert parse("eos", rules(observed["output"])) == native
        assert parse("eos", translate("eos", native)) == native
        data = probe.to_openconfig(native, platform="eos")
        ruleset = data["openconfig-acl:acl"]["acl-sets"]["acl-set"][0]
        assert ruleset["type"] == "openconfig-acl:ACL_" + family.upper()
        assert probe.from_openconfig(data, platform="eos") == native


def test_alias_probe_accepts_only_expected_shapes(monkeypatch):
    approved = CAPTURE["services"]
    cli = FakeCli(None, None)
    monkeypatch.setattr(probe.time, "sleep", lambda _seconds: None)

    def readback(command, mode):
        if command != "show running-config":
            return ""
        return probe.ACL4 + "\n" + "".join(" " + line + "\n" for line in output)

    cli.command = readback
    output = approved["output"].copy()
    assert probe.aliases(cli) == approved
    output[0] = "10 permit udp any any eq domain"
    with pytest.raises(CampaignError):
        probe.aliases(cli)


@pytest.mark.parametrize(
    "proto,service", [("udp", "https"), ("tcp", "snmp"), ("udp", "bgp"), ("tcp", "nosuchport")]
)
def test_mismatched_or_unknown_service_is_never_treated_as_a_wildcard(proto, service):
    from opennv_rosetta import ConfigError, parse

    with pytest.raises(ConfigError):
        parse("eos", f"ip access-list WEB4\n 10 permit {proto} any any eq {service}\n")


def test_ethernet_mac_binding_has_to_resolve_before_rendering():
    from opennv_rosetta import ConfigError, parse, translate

    fixtures = Path(__file__).parents[2] / "fixtures"
    rows = {r["id"]: r["native"] for r in json.loads((fixtures / "research/eos.json").read_text())}
    with pytest.raises(ConfigError):
        parse("eos", rows["eos-mac-acl-binding"])
    complete = parse("eos", rows["eos-mac-acl"] + rows["eos-mac-acl-binding"])
    assert parse("eos", translate("eos", complete)) == complete
    trial = json.loads((fixtures / "captures/eos/access/trial-1.json").read_text())
    saved = next(row["readback"] for row in trial["cases"] if row["id"] == "mac-acl-ethernet1")
    assert parse("eos", "\n".join(saved).replace("LAB-ACCESS", "LAB-MAC") + "\n") == complete
