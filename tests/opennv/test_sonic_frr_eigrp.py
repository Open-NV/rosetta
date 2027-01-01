"""Cisco / FRR portability, independent YANG examples and private neighbor checks."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta import sonic_frr_eigrp as e
from opennv_rosetta.cli import main
from tools.replay_snippets import replay, select

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab/sonic/split/eigrp"
CASES = json.loads((ROOT / "fixtures/supplements/sonic-frr-eigrp.json").read_bytes())
INDEX = {case["id"].removeprefix("sonic-frr-eigrp-"): case["native"] for case in CASES}
RED = (LAB / "red-frr.cfg").read_text()
IOS = (LAB / "red-ios.cfg").read_text()
HEADER = """
EIGRP neighbors for AS(100)

H   Address           Interface            Hold   Uptime   SRTT   RTO   Q     Seq
                                           (sec)           (ms)        Cnt    Num
"""
ONE = "0   203.0.113.2       Ethernet0            11     0        0      2    0      2\n"
TWO = "0   203.0.113.6       Ethernet4            13     0        0      2    0      3\n"
WANTED = ["Ethernet0=203.0.113.2"]


@pytest.mark.parametrize("row", CASES, ids=lambda r: r["id"])
def test_saved_model_and_rendered_source(row):
    assert row["assumption"] and row["source"].startswith("https://")
    assert e.parse(row["native"].replace("\n", "\r\n")) == row["expected"]
    assert e.render(row["expected"]) == row["native"]
    assert e.parse(row["native"].replace("\n!\n", "\nexit\n!\n")) == row["expected"]


@pytest.mark.parametrize("source,profile", [("red", "ios"), ("blue", "iosxe")])
def test_original_cisco_to_both_lab_files_and_back(source, profile):
    native = (LAB / f"{source}-{profile}.cfg").read_text()
    actual = (LAB / f"{source}-frr.cfg").read_text()
    assert e.to_frr(profile, native) == actual == INDEX["lab-" + source]
    assert e.from_frr(profile, actual) == native
    for other in ("ios", "iosxe"):
        assert e.to_frr(other, e.from_frr(other, actual)) == actual


@pytest.mark.parametrize(
    "line",
    [
        "passive-interface default",
        "no passive-interface default",
        "passive-interface GigabitEthernet1",
        "no passive-interface GigabitEthernet2",
        "eigrp stub",
        "maximum-paths 2",
        "variance 2",
        "network 203.0.113.0 0.0.0.7",
        "network 10.0.0.0",
        "network 192.0.2.0 0.0.5.255",
        "network 0.0.0.0 255.255.255.255",
        "network 10.0.0.1 0.0.0.3",
    ],
)
def test_never_silently_drop_cisco_settings_or_widen_an_interface_selector(line):
    with pytest.raises(ConfigError):
        e.to_frr("ios", IOS.replace(" no auto-summary", " " + line + "\n no auto-summary"))


@pytest.mark.parametrize(
    "original",
    [
        IOS.replace(" no auto-summary\n", ""),
        IOS.replace("no auto-summary", "auto-summary"),
        IOS + "hostname OTHER\n",
        IOS + IOS.replace("eigrp 100", "eigrp 101"),
        IOS.replace("router eigrp 100", "router eigrp BLUE"),
    ],
)
def test_unqualified_cisco_conversion(original):
    with pytest.raises(ConfigError):
        e.to_frr("iosxe", original)


@pytest.mark.parametrize(
    "name",
    [
        "blue-vrf",
        "default-red",
        "named-blue",
        "combined-options",
        "redistribute-static-metric",
        "filter-export",
        "timers",
    ],
)
def test_frr_only_settings_refuse_cross_conversion(name):
    with pytest.raises(ConfigError):
        e.from_frr("iosxe", INDEX[name])


@pytest.mark.parametrize(
    "native",
    [
        "router eigrp 0",
        "router eigrp 65536",
        "router eigrp 0100",
        "router eigrp 100 vrf default",
        "router eigrp 100 vrf bad/vrf",
        "router eigrp 100\n variance 129",
        "router eigrp 100\n maximum-paths 0",
        "router eigrp 100\n network Ethernet0",
        "router eigrp 100\n network 10.0.0.4/8",
        "router eigrp 100\n network 2001:db8::/32",
        "router eigrp 100\n network 192.0.2.0/255.255.255.0",
        "router eigrp 100\n network 10.0.0.0/33",
        "router eigrp 100\n network 10.0.0.0/8\n network 10.0.0.0/8",
        "router eigrp 100\n passive-interface Ethernet0\n no passive-interface Ethernet0",
        "router eigrp 100\n passive-interface Ethernet0.4095",
        "router eigrp 100\n eigrp router-id 0.0.0.0",
        "router eigrp 100\n eigrp router-id 224.0.0.9",
        "router eigrp 100\n eigrp router-id 1.1.1.1\n eigrp router-id 1.1.1.1",
        "router eigrp 100\n redistribute static metric 1 0 255 1",
        "router eigrp 100\n redistribute static metric 0 0 255 1 1500",
        "router eigrp 100\n redistribute bgp metric 1 0 256 1 1500",
        "router eigrp 100\n redistribute bgp metric 1 0 255 0 1500",
        "router eigrp 100\n redistribute ospf metric 1 0 255 1 65536",
        RED + "router eigrp 200\n",
        RED + "interface Ethernet0\n!\n",
        RED + "interface Ethernet0\n ip hello-interval eigrp 100 5\n",
        RED + "interface Ethernet0\n ip summary-address eigrp 101 10.0.0.0/8\n",
        INDEX["timers"].replace("router eigrp 100", "router eigrp 100 vrf BLUE"),
        RED + "!\ndo show run\n",
        RED + " exit\n",
        RED + "router eigrp 100\x00",
        RED * 1001,
    ],
)
def test_malformed_input_never_downgraded_to_a_partial_parse(native):
    with pytest.raises(ConfigError):
        e.parse(native)


@pytest.mark.parametrize(
    "key,val",
    [
        ("variance", True),
        ("passive-default", 1),
        ("network", []),
        ("network", ["10.0.0.7/24"]),
        ("maximum-paths", "3"),
        ("autonomous-system", 0),
        ("passive-interface", [{"name": "Ethernet0"}]),
        ("interface", [{"name": "Ethernet0", "hold-time": 0}]),
        ("extra", 1),
    ],
)
def test_mutated_structured_data_fails_closed(key, val):
    data = e.parse(RED)
    data[e.ROOT][key] = val
    with pytest.raises(ConfigError):
        e.render(data)


def test_neighbor_visibility_blocks_hidden_peer_and_missing_exception():
    assert e.check(RED, RED, HEADER + ONE, WANTED)["matched"]
    missed = e.check(RED, RED, HEADER, WANTED)
    assert missed["issues"] == ["expected-neighbor-missing"]
    for stem in ("named-red", "default-red"):
        intent = INDEX[stem]
        result = e.check(intent, intent, HEADER + ONE + TWO, WANTED)
        assert not result["matched"]
        assert result["issues"] == ["unexpected-neighbor", "neighbor-on-passive-interface"]
        assert result["deployment_blocked"]
    assert e.check(INDEX["default-red"], RED, HEADER + ONE, WANTED)["issues"] == [
        "running-config-differs"
    ]


@pytest.mark.parametrize(
    "table",
    [
        "",
        HEADER.replace("100", "101"),
        HEADER + ONE + ONE,
        HEADER + "% failure",
        HEADER + ONE.replace("11 ", "0 "),
        HEADER + TWO.replace("113.6", "113.999"),
    ],
)
def test_incomplete_or_malformed_observations_fail_closed(table):
    with pytest.raises(ConfigError):
        e.check(RED, RED, table, WANTED)


def test_cli_neighbors_does_not_disclose_addresses(monkeypatch, capsys, tmp_path):
    path = tmp_path / "observed.txt"
    path.write_text(HEADER + ONE + TWO)
    cfg = LAB / "red-frr.cfg"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "check-sonic-frr-eigrp",
            str(cfg),
            "--running",
            str(cfg),
            "--neighbors",
            str(path),
            "--expect-neighbor",
            WANTED[0],
        ],
    )
    with pytest.raises(SystemExit) as result:
        main()
    assert result.value.code == 1
    captured = capsys.readouterr()
    assert "203.0.113." not in captured.out + captured.err and "Ethernet" not in captured.out
    assert json.loads(captured.out)["issues"] == ["unexpected-neighbor"]


def test_fast_replay_selects_all_frr_cases_independently():
    cases = select(ROOT, ["EIGRP"], [], ["sonic"])
    assert len(cases) == len(CASES) == len(INDEX)
    assert all(c["collection"] == "FRR" and not replay(c) for c in cases)
    cases[0]["expected"] = {}
    assert replay(cases[0]) == ["typed-model"]


ROUTE = {"dst": "192.0.2.2", "protocol": "eigrp", "metric": 20, "flags": []}
HOPS = [
    {"gateway": "203.0.113.2", "dev": "Ethernet0", "weight": 1, "flags": []},
    {"gateway": "203.0.113.6", "dev": "Ethernet4", "weight": 1, "flags": []},
]


def test_a_route_may_outlive_its_neighbor_even_when_the_configuration_matches():
    def check(data):
        return e.check(
            RED, RED, HEADER + ONE, WANTED, prefix="192.0.2.2/32", routes=json.dumps(data)
        )

    valid = check([{**ROUTE, **HOPS[0]}])
    assert valid["matched"] and valid["installed_paths"] == 1 and valid["deployment_blocked"]
    assert check([])["issues"] == ["missing-installed-route"]
    stale = check([{**ROUTE, "nexthops": HOPS}])
    assert stale["installed_paths"] == 2 and stale["observed_neighbors"] == 1
    assert stale["issues"] == ["path-without-neighbor", "unexpected-installed-path"]
    assert not stale["matched"]


@pytest.mark.parametrize(
    "data",
    [
        [{}],
        [{**ROUTE, "nexthops": []}],
        [{**ROUTE, "nexthops": [HOPS[0], HOPS[0]]}],
        [{**ROUTE, **HOPS[0], "flags": ["linkdown"]}],
        [{**ROUTE, **HOPS[0], "dst": "192.0.2.1"}],
        [{**ROUTE, **HOPS[0], "protocol": "static"}],
        [{**ROUTE, **HOPS[0], "nexthops": HOPS}],
        [ROUTE, ROUTE],
        {"routes": []},
    ],
)
def test_incomplete_or_wrong_route_evidence_fails_closed(data):
    with pytest.raises(ConfigError):
        e.check(RED, RED, HEADER + ONE, WANTED, prefix="192.0.2.2/32", routes=json.dumps(data))


@pytest.mark.parametrize(
    "pair", [(None, "[]"), ("192.0.2.2/32", None), ("192.0.2.2/32", "[{invalid]")]
)
def test_selected_destination_requires_a_matching_route_file(pair):
    with pytest.raises(ConfigError):
        e.check(RED, RED, HEADER + ONE, WANTED, prefix=pair[0], routes=pair[1])


def test_syntax_dry_run_preserves_both_expected_rejections():
    from copy import deepcopy

    from lab.sonic.split.eigrp import syntax

    report = json.loads((ROOT / "fixtures/captures/sonic/split/eigrp/syntax.json").read_bytes())
    assert syntax.check(report) == []
    assert len(report) == len(CASES) + 2
    for case in (CASES[0]["id"], next(iter(syntax.NEGATIVE))):
        bad = deepcopy(report)
        bad[case]["clean"] = not bad[case]["clean"]
        assert syntax.check(bad) == [case]


def test_classic_variation_reordering_preserves_network_width():
    reordered = IOS.replace(" no auto-summary\n", "").replace(
        " eigrp router-id", " no auto-summary\n eigrp router-id"
    )
    assert e.to_frr("ios", reordered) == RED
    with pytest.raises(ConfigError):
        e.to_frr("iosxe_sdwan", reordered)
    with pytest.raises(ConfigError):
        e.from_frr("nxos", RED)


def test_recorded_neighbor_and_path_decisions_on_both_ends():
    import hashlib

    from lab.sonic.split.eigrp import run

    folder = ROOT / "fixtures/captures/sonic/split/eigrp"
    meta = json.loads((folder / "provenance.json").read_bytes())
    assert len(meta["attempts"]) == 6
    assert [r["exit_status"] for r in meta["attempts"]] == [0, 2, 2, 2, 2, 1]
    for item in meta["attempts"]:
        assert item["removed"] is True
        payload = (folder / item["file"]).read_bytes()
        assert hashlib.sha256(payload).hexdigest() == meta["artifact_sha256"][item["file"]]
        if item["exit_status"] == 2:
            assert json.loads(payload)["phase"] != "complete"
    result = json.loads((folder / "run-5.json").read_bytes())
    assert run.issues(result) == meta["attempts"][-1]["findings"]
    assert run.arguments()[-2:] == [INDEX["lab-red"], INDEX["lab-blue"]]
    for side, n in (("red", 1), ("blue", 2)):
        assert result["interactive_default"][side] == "validation-rejected"
        assert result["file_default"][side] == {"exit": 0, "outcome": "validation-rejected"}
        assert result["passive_before_network"][side] == "validation-rejected"
        for stage, case, issues in [
            ("restricted", "lab", []),
            ("default", "default", ["running-config-differs"]),
            (
                "explicit",
                "named",
                [
                    "unexpected-neighbor",
                    "unexpected-installed-path",
                    "neighbor-on-passive-interface",
                ],
            ),
            ("restored", "lab", ["path-without-neighbor", "unexpected-installed-path"]),
        ]:
            sample = result["observations"][stage][side]
            assert sample["repeated"] is True and sample["replies"] == 3
            assert result["observations"][stage]["settled_ms"] >= 18000
            assert sample["config"] == INDEX[f"{'named' if stage == 'explicit' else 'lab'}-{side}"]
            # Reconstruct only the selected values. Counters and weights below
            # are synthetic placeholders, not preserved terminal output.
            table = HEADER + "".join(
                f"0 {ip} {port} 10 0 0 2 0 3\n" for port, ip in sample["neighbors"].items()
            )
            path = [
                {"dev": port, "gateway": ip, "flags": []}
                for port, ip in sample["installed_paths"].items()
            ]
            dest = f"192.0.2.{3 - n}"
            route = {**ROUTE, "dst": dest, **(path[0] if len(path) == 1 else {"nexthops": path})}
            check = e.check(
                INDEX[f"{case}-{side}"],
                sample["config"],
                table,
                [f"Ethernet0=203.0.113.{3 - n}"],
                prefix=dest + "/32",
                routes=json.dumps([route]),
            )
            assert check["issues"] == issues
            assert check["matched"] == (stage == "restricted")


def test_route_projection_does_not_count_a_noninstalled_next_hop():
    from lab.sonic.split.eigrp.guest import active_paths

    route = {
        "protocol": "eigrp",
        "prefix": "192.0.2.2/32",
        "distance": 90,
        "table": 254,
        "vrfName": "default",
        "selected": True,
        "destSelected": True,
        "installed": True,
        "nexthops": [
            {"fib": i == 0, "active": True, "ip": hop["gateway"], "interfaceName": hop["dev"]}
            for i, hop in enumerate(HOPS)
        ],
    }
    installed = [{**ROUTE, **HOPS[0]}]
    assert active_paths({"192.0.2.2/32": [route]}, installed, 2) == {"Ethernet0": "203.0.113.2"}
    with pytest.raises(ValueError):
        active_paths({"192.0.2.2/32": [route]}, [{**ROUTE, "nexthops": HOPS}], 2)
