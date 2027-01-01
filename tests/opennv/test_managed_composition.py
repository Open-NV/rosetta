"""Public API tests spanning the controller-managed edge fragment families."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate

PROFILE = "iosxe_sdwan"
LOCAL = """policy
 access-list LAB
  sequence 20
   match
    destination-ip 198.51.100.0/24
   action drop
    log
  sequence 10
   match
    source-ip 192.0.2.1/32
   action accept
    policer RATE
  default-action drop
 policer RATE
  rate 10000000000
  burst 15000
  exceed drop
"""
HANDOFF = """sdwan
 ip load-sharing algorithm ip-and-ports
 service-chain SC16
  service-chain-description LAB-16
  service-chain-vrf 101
  no service-chain-enable
  track-enable
  service netsvc10
   sequence 65535
   service-transport-ha-pair 1
    active tx ipv6 2001:db8::1 GigabitEthernet 1
  service firewall
   sequence 1
   service-transport-ha-pair 1
    active tx ipv4 192.0.2.50 GigabitEthernet 2 endpoint-tracker LAB
    backup tx ipv4 192.0.2.51 GigabitEthernet 3
"""
PROXY = """sslproxy
 settings minimum-tls-ver tlsv1.2
 settings failure-mode close
"""


def test_policy_overlay_service_and_global_proxy_compose():
    source = LOCAL + HANDOFF + PROXY
    model = parse(PROFILE, source)
    cli = translate(PROFILE, model)
    assert parse(PROFILE, cli) == model
    assert cli.splitlines().count("sdwan") == cli.splitlines().count("policy") == 1
    assert cli.index("sequence 1\n") < cli.index("sequence 65535\n")
    assert cli.index("sequence 10\n") < cli.index("sequence 20\n")
    assert "\nsslproxy\n" in cli and " enable\n" not in cli and " no enable\n" not in cli
    assert " settings minimum-tls-ver tlsv1.2" in cli
    wan = model[ROOT]["sd-wan"]
    assert wan["managed-policy"]["policer"][0]["rate"] == "10000000000"
    result = check_device(PROFILE, source)
    assert result.candidate.round_trip
    assert {
        "managed-service-endpoint-tracker-routing-review-required",
        "managed-ssl-proxy-activation-unspecified",
        "iosxe-sdwan-policer-rate-burst-and-interface-review-required",
        "iosxe-sdwan-local-policy-attachment-and-implicit-drop-review-required",
        "managed-release-template-ownership-and-rollback-review-required",
    } <= set(result.candidate.issues)


@pytest.mark.parametrize("source", [LOCAL, HANDOFF, PROXY])
def test_managed_service_or_policy_cannot_cross_profile(source):
    obj = parse(PROFILE, source)
    with pytest.raises(ConfigError):
        translate("iosxe", obj)
    if source == PROXY:
        # The same global stanza occurs in Cisco's autonomous SD-Routing reference.
        autonomous = parse("iosxe", source)
        assert (
            autonomous[ROOT]["xe-sd-routing"]["ssl-proxy"]
            == obj[ROOT]["managed-services"]["ssl-proxy"]
        )
        assert "managed-services" not in autonomous[ROOT]
        with pytest.raises(ConfigError):
            translate(PROFILE, autonomous)
    else:
        with pytest.raises(ConfigError):
            parse("iosxe", source)


@pytest.mark.parametrize(
    "source",
    [
        HANDOFF.replace("SC16", "FILTER-A"),
        HANDOFF.replace("SC16", "SC17"),
        HANDOFF.replace("backup tx", "backup rx"),
        HANDOFF.replace("ha-pair 1", "ha-pair 2"),
        HANDOFF.replace("ipv4 192.0.2.51", "ipv6 2001:db8::4"),
        HANDOFF.replace("sequence 65535", "sequence 1"),
        HANDOFF.replace(" service-chain SC16", " appqoe tcpopt enable\n service-chain SC16"),
        "sdwan\n sslproxy\n  enable\n",
        "appqoe tcpopt enable\n",
        PROXY.replace("minimum-tls-ver", "minimum-tls-version"),
        PROXY + " enable\n no enable\n",
        LOCAL.replace("policer RATE\n  rate", "policer LIMIT\n  rate"),
        LOCAL.replace("rate 10000000000", "rate 10000000001"),
        LOCAL + " data-policy LAB\n",
        LOCAL + " app-route-policy LAB\n",
    ],
)
def test_bad_context_dependencies_or_unsupported_counts_are_refused(source):
    with pytest.raises(ConfigError):
        parse(PROFILE, source)


@pytest.mark.parametrize(
    "source,before,after", [(LOCAL, "10000000000", "8000000"), (PROXY, "close", "open")]
)
def test_changes_to_local_policy_and_inspection_need_explicit_review(source, before, after):
    old = parse(PROFILE, source)
    assert merge(old, old) == old
    with pytest.raises(ConfigError):
        merge(parse(PROFILE, source.replace(before, after)), old)


@pytest.mark.parametrize("spelling", ["self", "selfsigned"])
def test_qualified_and_example_enrollment_spellings(spelling):
    src = f"crypto pki trustpoint LAB\n enrollment {spelling}\n revocation-check crl\n"
    obj = parse(PROFILE, src)
    assert f" enrollment {spelling}\n" in translate(PROFILE, obj)
    assert obj == parse(PROFILE, translate(PROFILE, obj))


@pytest.mark.parametrize(
    "port", ["GigabitEthernet2", "GigabitEthernet0/0/2.101", "TenGigabitEthernet0/0/1"]
)
def test_control_traffic_and_class_based_policy_share_one_port(port):
    source = (
        f"interface {port}\n description Partner\n service-policy input DATA\n"
        " control-plane input FILTER1\n control-plane output FILTER2\n"
    )
    obj = parse(PROFILE, source)
    cli = translate(PROFILE, obj)
    assert cli.count(f"interface {port}\n") == 1
    assert parse(PROFILE, cli) == obj
    assert " control-plane input FILTER1\n" in cli
    report = check_device(PROFILE, source)
    assert (
        "managed-interface-control-policy-template-syntax-and-punt-review-required"
        in report.candidate.issues
    )
    assert [x.code for x in report.candidate.unresolved] == ["qos-service-policy"] * 3
    with pytest.raises(ConfigError):
        translate("iosxe", obj)


@pytest.mark.parametrize(
    "cli",
    [
        "interface Loopback1\n control-plane input PUNT\n",
        "interface GigabitEthernet1\n control-plane input PUNT\n control-plane input TWO\n",
        "interface GigabitEthernet1\n control-plane output " + "x" * 41 + "\n",
        "interface GigabitEthernet1\n control-plane input FILTER test\n",
        "interface GigabitEthernet1\n control-plane service-policy input PUNT\n",
        "interface GigabitEthernet1\n control-plane input BAD/VALUE\n",
        "control-plane input FILTER\n",
    ],
)
def test_invalid_interface_control_plane_forms_are_refused(cli):
    with pytest.raises(ConfigError):
        parse(PROFILE, cli)


def test_managed_port_keeps_all_three_attachments_and_one_header():
    source = (
        "interface GigabitEthernet1\n description Partner\n cts manual\n"
        " control-plane input PUNT\n service-policy input DATA\n"
    )
    model = parse(PROFILE, source)
    output = translate(PROFILE, model)
    assert output.count("interface GigabitEthernet1\n") == 1
    assert " cts manual\n" in output
    assert parse(PROFILE, output) == model
    for prefix in ["cts sgt ", "cts role-based sgt-map 192.0.2.5 sgt "]:
        with pytest.raises(ConfigError):
            parse(PROFILE, prefix + "9" * 5000)


def test_global_proxy_header_is_not_confused_with_a_service_value():
    source = HANDOFF.replace("endpoint-tracker LAB", "endpoint-tracker sslproxy") + PROXY
    obj = parse(PROFILE, source)
    cli = translate(PROFILE, obj)
    assert cli.splitlines().count("sslproxy") == 1
    assert "endpoint-tracker sslproxy\n" in cli
    assert parse(PROFILE, cli) == obj
