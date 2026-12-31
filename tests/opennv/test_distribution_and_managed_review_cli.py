"""Exercise the public, offline CLI and its selected profile boundary."""

import csv
import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import cli
from opennv_rosetta import managed_cnim_snooping as module
from opennv_rosetta import sonic_asternos_rip as asternos

ROOT = Path(__file__).resolve().parents[2]
SNOOPING = "fixtures/supplements/iosxe-sdwan-cnim-snooping.json"
RIP = "fixtures/distribution/sonic-asternos-rip.json"
SWITCH = json.loads((ROOT / SNOOPING).read_bytes())
ROUTER = json.loads((ROOT / RIP).read_bytes())
PROFILES = {"cnim-snooping": (), "asternos-rip": (asternos.PROFILE,)}


def run(action, path, monkeypatch, capsys):
    monkeypatch.setattr(
        sys, "argv", ["rosetta", action, str(path), *PROFILES[action.split("-", 1)[1]]]
    )
    cli.main()
    return capsys.readouterr().out


@pytest.mark.parametrize("case", ROUTER, ids=lambda row: row["id"])
def test_distribution_cli_uses_vendor_profile(tmp_path, monkeypatch, capsys, case):
    path = tmp_path / "example"
    path.write_text(case["native"], encoding="ascii")
    parsed = run("parse-asternos-rip", path, monkeypatch, capsys)
    assert json.loads(parsed) == asternos.parse(case["native"], asternos.PROFILE)
    path.write_text(parsed, encoding="ascii")
    rendered = run("translate-asternos-rip", path, monkeypatch, capsys)
    assert asternos.parse(rendered, asternos.PROFILE) == json.loads(parsed)


@pytest.mark.parametrize("case", SWITCH["cases"], ids=lambda row: row["id"])
def test_snooping_cli_keeps_manager_review_boundary(tmp_path, monkeypatch, capsys, case):
    path = tmp_path / "example"
    path.write_text(case["native"], encoding="ascii")
    if case["expected"] == "reject":
        with pytest.raises(SystemExit):
            run("parse-cnim-snooping", path, monkeypatch, capsys)
        assert not capsys.readouterr().out
        return
    assert case["expected"] == "accept"
    parsed = run("parse-cnim-snooping", path, monkeypatch, capsys)
    assert json.loads(parsed) == {module.ROOT: module.parse(case["native"])}
    path.write_text(parsed, encoding="ascii")
    rendered = run("translate-cnim-snooping", path, monkeypatch, capsys)
    assert module.parse(rendered) == json.loads(parsed)[module.ROOT]


@pytest.mark.parametrize(
    "input_bytes",
    [
        b"{}",
        b'{"name":"private-canary","name":"bad"}',
        b"\xff",
        b'{"a":' + b"[" * 1300 + b"]" * 1300 + b"}",
        b"X" * 65537,
    ],
)
@pytest.mark.parametrize("verb", ["parse", "translate"])
@pytest.mark.parametrize("name", PROFILES)
def test_cli_rejects_non_candidates_without_echoing_inputs(
    tmp_path, monkeypatch, capsys, input_bytes, verb, name
):
    path = tmp_path / "example"
    path.write_bytes(input_bytes)
    with pytest.raises(SystemExit) as exc:
        run(verb + "-" + name, path, monkeypatch, capsys)
    assert exc.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "private-canary" not in captured.err


def test_vendor_and_hardware_examples_do_not_promote_applicability():
    with (ROOT / "inventory/gaps.csv").open(encoding="utf-8") as stream:
        rows = {(row["platform"], row["feature"]): row for row in csv.DictReader(stream)}
    snooping = rows["iosxe_sdwan", "DHCP snooping"]
    rip = rows["sonic", "RIP and RIPng"]
    assert snooping["lab_plan"] == "?"
    # Only the direct packaged FRR trials qualify for a partial virtual path.
    assert rip["lab_plan"] == "P" and rip["primary_case"] == "missing"
    assert "local-control-plane" in rip["local_observations"]
    assert "native CONFIG_DB integration and persistence" in rip["open_checks"]
    assert SNOOPING in snooping["supplemental_files"].split()
    assert {case["id"] for case in ROUTER} <= set(rip["distribution_case_ids"].split())
    assert {
        "sonic-dlink-dqs5000-show-ipv4-protocol",
        "sonic-dlink-dqs5000-show-ipv6-protocol",
    } <= set(rip["operational_examples"].split())


def test_cnim_complete_vlan_range_replays_through_both_cli_boundaries(
    tmp_path, monkeypatch, capsys
):
    path = tmp_path / "switch"
    data = "ip dhcp snooping\n" + "".join(f"ip dhcp snooping vlan {n}\n" for n in range(1, 4095))
    path.write_bytes(data.replace("\n", "\r\n").encode("ascii"))
    converted = run("parse-cnim-snooping", path, monkeypatch, capsys)
    path.write_text(converted, encoding="ascii")
    assert run("translate-cnim-snooping", path, monkeypatch, capsys) == data
    with pytest.raises(module.CandidateError):
        module.parse(data + "ip dhcp snooping vlan 4094\n")
    with pytest.raises(module.CandidateError):
        module.parse(data + "ip dhcp snooping vlan 4095\n")


@pytest.mark.parametrize("version", [1, 2])
def test_rip_preserves_explicit_version_in_both_directions(version):
    text = f"router rip\n network ethernet 1\n version {version}\n"
    assert asternos.render(asternos.parse(text, asternos.PROFILE)) == text
