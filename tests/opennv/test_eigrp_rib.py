"""Offline comparison of Linux and FRR EIGRP route observations."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta import sonic_frr_eigrp as e
from opennv_rosetta.cli import main

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab/sonic/split/eigrp"
CFG = (LAB / "red-frr.cfg").read_text()
PREFIX = "192.0.2.2/32"
NEIGHBORS = """EIGRP neighbors for AS(100)

H   Address           Interface            Hold   Uptime   SRTT   RTO   Q     Seq
                                           (sec)           (ms)        Cnt    Num
0   203.0.113.2       Ethernet0            11     0        0      2    0      2
"""
LINUX_PATH = {"gateway": "203.0.113.2", "dev": "Ethernet0", "flags": []}


def frr(*hops):
    return json.dumps(
        {
            PREFIX: [
                {
                    "prefix": PREFIX,
                    "protocol": "eigrp",
                    "distance": 90,
                    "table": 254,
                    "vrfName": "default",
                    "selected": True,
                    "destSelected": True,
                    "installed": True,
                    "nexthops": list(hops),
                }
            ]
        }
    )


def hop(interface="Ethernet0", ip="203.0.113.2", *, fib=True, active=True):
    return {"interfaceName": interface, "ip": ip, "fib": fib, "active": active}


def check(routes=None, route=None):
    return e.check(
        CFG,
        CFG,
        NEIGHBORS,
        ["Ethernet0=203.0.113.2"],
        prefix=PREFIX,
        routes=json.dumps([{"dst": "192.0.2.2", "protocol": "eigrp", **LINUX_PATH}])
        if routes is None
        else routes,
        frr_route=frr(hop()) if route is None else route,
    )


def test_matching_active_ribs_pass_and_keep_path_counts_private():
    result = check()
    assert result["matched"]
    assert result["installed_paths"] == result["frr_installed_paths"] == 1
    assert "203.0.113.2" not in json.dumps(result)
    assert "Ethernet0" not in json.dumps(result)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("internalNextHopNum", 2),
        ("internalNextHopActiveNum", False),
        ("internalNextHopFibInstalledNum", 0),
        ("vrfId", False),
        ("prefixLen", 31),
    ],
)
def test_conflicting_frr_route_metadata_is_not_proof_of_forwarding(field, value):
    table = json.loads(frr(hop()))
    table[PREFIX][0][field] = value
    with pytest.raises(ConfigError):
        check(route=json.dumps(table))


def test_noninstalled_backups_do_not_count_as_forwarding():
    alternate = hop("Ethernet4", "203.0.113.6", fib=False, active=False)
    assert check(route=frr(hop(), alternate))["matched"]
    with pytest.raises(ConfigError):
        check(route=frr(hop(), hop(fib=False)))


def test_frr_and_linux_missing_or_extra_paths_are_reported_by_direction():
    missing = check(route=frr())
    assert missing["issues"] == ["frr-path-missing"]
    missing_route = check(route="{}")
    assert missing_route["issues"] == ["frr-path-missing"]
    linux_missing = check(routes="[]", route=frr(hop()))
    assert linux_missing["issues"] == [
        "missing-installed-route",
        "frr-unexpected-path",
    ]


@pytest.mark.parametrize(
    "route",
    [
        "[]",
        json.dumps({PREFIX: []}),
        frr(hop(), hop()),
        frr(hop(active=False)),
        frr(hop(fib="yes")),
        frr({**hop(), "afi": "ipv6"}),
        json.dumps({PREFIX: [{"prefix": "192.0.2.3/32"}]}),
        json.dumps({PREFIX: [{"prefix": PREFIX, "protocol": "static"}]}),
        json.dumps({"192.0.2.3/32": [{"prefix": "192.0.2.3/32"}]}),
        json.dumps({PREFIX: [{"prefix": PREFIX, "vrfId": 1}]}),
    ],
)
def test_malformed_or_ambiguous_frr_route_fails_closed(route):
    with pytest.raises(ConfigError):
        check(route=route)


@pytest.mark.parametrize(
    "prefix,routes,route",
    [(None, "[]", frr()), (PREFIX, None, frr())],
)
def test_frr_rib_requires_prefix_and_linux_rib_together(prefix, routes, route):
    with pytest.raises(ConfigError):
        e.check(
            CFG,
            CFG,
            NEIGHBORS,
            ["Ethernet0=203.0.113.2"],
            prefix=prefix,
            routes=routes,
            frr_route=route,
        )


def test_cli_requires_both_linux_rib_inputs_with_frr_route(monkeypatch, capsys, tmp_path):
    route_file = tmp_path / "frr.json"
    route_file.write_text(frr(hop()))
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "check-sonic-frr-eigrp",
            str(LAB / "red-frr.cfg"),
            "--running",
            str(LAB / "red-frr.cfg"),
            "--neighbors",
            str(tmp_path / "neighbors.txt"),
            "--expect-neighbor",
            "Ethernet0=203.0.113.2",
            "--frr-route",
            str(route_file),
        ],
    )
    with pytest.raises(SystemExit) as result:
        main()
    assert result.value.code == 2
    assert "--frr-route requires both --prefix and --routes" in capsys.readouterr().err


def test_cli_reads_frr_route_and_compares_it_with_linux(monkeypatch, capsys, tmp_path):
    inputs = {
        "running": CFG,
        "neighbors": NEIGHBORS,
        "routes": json.dumps([{"dst": "192.0.2.2", "protocol": "eigrp", **LINUX_PATH}]),
        "frr": frr(hop()),
    }
    files = {}
    for name, content in inputs.items():
        files[name] = tmp_path / name
        files[name].write_text(content)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "check-sonic-frr-eigrp",
            str(LAB / "red-frr.cfg"),
            "--running",
            str(files["running"]),
            "--neighbors",
            str(files["neighbors"]),
            "--expect-neighbor",
            "Ethernet0=203.0.113.2",
            "--prefix",
            PREFIX,
            "--routes",
            str(files["routes"]),
            "--frr-route",
            str(files["frr"]),
        ],
    )
    main()
    report = json.loads(capsys.readouterr().out)
    assert report["matched"] and report["frr_installed_paths"] == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"flags": True},
        {"flags": 2},
        {"flags": 7},
        {"flags": 0, "fib": False, "active": False},
        {"flags": 2, "active": False},
    ],
)
def test_flags_need_consistent_booleans_and_sparse_rows_need_counts(changes):
    path = {**hop(), **changes}
    if path["flags"] == 0:
        del path["active"]
    with pytest.raises(ConfigError):
        check(route=frr(path))


@pytest.mark.parametrize("field", ["fib", "active"])
def test_flags_cannot_supply_missing_positive_state(field):
    path = {**hop(), "flags": 3}
    del path[field]
    row = json.loads(frr(path))
    row[PREFIX][0].update(
        internalNextHopNum=1,
        internalNextHopActiveNum=1,
        internalNextHopFibInstalledNum=1,
    )
    with pytest.raises(ConfigError):
        check(route=json.dumps(row))


@pytest.mark.parametrize(
    "field", ["internalNextHopNum", "internalNextHopActiveNum", "internalNextHopFibInstalledNum"]
)
def test_omitted_false_flag_requires_all_counters(field):
    candidate = {"interfaceName": "Ethernet4", "ip": "203.0.113.6", "flags": 0}
    table = json.loads(frr(hop(), candidate))
    row = table[PREFIX][0]
    row.update(internalNextHopNum=2, internalNextHopActiveNum=1, internalNextHopFibInstalledNum=1)
    assert check(route=json.dumps(table))["matched"]
    del row[field]
    with pytest.raises(ConfigError):
        check(route=json.dumps(table))


def test_directly_connected_path_cannot_claim_a_gateway():
    route = frr({**hop(), "directlyConnected": True})
    with pytest.raises(ConfigError):
        check(route=route)


def test_linux_device_only_route_is_not_a_complete_peer():
    route = {
        "dst": "192.0.2.2",
        "protocol": "eigrp",
        "flags": [],
        "nexthops": [LINUX_PATH, {"dev": "Ethernet4", "flags": []}],
    }
    with pytest.raises(ConfigError):
        check(routes=json.dumps([route]))
