import pytest

from opennv_rosetta import PLATFORMS, ROOT, ConfigError, merge, parse, translate

EDGE = "iosxe_sdwan"
HEAD = "sdwan\n interface GigabitEthernet1\n  tunnel-interface\n   "


@pytest.mark.parametrize(
    "config",
    [
        "system\n vbond 192.0.2.1 local",
        "system\n vbond 192.0.2.256",
        "system\n vbond invalid..lab",
        "system\n vbond -edge.lab",
        "sdwan\n interface GigabitEthernet1\n  tloc-extension GigabitEthernet1",
        "sdwan\n interface GigabitEthernet1\n  tloc-extension GigabitEthernet2\n  tunnel-interface",
        "sdwan\n omp\n  address-family ipv6\n   advertise made-up",
        "sdwan\n omp\n  address-family ipv4\n   advertise bgp\n   no advertise bgp",
        "sdwan\n omp\n  graceful-restart\n  no graceful-restart",
        "sdwan\n omp\n  address-family ipv4 vrf 5\n   advertise connected",
        "policy\n control-policy P\n  default-action accept",
        "apply-policy\n site-list LAB control-policy P out",
        "vpn 0\n interface ge0/0",
        HEAD + "bind GigabitEthernet1",
        HEAD + "color mpls\n   restrict",
        HEAD + "color blue\n   color green",
        HEAD + "allow-service all\n   no allow-service sshd",
        HEAD + "allow-service dhcp\n   no allow-service dhcp",
        HEAD + "allow-service unknown",
        HEAD + "color unknown",
    ],
)
def test_reject_ambiguous_or_nonedge_commands(config):
    with pytest.raises(ConfigError):
        parse(EDGE, config)


@pytest.mark.parametrize("platform", [p for p in PLATFORMS if p != EDGE])
def test_ensure_controller_managed_transport_is_never_translated_to_autonomous_platform(platform):
    command = HEAD + "color mpls restrict"
    with pytest.raises(ConfigError):
        parse(platform, command)
    with pytest.raises(ConfigError):
        translate(platform, parse(EDGE, command))


def test_preserve_explicit_service_disablement_and_independent_families():
    config = (
        HEAD
        + "color mpls restrict\n   allow-service dhcp\n   allow-service icmp\n !\n omp\n  address-family ipv4\n   advertise static"
    )
    update = HEAD + "no allow-service icmp\n !\n omp\n  address-family ipv6\n   advertise connected"
    candidate = merge(parse(EDGE, update), parse(EDGE, config))
    details = candidate[ROOT]["sd-wan"]
    assert details["transport"][0]["tunnel"]["service"] == [
        {"name": "dhcp", "enabled": True},
        {"name": "icmp", "enabled": False},
    ]
    assert len(details["omp"]["omp-family"]) == 2
    rendered = translate(EDGE, candidate)
    assert "no allow-service icmp" in rendered
    assert parse(EDGE, rendered) == candidate


@pytest.mark.parametrize(
    "line",
    [
        "hello-interval 99",
        "hello-interval 600001",
        "hello-tolerance 11",
        "hello-tolerance 6001",
        "hello-interval 6001\n   hello-tolerance 12",
        "max-control-connections 101",
        "nat-refresh-interval 0",
        "nat-refresh-interval 61",
        "vmanage-connection-preference 9",
        "carrier carrier9",
        "carrier default1",
        "port-hop\n   no port-hop",
        "max-control-connections 01",
    ],
)
def test_transport_guardrails(line):
    with pytest.raises(ConfigError):
        parse(EDGE, HEAD + line)


def test_transport_tolerance_uses_seconds_and_interval_uses_milliseconds_after_merge():
    current = parse(EDGE, HEAD + "hello-interval 6000\n   hello-tolerance 12")
    assert parse(EDGE, translate(EDGE, current)) == current
    with pytest.raises(ConfigError):
        merge(parse(EDGE, HEAD + "hello-interval 6001"), current)


