"""The isolated RIP lab must distinguish loss of a route from failed observation."""

import copy
import json
import subprocess

import pytest

from lab.eos.rip import invoke

ROUTES = {
    invoke.TRANSIT: {"routeType": "connected", "vias": [{"interface": "Ethernet1"}]},
    invoke.LOCAL: {"routeType": "connected", "vias": [{"interface": "Loopback101"}]},
    invoke.REMOTE: {
        "routeType": "RIP",
        "vias": [{"interface": "Ethernet1", "nexthopAddr": invoke.PEER}],
    },
}


PROJECTED = {
    invoke.TRANSIT: {"routeType": "connected", "interface": "Ethernet1"},
    invoke.LOCAL: {"routeType": "connected", "interface": "Loopback101"},
    invoke.REMOTE: {"routeType": "RIP", "interface": "Ethernet1", "nexthopAddr": invoke.PEER},
}


def test_only_the_expected_partner_and_connected_routes_are_exported():
    table = copy.deepcopy(ROUTES)
    table["0.0.0.0/0"] = {"unrelated": "EXCLUDED"}
    table[invoke.LOCAL]["extra"] = "EXCLUDED"
    table[invoke.REMOTE]["vias"][0]["extra"] = "EXCLUDED"
    assert invoke.project(table) == PROJECTED
    del table[invoke.REMOTE]
    assert invoke.project(table) == {k: v for k, v in PROJECTED.items() if k != invoke.REMOTE}


@pytest.mark.parametrize(
    "mutation",
    ["protocol", "next-hop", "interface", "multiple", "no-connected", "missing-vias", "empty"],
)
def test_reject_wrong_origin_path_and_incomplete_route_tables(mutation):
    table = copy.deepcopy(ROUTES)
    row = table[invoke.REMOTE]
    if mutation == "protocol":
        row["routeType"] = "static"
    elif mutation == "next-hop":
        row["vias"][0]["nexthopAddr"] = "192.0.2.99"
    elif mutation == "interface":
        row["vias"][0]["interface"] = "Management1"
    elif mutation == "multiple":
        row["vias"].append(row["vias"][0])
    elif mutation == "no-connected":
        del table[invoke.LOCAL]
    elif mutation == "missing-vias":
        del row["vias"]
    else:
        table.clear()
    with pytest.raises(invoke.peer.CheckError):
        invoke.project(table)


@pytest.mark.parametrize("response", ["", "{}", "not JSON", '{"vrfs":{"other":{"routes":{}}}}'])
def test_broken_route_query_cannot_pass_as_withdrawal(monkeypatch, response):
    def docker(*args, **kwargs):
        assert args[-1] == "show ip route | json"
        return subprocess.CompletedProcess(args, 0, stdout=response)

    monkeypatch.setattr(invoke.peer, "docker", docker)
    with pytest.raises(invoke.peer.CheckError):
        invoke.query("test")


def test_query_keeps_one_vrf(monkeypatch):
    def docker(*args, **kwargs):
        output = json.dumps({"vrfs": {"default": {"routes": ROUTES}, "OTHER": {"routes": {}}}})
        return subprocess.CompletedProcess(args, 0, stdout=output)

    monkeypatch.setattr(invoke.peer, "docker", docker)
    assert invoke.query("test") == PROJECTED


def test_live_reports_pin_the_exact_stages_and_configuration_digest():
    import hashlib
    from datetime import datetime
    from pathlib import Path

    from lab.eos.campaign.validate_report import validate_report
    from opennv_rosetta import ROOT, parse, translate

    root = Path(__file__).parents[2] / "fixtures/captures/eos/rip"
    times = []
    for trial in (1, 2, 3):
        source = root / f"trial-{trial}.json"
        assert validate_report(source) == [
            ("rip-peer-" + key, "passed", [], [], "roundtrip")
            for key in ("link", "local", "process")
        ]
        captured = json.loads(source.read_text())
        times.append(datetime.fromisoformat(captured["captured_utc"]))
        config = "\n!\n".join("\n".join(c["readback"]) for c in captured["cases"]) + "\n"
        model = parse("eos", config)
        assert parse("eos", translate("eos", model)) == model
        (process,) = model[ROOT]["rip"]["rip-process"]
        assert process["vrf"] == "default" and process["enabled"] is True
        assert {row["address"] for row in process["rip-network"]} == {invoke.LOCAL, invoke.TRANSIT}

    report = json.loads((root / "exchange.json").read_text())
    times.append(datetime.fromisoformat(report.pop("captured_utc")))
    assert all(a < b for a, b in zip(times, times[1:]))
    connected = {k: v for k, v in PROJECTED.items() if k != invoke.REMOTE}
    assert report == {
        "config_sha256": hashlib.sha256((root / "trial-3.json").read_bytes()).hexdigest(),
        "network_mode": "none",
        "peer_namespace": "rosetta-peer",
        "raw_cli_retained": False,
        "data_forwarding_asserted": False,
        "checks": {
            "before": connected,
            "learned": PROJECTED,
            "peer_received": "198.51.100.1/32",
            "before_withdrawal": PROJECTED,
            "withdrawn": connected,
        },
    }


@pytest.mark.parametrize("line", ["ERROR private-fixture", "EVENT wrong-stage", "raw console"])
def test_cannot_export_unverified_worker_output(line):
    class Reader:
        def line(self, timeout):
            return line

    with pytest.raises(invoke.peer.CheckError, match="^unexpected peer milestone$"):
        invoke.expect(Reader(), "withdrawal_sent", 5)
