import json
from copy import deepcopy

import pytest

from opennv_rosetta import PLATFORMS, ROOT, ConfigError, parse, translate
from opennv_rosetta.openconfig import SYSTEM, from_openconfig, to_openconfig


def export_system(system):
    return to_openconfig({ROOT: {"system": system}})[SYSTEM]


def import_system(obj):
    return from_openconfig({SYSTEM: obj})[ROOT]["system"]


def test_system_resolver_ntp_and_identity_round_trip():
    native = {
        "config": {
            "hostname": "edge-a",
            "domain-name": "lab.example",
            "name-server": ["192.0.2.53", "2001:db8::53"],
            "domain-search": ["lab.example", "example"],
            "ntp-server": ["192.0.2.123", "2001:db8::123"],
            "ntp-admin-state": "enabled",
        }
    }
    projected = export_system(native)
    assert projected == {
        "config": {"hostname": "edge-a", "domain-name": "lab.example"},
        "dns": {
            "config": {"search": ["lab.example", "example"]},
            "servers": {
                "server": [
                    {"address": "192.0.2.53", "config": {"address": "192.0.2.53", "port": 53}},
                    {"address": "2001:db8::53", "config": {"address": "2001:db8::53", "port": 53}},
                ]
            },
        },
        "ntp": {
            "config": {"enabled": True},
            "servers": {
                "server": [
                    {"address": "192.0.2.123", "config": {"address": "192.0.2.123", "port": 123}},
                    {
                        "address": "2001:db8::123",
                        "config": {"address": "2001:db8::123", "port": 123},
                    },
                ]
            },
        },
    }
    assert import_system(projected) == native
    assert export_system(import_system(projected)) == projected


@pytest.mark.parametrize(
    "native",
    [
        {"config": {"sonic-dns-options": {"timeout": 2}}},
        {"config": {"sonic-ntp-association": [{"host": "time.example", "iburst": "on"}]}},
        {"config": {"nxos-name-server": [{"vrf": "management", "address": ["192.0.2.53"]}]}},
    ],
)
def test_rejects_native_values_outside_lossless_subset(native):
    with pytest.raises(ConfigError):
        export_system(native)


def test_rejects_nondefault_ports_and_ntp_options():
    dns = {
        "dns": {
            "servers": {
                "server": [
                    {"address": "192.0.2.53", "config": {"address": "192.0.2.53", "port": 5353}}
                ]
            }
        }
    }
    ntp = {
        "ntp": {
            "servers": {
                "server": [
                    {"address": "time.example", "config": {"address": "time.example", "port": 123}}
                ]
            }
        }
    }
    with pytest.raises(ConfigError):
        import_system(dns)
    with pytest.raises(ConfigError):
        import_system(ntp)


def test_rejects_unknown_system_fields():
    with pytest.raises(ConfigError):
        export_system({"config": {"hostname": "edge-a", "ntp-source-interface": "Loopback0"}})
    with pytest.raises(ConfigError):
        import_system({"ntp": {"config": {"enable-ntp-auth": True}}})


@pytest.mark.parametrize(
    "native",
    [
        {"config": {}},
        {"config": {"name-server": []}},
        {"config": {"ntp-server": []}},
    ],
)
def test_rejects_empty_native_system_data(native):
    with pytest.raises(ConfigError):
        export_system(native)


@pytest.mark.parametrize(
    "obj", [{}, {"config": {}}, {"dns": {}}, {"dns": {"servers": {"server": []}}}]
)
def test_rejects_empty_openconfig_system_data(obj):
    with pytest.raises(ConfigError):
        import_system(obj)


@pytest.mark.parametrize("os", PLATFORMS)
def test_identical_basic_dns_and_time_servers_on_every_platform(os):
    source = "ip name-server 192.0.2.53\nntp server 192.0.2.123\n"
    expected = {
        "iosxr": "domain name-server 192.0.2.53\nntp\n server 192.0.2.123\n!\n",
        "vyos": "set system name-server 192.0.2.53\nset service ntp server 192.0.2.123\n",
        "sonic": '{"DNS_NAMESERVER":{"192.0.2.53":{}},"NTP_SERVER":{"192.0.2.123":{}}}',
    }.get(os, source)
    data = to_openconfig(parse("iosxe", source), platform="iosxe")
    native = from_openconfig(data, platform=os)
    raw = translate(os, native)
    if os == "sonic":
        assert json.loads(raw) == json.loads(expected)
    else:
        assert raw == expected
    assert to_openconfig(parse(os, expected), platform=os) == data


def test_omitted_default_ports_and_ordered_search_are_preserved():
    original = parse(
        "vyos",
        "set system name-server 192.0.2.9\nset system name-server 192.0.2.8\nset system domain-search b.example\nset system domain-search a.example\nset service ntp server 192.0.2.123\n",
    )
    data = to_openconfig(original)
    for service in ("dns", "ntp"):
        for row in data[SYSTEM][service]["servers"]["server"]:
            del row["config"]["port"]
    snapshot = deepcopy(data)
    assert from_openconfig(data, platform="vyos") == original
    assert data == snapshot


@pytest.mark.parametrize("enabled", [True, False])
def test_sonic_explicit_time_service_state(enabled):
    db = {"NTP": {"global": {"admin_state": "enabled" if enabled else "disabled"}}}
    data = to_openconfig(parse("sonic", json.dumps(db)))
    assert data == {SYSTEM: {"ntp": {"config": {"enabled": enabled}}}}
    assert json.loads(translate("sonic", from_openconfig(data, platform="sonic"))) == db


@pytest.mark.parametrize("service", ["dns", "ntp"])
@pytest.mark.parametrize("fault", ["server-port", "mismatched-key", "duplicate", "optional-data"])
def test_server_extras_and_conflicts_fail_closed(service, fault):
    data = to_openconfig(parse("iosxe", "ip name-server 192.0.2.53\nntp server 192.0.2.123\n"))
    rows = data[SYSTEM][service]["servers"]["server"]
    if fault == "server-port":
        rows[0]["config"]["port"] = 10000
    elif fault == "duplicate":
        rows.append(deepcopy(rows[0]))
    elif fault == "optional-data":
        rows[0]["config"]["association-type"] = "PEER"
    else:
        rows[0]["config"]["address"] = "192.0.2.8"
    with pytest.raises(ConfigError):
        from_openconfig(data)
