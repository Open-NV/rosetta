import json
import shlex

import pytest

from opennv_rosetta import PLATFORMS, ROOT, ConfigError, inspect, parse, translate, validate

CLI = ["ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr", "eos"]


@pytest.mark.parametrize("platform", PLATFORMS)
def test_ordered_resolvers_and_snmp_metadata(platform):
    doc = parse(
        "iosxe",
        "ip name-server 192.0.2.1 192.0.2.2\nsnmp-server contact lab-operations@example.invalid\nsnmp-server location Lab Room 4",
    )
    assert parse(platform, translate(platform, doc)) == doc


@pytest.mark.parametrize("platform", CLI)
def test_banner_literal_is_not_a_command(platform):
    doc = {ROOT: {"system": {"config": {"login-banner": "hostname UNTRUSTED"}}}}
    native = translate(platform, doc)
    assert parse(platform, native) == doc
    assert len(inspect(platform, native).statements) == 1


def test_vyos_pre_and_post_login_banners_are_distinct_single_line_values():
    native = (
        "set system login banner pre-login 'Before authentication'\n"
        "set system login banner post-login 'After authentication notice'"
    )
    doc = parse("vyos", native)
    cfg = doc[ROOT]["system"]["config"]
    assert cfg["pre-login-banner"] == "Before authentication"
    assert cfg["post-login-banner"] == "After authentication notice"
    rendered = translate("vyos", doc)
    assert rendered == native + "\n"
    assert parse("vyos", rendered) == doc


@pytest.mark.parametrize("value", ["after\nauthentication", r"after\nauthentication"])
def test_vyos_post_login_banner_defers_multiline_and_rejects_line_injection(value):
    candidate = {ROOT: {"system": {"config": {"post-login-banner": value}}}}
    with pytest.raises(ConfigError):
        validate(candidate)
    native = "set system login banner post-login " + shlex.quote(value)
    with pytest.raises(ConfigError):
        parse("vyos", native)


@pytest.mark.parametrize(
    "platform,native",
    [
        ("ios", "ip domain name -lab.example"),
        ("iosxe", "ip domain name lab..example"),
        ("nxos", "ip name-server 192.0.2.1 192.0.2.1"),
        ("ios", "ip name-server 2001:db8::1%lo"),
        ("ios", "clock timezone UTC 0 60"),
        ("ios", "clock timezone UTC -13 0"),
        ("nxos", "clock timezone UTC"),
        ("iosxe", "logging buffered 0 informational"),
        ("ios", "logging host 192.0.2.1 transport udp port 65536"),
        ("ios", "logging trap unrestricted"),
        ("ios", "ip ssh version 1"),
        ("iosxe_sdwan", "restconf"),
        ("ios", "snmp-server contact invalid;hostname INJECTED"),
        ("nxos", "lldp timer 0"),
        ("iosxr", "lldp run"),
        ("ios", "banner login #leading#trailing#"),
        ("eos", "banner login\nnever terminated"),
        ("eos", "banner motd\nline one\n EOF \nEOF"),
        ("vyos", "set service ssh port 0"),
        ("sonic", '{"LLDP":{"GLOBAL":{"enabled":true,"unknown":2}}}'),
        ("sonic", '{"DNS_OPTIONS":{"global":{"search":["example.invalid"]}}}'),
        ("sonic", '{"DNS_OPTIONS":{"GLOBAL":{"search":["bad..example"]}}}'),
        ("sonic", '{"NTP_SERVER":{"192.0.2.1":{"iburst":"yes"}}}'),
        ("sonic", '{"SYSLOG_SERVER":{"192.0.2.5":{"protocol":"tcp"}}}'),
    ],
)
def test_invalid_or_ambiguous_services(platform, native):
    with pytest.raises(ConfigError):
        parse(platform, native)


@pytest.mark.parametrize("value", ["hello\nend", "line\rnext", "ok\u2028hostname BAD", "ok\x00x"])
def test_reject_injected_banner_line(value):
    with pytest.raises(ConfigError):
        validate({ROOT: {"system": {"config": {"motd-banner": value}}}})


def test_eos_multiline_banner_stays_opaque():
    native = "banner motd\nline one\nhostname OTHER\nEOF\nhostname REAL"
    snapshot = inspect("eos", native)
    assert [(s.index, s.command) for s in snapshot.statements] == [
        (1, "banner motd"),
        (5, "hostname REAL"),
    ]
    doc = parse("eos", native)
    config = doc[ROOT]["system"]["config"]
    assert config["eos-motd-text"] == "line one\nhostname OTHER"
    assert config["hostname"] == "REAL"
    assert parse("eos", translate("eos", doc)) == doc


def test_managed_ntp_order_and_options():
    doc = parse("iosxe", "ntp server 192.0.2.123 version 4 prefer")
    assert translate("iosxe_sdwan", doc) == "ntp server 192.0.2.123 prefer version 4\n"


def test_scoped_resolver_and_log_target_never_fall_back_to_global():
    for source, native in [
        ("eos", "ip name-server vrf OOB 192.0.2.53 priority 1"),
        ("nxos", "logging server 192.0.2.2 6 use-vrf management"),
        ("iosxr", "logging 192.0.2.2 vrf OOB"),
    ]:
        doc = parse(source, native)
        with pytest.raises(ConfigError):
            translate("iosxe", doc)


def test_sonic_multiple_ntp_source_interfaces_and_explicit_disable():
    config = {
        "NTP": {"global": {"admin_state": "disabled", "src_intf": ["Ethernet0", "Ethernet4"]}},
        "NTP_SERVER": {"2001:db8::1": {"admin_state": "enabled", "iburst": "off"}},
    }
    model = parse("sonic", json.dumps(config))
    assert json.loads(translate("sonic", model)) == config
    with pytest.raises(ConfigError):
        translate("ios", model)


@pytest.mark.parametrize("platform", ["ios", "iosxe", "eos"])
def test_independent_explicit_routing_flags(platform):
    native = "no ip routing\nipv6 unicast-routing\n"
    model = parse(platform, native)
    assert model == {
        ROOT: {"system": {"config": {"ipv4-routing": False, "ipv6-unicast-routing": True}}}
    }
    assert translate(platform, model).strip() == native.strip()
    assert "ipv4-routing" not in parse(platform, "ipv6 unicast-routing")[ROOT]["system"]["config"]


@pytest.mark.parametrize("platform", ["iosxr", "nxos", "sonic", "vyos"])
def test_no_implicit_routing_equivalence(platform):
    for native in ("no ip routing", "ipv6 unicast-routing"):
        with pytest.raises(ConfigError):
            parse(platform, native)
        with pytest.raises(ConfigError):
            translate(platform, parse("eos", native))


def test_managed_sdwan_global_ipv6_routing_is_explicit_and_roundtrips():
    model = parse("iosxe_sdwan", "ipv6 unicast-routing")
    assert "ipv6 unicast-routing" in translate("iosxe_sdwan", model)
    with pytest.raises(ConfigError):
        translate("iosxe", model)


@pytest.mark.parametrize(
    "native",
    [
        "ip routing\nno ip routing",
        "ip routing vrf blue",
        "no ip routing delete-routes",
        "default ip routing",
        "interface Ethernet1\n ip routing",
    ],
)
def test_no_silent_route_removal_or_conflicting_intent(native):
    with pytest.raises(ConfigError):
        parse("eos", native)
