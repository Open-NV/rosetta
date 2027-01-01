"""Check the recorded SONiC FRR link transitions and public file commands offline."""

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from lab.sonic import frr_lab
from lab.sonic.split.link import run
from opennv_rosetta import ConfigError
from opennv_rosetta import sonic_frr_routing as routing
from opennv_rosetta.cli import main
from opennv_rosetta.sonic_frr_link import check_link

ROOT = Path(__file__).parents[2]
RESULTS = ROOT / "fixtures/captures/sonic/split/link"
ORIGINAL = ROOT / "lab/sonic/split/interior"
LINK = ORIGINAL.parent / "link"


@pytest.mark.parametrize("protocol", run.PLANS)
def test_each_stage_preserves_both_views_and_matches_both_routes(protocol):
    report = json.loads((RESULTS / f"{protocol}.json").read_bytes())
    run.verify(report)
    changed = deepcopy(report)
    changed["results"][1]["scoped"]["blue"] = report["results"][0]["scoped"]["blue"]
    with pytest.raises(ValueError):
        run.verify(changed)
    for field, value in (("measurements", {}), ("carrier", ["red"]), ("stage", "unknown")):
        fake = deepcopy(report)
        fake["results"][0][field] = value
        with pytest.raises(ValueError):
            run.verify(fake)
    with pytest.raises(ValueError):
        run.verify({**report, "sha256": "0" * 64})
    with pytest.raises(ValueError):
        run.verify({**report, "results": report["results"][:-1]})


def test_syntax_and_traffic_evidence_are_independent():
    report = json.loads((RESULTS / "interfaces.json").read_bytes())
    run.verify_syntax(report)
    with pytest.raises(ValueError):
        run.verify_syntax({**report, "routing_daemons_started": True})
    report["results"]["ospf6-vlan100"]["exit"] = 2
    with pytest.raises(ValueError):
        run.verify_syntax(report)
    names = {frr_lab.container_name("opennv.rosetta.sonic.link." + p) for p in run.PLANS}
    assert len(names) == 2 and frr_lab.NAME not in names
    assert frr_lab.container_name("other") == frr_lab.NAME


@pytest.mark.parametrize("source", [ORIGINAL / "cases.json", ROOT / "lab/sonic/segment/cases.json"])
def test_replay_each_supported_and_rejected_profile(source):
    for case in json.loads(source.read_bytes()):
        if case["expect_syntax"]:
            model = routing.parse(case["native"])
            assert routing.parse(routing.render(model)) == model
        else:
            with pytest.raises(ConfigError):
                routing.parse(case["native"])


@pytest.mark.parametrize(
    "name",
    [
        "Vlan0",
        "Vlan4095",
        "Vlan0001",
        "PortChannel10000",
        "PortChannel1.100",
        "Eth0.0",
        "Eth0.4095",
        "Po1.099",
        "Po1",
        "eth0.1",
        "Eth.3",
        "Vlan1/1",
    ],
)
def test_invalid_ethernet_attachments_cannot_be_emitted(name):
    native = (ORIGINAL / "ospf6-blue.cfg").read_text()
    with pytest.raises(ConfigError):
        routing.parse(native.replace("Ethernet0", name))
    model = routing.parse(native)
    model[routing.ROOT]["ospf6-interface"][0]["name"] = name
    with pytest.raises(ConfigError):
        routing.render(model)


def test_cli_editing_an_ospf_timer_breaks_then_restores_the_pair(tmp_path, monkeypatch, capsys):
    def cli(*args, status=0):
        monkeypatch.setattr(sys, "argv", ["rosetta", *map(str, args)])
        if status:
            with pytest.raises(SystemExit) as exc:
                main()
            assert exc.value.code == status
        else:
            main()
        return capsys.readouterr().out

    red = ORIGINAL / "ospf6-red.cfg"
    model = json.loads(cli("parse-sonic-frr-routing", LINK / "ospf6-hello.cfg"))
    change = tmp_path / "blue.json"
    peer = tmp_path / "blue.cfg"
    for hello, status in ((3, 1), (2, 0)):
        model[routing.ROOT]["ospf6-interface"][0]["hello-interval"] = hello
        change.write_text(json.dumps(model))
        peer.write_text(cli("translate-sonic-frr-routing", change))
        actual = json.loads(
            cli(
                "check-sonic-frr-link",
                red,
                peer,
                "--protocol",
                "ospf6",
                "--interface",
                "Ethernet0",
                "--peer-interface",
                "Ethernet0",
                status=status,
            )
        )
        assert actual["issues"] == (["hello_interval_mismatch"] if status else [])
        assert actual["passed_offline_checks"] is (status == 0)


@pytest.mark.parametrize("invalid", [b"private-input", b"x" * 65537, b"\xff", b'{"a":1,"a":2}'])
def test_link_and_model_cli_errors_do_not_print_raw_files(invalid, tmp_path, monkeypatch, capsys):
    source = tmp_path / "private-name.cfg"
    source.write_bytes(invalid)
    for args in (
        ["parse-sonic-frr-routing", source],
        ["translate-sonic-frr-routing", source],
        [
            "check-sonic-frr-link",
            ORIGINAL / "isis-red.cfg",
            source,
            "--protocol",
            "isis",
            "--interface",
            "Ethernet0",
            "--peer-interface",
            "Ethernet0",
        ],
    ):
        monkeypatch.setattr(sys, "argv", ["rosetta", *map(str, args)])
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == 2
        result = capsys.readouterr()
        assert not result.out and "private-" not in result.err and "Cannot read" in result.err


def test_link_check_allows_distinct_tagged_port_names():
    left = (ORIGINAL / "isis-red.cfg").read_text().replace("Ethernet0", "Eth128.4094")
    right = (LINK / "isis-shorter-hello.cfg").read_text().replace("Ethernet0", "Po1000.2000")
    assert check_link("isis", left, "Eth128.4094", right, "Po1000.2000")["issues"] == []