def test_global_tunnel_and_bfd_scopes_do_not_overwrite_each_other():
    text = """system
 port-hop
 controller-group-list 2 5
sdwan
 interface GigabitEthernet1
  tunnel-interface
   no port-hop
   hello-interval 3000
   hello-tolerance 15
 omp
  ecmp-limit 4
  send-path-limit 8
bfd color mpls
 hello-interval 500
 pmtu-discovery
bfd color red
 hello-interval 200
"""
    model = parse(EDGE, text)
    update = parse(EDGE, "bfd color red\n no pmtu-discovery")
    candidate = merge(update, model)
    wan = candidate[ROOT]["sd-wan"]
    assert wan["config"] == {"port-hop": True, "controller-group-list": [2, 5]}
    assert wan["transport"][0]["tunnel"] == {
        "port-hop": False,
        "hello-interval": 3000,
        "hello-tolerance": 15,
    }
    assert wan["bfd-color"] == [
        {"color": "mpls", "hello-interval": 500, "pmtu-discovery": True},
        {"color": "red", "hello-interval": 200, "pmtu-discovery": False},
    ]
    assert parse(EDGE, translate(EDGE, candidate)) == candidate
    for platform in set(PLATFORMS) - {EDGE}:
        with pytest.raises(ConfigError):
            translate(platform, candidate)


@pytest.mark.parametrize(
    "text",
    [
        "system\n port-offset 20",
        "system\n control-session-pps 0",
        "system\n control-session-pps 65536",
        "system\n max-omp-sessions 101",
        "system\n controller-group-list 1 1",
        "system\n controller-group-list 1 -3",
        "system\n overlay-id 4294967296",
        "sdwan\n omp\n  send-path-limit 0",
        "sdwan\n omp\n  send-path-limit 33",
        "sdwan\n omp\n  ecmp-limit 17",
        "bfd color mpls",
        "bfd color unknown\n pmtu-discovery",
        "bfd color mpls\n hello-interval 310001",
        "bfd color mpls\n hello-interval 99",
        "bfd color red\n pmtu-discovery\nbfd color red\n no pmtu-discovery",
        "track MISSING endpoint-tracker",
        "endpoint-tracker T\n tracker-type static-route",
        "endpoint-tracker T\n endpoint-ip 192.0.2.1",
        "endpoint-tracker T\n tracker-type static-route\n endpoint-ip 192.0.2.1 tcp 0",
    ],
)
def test_unqualified_sdwan_fragments_fail_closed(text):
    with pytest.raises(ConfigError):
        parse(EDGE, text)


@pytest.mark.parametrize(
    "setting",
    [
        "interval 10",
        "interval 601",
        "multiplier 0",
        "multiplier 11",
        "threshold 99",
        "threshold 1001",
    ],
)
def test_tracker_declared_bounds_take_precedence_over_conflicting_examples(setting):
    text = "endpoint-tracker PROBE\n tracker-type static-route\n endpoint-ip 192.0.2.53 udp 53\n "
    with pytest.raises(ConfigError):
        parse(EDGE, text + setting)


@pytest.mark.parametrize(
    "family,protocol",
    [(family, name) for family in ("ipv4", "ipv6") for name in ("eigrp", "isis", "lisp")]
    + [("ipv4", "ospf external")],
)
def test_qualified_route_sources_preserve_family_in_manager_addon(family, protocol):
    from opennv_rosetta import parse_cli_addon, render_cli_addon

    native = f"sdwan\n omp\n  address-family {family}\n   advertise {protocol}\n"
    candidate = parse(EDGE, native)
    (row,) = candidate[ROOT]["sd-wan"]["omp"]["omp-family"]
    key = "advertise-" + protocol.replace(" ", "-")
    assert row == {"family": family, key: True}
    assert parse(EDGE, translate(EDGE, candidate)) == candidate
    assert parse_cli_addon(render_cli_addon(candidate)) == candidate
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)
    row[key] = False
    with pytest.raises(ConfigError):
        translate(EDGE, candidate)


@pytest.mark.parametrize(
    "statement",
    [
        "advertise ospf external",
        "advertise ospfv3 external",
        "no advertise lisp",
        "advertise isis route-map UNKNOWN",
        "advertise eigrp\n   advertise eigrp",
    ],
)
def test_unqualified_v6_omp_spelling_and_duplicates_are_rejected(statement):
    with pytest.raises(ConfigError):
        parse(EDGE, "sdwan\n omp\n  address-family ipv6\n   " + statement + "\n")
