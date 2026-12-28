"""Reapply the recorded SONiC resolver and pool shapes, keeping other target profiles strict."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

ROOTDIR = Path(__file__).resolve().parents[2]
ARCHIVE = ROOTDIR / "fixtures/captures/sonic/campaigns"


@pytest.mark.parametrize("name", ["sonic-more-dns-resolver-options", "sonic-clock-ntp-pool"])
def test_stored_readback_is_lossless_but_unqualified(name):
    (path,) = ARCHIVE.glob("*/" + name + ".json")
    record = json.loads(path.read_text())
    assert record["status"] == "passed"
    expected = record["expected_config"]
    observed = record["sanitized_readback_config"]
    assert expected == observed
    source = json.dumps(observed)
    model = parse("sonic", source)
    assert json.loads(translate("sonic", model)) == observed
    report = check_device("sonic", json.dumps(expected), readback=source)
    assert report.comparison == "identical" and report.candidate.round_trip
    assert not report.passed_offline_checks
    assert not any(
        leaf in repr(report) for leaf in ("192.0.2.53", "lab.invalid", "lab.example.invalid")
    )
    for profile in ("vyos", "iosxe", "iosxe_sdwan", "ios", "nxos", "iosxr", "eos"):
        with pytest.raises(ConfigError):
            translate(profile, model)


@pytest.mark.parametrize(
    "opts",
    [
        {"search": "lab.example.net", "ndots": "0"},
        {
            "search": ["first.example.net", "second.example.net"],
            "attempts": "5",
            "timeout": "30",
            "ndots": "15",
        },
        {"ndots": "1"},
        {"timeout": "1", "attempts": "1"},
    ],
)
def test_resolver_layout_and_omissions(opts):
    db = {"DNS_OPTIONS": {"GLOBAL": opts}}
    native = json.dumps(db)
    model = parse("sonic", native)
    assert json.loads(translate("sonic", model)) == db
    assert (
        "sonic-dns-resolver-dependency-unconfirmed"
        in check_device("sonic", native).candidate.issues
    )


@pytest.mark.parametrize(
    "opts",
    [
        {"attempts": "0"},
        {"attempts": "6"},
        {"timeout": "31"},
        {"ndots": "16"},
        {"timeout": "01"},
        {"timeout": 1},
        {"attempts": True},
        {"unknown": "1"},
        {"search": []},
        {"search": "bad..example"},
        {"ndots": "-1"},
        {},
    ],
)
def test_invalid_resolver_options(opts):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"DNS_OPTIONS": {"GLOBAL": opts}}))


@pytest.mark.parametrize(
    "opts",
    [
        {
            "server_address": "pool.example.net",
            "association_type": "pool",
            "resolve_as": "2001:db8::1",
            "trusted": "no",
        },
        {"association_type": "server", "iburst": "off", "admin_state": "disabled"},
        {"server_address": "pool.example.net"},
        {},
    ],
)
def test_pool_and_ordinary_ip_rows_remain_distinct(opts):
    db = {"NTP_SERVER": {"192.0.2.1": {"iburst": "on"}, "pool.example.net": opts}}
    model = parse("sonic", json.dumps(db))
    system = model[ROOT]["system"]["config"]
    assert system["ntp-server"] == ["192.0.2.1"]
    assert system["sonic-ntp-association"][0]["host"] == "pool.example.net"
    assert json.loads(translate("sonic", model)) == db


@pytest.mark.parametrize(
    "key,value",
    [
        ("pool..example.net", {}),
        ("pool.example.net", {"server_address": "other.example.net"}),
        ("pool.example.net", {"association_type": "peer"}),
        ("pool.example.net", {"resolve_as": "a;bad"}),
        ("pool.example.net", {"trusted": "true"}),
        ("pool.example.net", {"iburst": True}),
        ("pool.example.net", {"key": "3"}),
        ("pool.example.net", {"admin_state": "on"}),
        ("pool.example.net", {"association-type": "pool"}),
        ("bad.example.net/24", {}),
        ("999.0.0.1", {"association_type": "server"}),
        ("1.2.3", {}),
    ],
)
def test_invalid_time_sources(key, value):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"NTP_SERVER": {key: value}}))
