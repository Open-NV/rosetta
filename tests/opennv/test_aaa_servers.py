import json
from pathlib import Path

import pytest

from opennv_rosetta.aaa_servers import AAAConfig, Group, Server, from_data, parse, render
from opennv_rosetta.model import ConfigError

CASES = {
    "ios": "aaa group server tacacs+ LAB-TAC\n server 192.0.2.20\n",
    "iosxe": "radius server RAD-LAB\n address ipv4 192.0.2.60 auth-port 1812 acct-port 1813\n!\n",
    "nxos": "radius-server host 192.0.2.20\ntacacs-server host 192.0.2.21\naaa group server tacacs+ LAB-TAC\n server 192.0.2.21\n use-vrf management\n",
    "eos": "radius-server host 192.0.2.50\naaa group server radius LAB-RAD\n server 192.0.2.50\n",
    "iosxr": "radius-server host 192.0.2.20 auth-port 1812 acct-port 1813 timeout 3 retransmit 2\naaa group server radius LAB-RAD\n server-private 192.0.2.20 auth-port 1812 acct-port 1813\n",
    "vyos": "set system login radius server 192.0.2.20 port 1812\nset system login radius server 192.0.2.20 timeout 3\nset system login radius source-address 192.0.2.1\n",
    "sonic": '{"RADIUS_SERVER":{"192.0.2.77":{"auth_port":"1812","timeout":"8","retransmit":"2","priority":"10"}},"TACPLUS_SERVER":{"192.0.2.79":{"tcp_port":"49","priority":"1","timeout":"4"}}}',
}


@pytest.mark.parametrize("platform", CASES)
def test_supported_profile_subset_round_trips(platform):
    first = parse(platform, CASES[platform])
    second = parse(platform, render(platform, first.data()))
    assert second == first


def test_groups_keep_protocol_membership_order_and_vrf():
    config = parse("nxos", CASES["nxos"])
    assert config.groups[0].protocol == "tacacs+"
    assert config.groups[0].members == ("192.0.2.21",)
    assert config.groups[0].vrf == "management"


@pytest.mark.parametrize(
    "platform,text",
    [
        ("eos", "aaa group server radius LAB\n server 192.0.2.1\n"),
        ("nxos", "aaa group server tacacs+ LAB\n server 192.0.2.1\n"),
    ],
)
def test_profiles_requiring_host_endpoint_reject_unresolved_group_members(platform, text):
    with pytest.raises(ConfigError):
        parse(platform, text)


def test_server_options_preserve_values_and_units():
    data = parse("iosxr", CASES["iosxr"]).xr_radius
    (host,) = data["radius-host"]
    assert (host["auth-port"], host["accounting-port"], host["timeout"], host["retransmit"]) == (
        1812,
        1813,
        3,
        2,
    )
    (member,) = data["radius-group"][0]["radius-member"]
    assert member == {
        "position": 1,
        "scope": "private",
        "address": "192.0.2.20",
        "auth-port": 1812,
        "accounting-port": 1813,
    }


@pytest.mark.parametrize(
    "platform,text",
    [
        ("ios", "radius server LAB\n key LAB-SECRET\n"),
        ("iosxe", "tacacs-server key LAB-SECRET\n"),
        ("vyos", "set system login radius server 192.0.2.1 key lab-secret\n"),
        ("sonic", '{"RADIUS_SERVER":{"192.0.2.1":{"passkey":"lab-secret"}}}'),
    ],
)
def test_rejects_secrets_and_method_lists(platform, text):
    with pytest.raises(ConfigError):
        parse(platform, text)


def test_rejects_unknown_fields_and_incomplete_group_references():
    with pytest.raises(ConfigError):
        from_data({"servers": [{"protocol": "radius", "address": "192.0.2.1", "passkey": "x"}]})
    with pytest.raises(ConfigError):
        from_data({"groups": [{"protocol": "radius", "name": "RAD", "members": ["192.0.2.1"]}]})


@pytest.mark.parametrize("bad", [0, 65536, True, "00001", "1" * 5000])
def test_rejects_invalid_port_values(bad):
    with pytest.raises(ConfigError):
        from_data({"servers": [{"protocol": "radius", "address": "192.0.2.1", "auth_port": bad}]})


def test_sonic_renderer_does_not_emit_empty_tables_or_secrets():
    config = from_data({"servers": [{"protocol": "tacacs+", "address": "192.0.2.9", "port": 49}]})
    rendered = json.loads(render("sonic", config.data()))
    assert rendered == {"TACPLUS_SERVER": {"192.0.2.9": {"tcp_port": "49"}}}


@pytest.mark.parametrize(
    "platform,case_id",
    [
        ("ios", "ios-tacacs-group-no-key"),
        ("iosxe", "iosxe-tacacs-named-server-group"),
        ("nxos", "nxos-radius-server-address"),
        ("eos", "eos-radius-server-group"),
        ("eos", "eos-tacacs-server-group"),
        ("iosxr", "iosxr-radius-server-group"),
        ("iosxr", "iosxr-tacacs-server-group"),
        ("vyos", "vyos-phase3-radius-server-transport"),
        ("vyos", "vyos-tacacs-disabled-server-endpoint"),
        ("sonic", "sonic-radius-timeout"),
        ("sonic", "sonic-tacacs-order"),
    ],
)
def test_current_nonsecret_research_cases_are_projectable(platform, case_id):
    path = Path(__file__).parents[2] / "fixtures" / "research" / f"{platform}.json"
    cases = json.loads(path.read_text())
    case = next(row for row in cases if row["id"] == case_id)
    parsed = parse(platform, case["native"])
    if case_id == "iosxr-radius-server-group":
        assert parsed.xr_radius["radius-host"] and parsed.xr_radius["radius-group"]
    else:
        assert parsed.servers


def test_research_radius_secret_placeholder_is_not_accepted():
    for platform, case_id in (
        ("ios", "ios-aaa-radius-server"),
        ("iosxe", "iosxe-radius-server"),
    ):
        path = Path(__file__).parents[2] / "fixtures" / "research" / f"{platform}.json"
        cases = json.loads(path.read_text())
        case = next(row for row in cases if row["id"] == case_id)
        with pytest.raises(ConfigError):
            parse(platform, case["native"])


def test_research_command_authorization_and_accounting_preserve_named_and_default_lists():
    cases = [
        ("ios", "ios-tacacs-command-authorization-policy"),
        ("iosxe_sdwan", "iosxe-sdwan-aaa-tacacs-login-and-accounting"),
    ]
    for platform, case_id in cases:
        path = Path(__file__).parents[2] / "fixtures" / "research" / f"{platform}.json"
        row = next(case for case in json.loads(path.read_text()) if case["id"] == case_id)
        cfg = parse(platform, row["native"])
        assert render(platform, cfg) == row["native"]
        assert cfg.method_lists[-1].methods == ("group tacacs+",)
        if platform == "ios":
            assert cfg.method_lists[0].privilege_level == 5
            assert cfg.method_lists[0].name == "LAB-COMMANDS"
        else:
            assert cfg.method_lists[-1].kind == "accounting-exec"
            assert cfg.method_lists[-1].accounting_mode == "start-stop"


@pytest.mark.parametrize(
    "address",
    [
        42,
        "999.999.999.999",
        "192.0.02.1",
        ".bad.example",
        "bad..example",
        "--",
        "host name",
        "fe80::1%en0",
    ],
)
def test_rejects_malformed_server_addresses(address):
    with pytest.raises(ConfigError):
        from_data({"servers": [{"protocol": "radius", "address": address}]})


def test_revalidates_preconstructed_typed_objects():
    with pytest.raises(ConfigError):
        render("eos", AAAConfig(servers=(Server("radius", "192.0.2.1", auth_port=True),)))
    with pytest.raises(ConfigError):
        render("nxos", AAAConfig(groups=(Group("radius", "LAB", ["192.0.2.1"]),)))
    with pytest.raises(ConfigError):
        render(
            "eos",
            {"server": [{"protocol": "radius", "address": "192.0.2.1", "disabled": "false"}]},
        )
    with pytest.raises(ConfigError):
        render(
            "eos",
            {"group": [{"protocol": "radius", "name": "LAB", "member": {"bad": "shape"}}]},
        )


def test_ignores_unrelated_cli_text_without_losing_aaa_strictness():
    config = parse(
        "ios",
        "description the key label is not AAA\n"
        "radius server LAB-RAD\n address ipv4 192.0.2.1\n"
        "interface Ethernet1\n description the radius key remains unrelated\n",
    )
    assert config.servers[0].name == "LAB-RAD"
    assert parse("ios", "aaa new-model\n").enabled


def test_rejects_duplicate_endpoints_groups_and_options():
    with pytest.raises(ConfigError):
        parse("eos", "radius-server host 192.0.2.1\nradius-server host 192.0.2.1\n")
    with pytest.raises(ConfigError):
        parse(
            "ios",
            "aaa group server tacacs+ LAB\n server 192.0.2.1\n!\naaa group server tacacs+ LAB\n",
        )
    with pytest.raises(ConfigError):
        parse(
            "vyos",
            "set system login radius server 192.0.2.1 disable\nset system login radius server 192.0.2.1 disable\n",
        )


def test_rejects_duplicate_global_source_and_group_vrf_options():
    with pytest.raises(ConfigError):
        parse(
            "vyos",
            "set system login radius source-address 192.0.2.1\n"
            "set system login radius source-address 192.0.2.2\n",
        )
    with pytest.raises(ConfigError):
        parse(
            "nxos",
            "tacacs-server host 192.0.2.1\n"
            "aaa group server tacacs+ LAB\n"
            " server 192.0.2.1\n"
            " use-vrf management\n"
            " use-vrf default\n",
        )


def test_rejects_unmodeled_children_and_orphan_server_declarations():
    with pytest.raises(ConfigError):
        parse("ios", "radius server LAB-RAD\n address ipv6 2001:db8::1\n")
    with pytest.raises(ConfigError):
        parse("ios", "radius server LAB-RAD\n")


def test_rejects_repeated_vyos_server_options():
    with pytest.raises(ConfigError):
        parse(
            "vyos",
            "set system login radius server 192.0.2.1 port 1812\n"
            "set system login radius server 192.0.2.1 port 1813\n",
        )


def test_context_does_not_bleed_across_top_level_stanza():
    with pytest.raises(ConfigError):
        parse(
            "ios",
            "aaa group server tacacs+ LAB\ninterface Ethernet1\n server 192.0.2.1\n",
        )
