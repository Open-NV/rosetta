"""Verify prefix decisions against both sides of prior live BGP exchanges."""

import hashlib
import json
import shlex
import sys
from pathlib import Path

import pytest

from lab.vyos.filter_review.preflight import verify
from opennv_rosetta import ConfigError, cli, parse, translate
from opennv_rosetta.bgp_filter_check import check_filters
from opennv_rosetta.openconfig import from_openconfig, to_openconfig
from opennv_rosetta.openconfig_policy import ROOT as POLICY
from opennv_rosetta.references import check_references
from opennv_rosetta.vyos_paths import require_valid

BASE = Path(__file__).resolve().parents[2]
EXAMPLES = BASE / "examples"
EOS = BASE / "fixtures/captures/eos"
CANDIDATE = BASE / "lab/vyos/filter_review/candidate.set"
NATIVE = CANDIDATE.read_text()
V4 = json.loads((EXAMPLES / "bgp-routes-ipv4.json").read_text())
V6 = json.loads((EXAMPLES / "bgp-routes-ipv6.json").read_text())


def checked(target, text, cases):
    result = check_filters(target, parse(target, text), cases)
    assert result["passed"]
    return result["routes"]


@pytest.mark.parametrize(
    "target", ["ios", "iosxe", "iosxe_sdwan", "nxos", "eos", "vyos", "iosxr", "sonic"]
)
def test_import_export_and_range_limits_across_all_profiles(target):
    data = to_openconfig(parse("vyos", NATIVE), platform="vyos")
    config = translate(target, from_openconfig(data, platform=target))
    rows = checked(target, config, V4 + V6)
    assert len(rows) == 24
    assert [row["statement"] for row in rows] == [
        "20",
        "10",
        "10",
        None,
        None,
        "20",
        None,
        "10",
        "10",
        None,
        None,
        None,
    ] * 2


def test_ipv4_matches_observed_eos_import_and_partner_export():
    directory = EOS / "openconfig-filters"
    evidence = json.loads((directory / "exchange.json").read_text())
    checks = evidence["checks"]
    assert checks["inbound_allowed_selected_via_peer"] and checks["inbound_denied_absent"]
    assert checks["both_export_candidates_selected_locally"]
    assert checks["outbound_denied_absent"]
    choices = checked("eos", (directory / "observed.cfg").read_text(), V4)
    for case, result in zip(V4[:4], choices[:4], strict=True):
        label = "accepted" if result["actual"] == "permit" else "denied"
        side = "inbound" if case["direction"] == "import" else "outbound"
        assert case["prefix"] == evidence["synthetic_policy"][label + "_" + side]
        if side == "outbound":
            assert (case["prefix"] in checks["outbound_exact_set"]) == (label == "accepted")


@pytest.mark.parametrize("boot", ["before", "restored"])
def test_ipv6_matches_eos_and_partner_after_each_boot(boot):
    directory = EOS / "ipv6-filter-restart/trial-4"
    evidence = json.loads((directory / boot / "readback.json").read_text())
    choices = checked("eos", (directory / boot / "running.cfg").read_text(), V6)
    table = evidence["observed_bgp_table"]["initial"]
    for case, result in zip(V6[:4], choices[:4], strict=True):
        prefix = case["prefix"]
        assert case["neighbor"] == evidence["peer_endpoint"]
        if case["direction"] == "import":
            assert prefix in evidence["checks"]["peer_mp_reach_announced"]
            seen = table[prefix]["via_pinned_peer"] and table[prefix]["selected"]
        else:
            assert table[prefix]["selected"]
            seen = prefix in evidence["checks"]["eos_mp_reach_exact_ever_announced"]
        assert seen == (result["actual"] == "permit")


def test_final_unconditional_rule_and_order_change():
    text = NATIVE + "set policy route-map FROM-PARTNER rule 30 action permit\n"
    cases = [V4[1], V4[4]]
    result = check_filters("vyos", parse("vyos", text), cases)
    assert not result["passed"]
    assert [row["statement"] for row in result["routes"]] == ["10", "30"]
    moved = NATIVE.replace("FROM-PARTNER rule 10", "FROM-PARTNER rule 25")
    result = check_filters("vyos", parse("vyos", moved), cases)
    assert not result["passed"]
    assert result["routes"][0] == {
        "case": 1,
        "expected": "deny",
        "actual": "permit",
        "statement": "20",
    }


def test_ipv4_neighbor_scope():
    original = (EXAMPLES / "iosxe-bgp-filters.cfg").read_text()
    start, scope = original.split(" address-family ipv4\n")
    attachment = [line.strip() for line in scope.splitlines() if "route-map" in line]
    session = start + "".join(f" {line}\n" for line in attachment) + "!\n"
    assert checked("iosxe", session, V4) == checked("iosxe", original, V4)


@pytest.mark.parametrize(
    "field,value",
    [
        ("neighbor", "192.0.2.1"),
        ("direction", "in"),
        ("prefix", "203.0.113.1/25"),
        ("prefix", "203.0.113.128"),
        ("prefix", "2001:db8::/64"),
        ("expect", "yes"),
        ("expect", []),
        ("direction", None),
        ("extra", "permit"),
    ],
)
def test_invalid_instructions_or_missing_family_never_return_a_partial_result(field, value):
    with pytest.raises(ConfigError):
        check_filters("vyos", parse("vyos", NATIVE), [V4[0], {**V4[1], field: value}])


def test_no_filters_or_empty_case_file_is_not_a_pass():
    with pytest.raises(ConfigError):
        checked("iosxe", (EXAMPLES / "iosxe-bgp-peer.cfg").read_text(), V4)
    for cases in (None, [], [V4[0]] * 2, [V4[0]] * 4097):
        with pytest.raises(ConfigError):
            check_filters("vyos", parse("vyos", NATIVE), cases)


def test_cli_returns_a_decision_error_separately_from_a_file_error(tmp_path, monkeypatch, capsys):
    file = tmp_path / "routes.json"
    monkeypatch.setattr(
        sys, "argv", ["rosetta", "check-bgp-filters", "vyos", str(CANDIDATE), "--routes", str(file)]
    )
    file.write_text(json.dumps(V4))
    cli.main()
    assert json.loads(capsys.readouterr().out)["passed"]
    file.write_text(json.dumps([{**V4[1], "expect": "permit"}]))
    with pytest.raises(SystemExit) as changed:
        cli.main()
    assert changed.value.code == 1
    report = json.loads(capsys.readouterr().out)
    assert not report["passed"] and report["routes"][0]["statement"] == "10"
    for raw in [
        '[{"neighbor":"private","neighbor":"duplicate"}]',
        '["private"]',
        "private" * 150000,
    ]:
        file.write_text(raw)
        with pytest.raises(SystemExit) as bad:
            cli.main()
        assert bad.value.code == 2
        captured = capsys.readouterr()
        assert not captured.out and "private" not in captured.err


def test_origination_is_counted_only_and_remains_in_the_callers_model():
    model = parse("eos", (EOS / "openconfig-filters/observed.cfg").read_text())
    original = json.dumps(model)
    result = check_filters("eos", model, V4)
    assert result["network-statements-not-evaluated"] == 2
    assert result["passed"] and json.dumps(model) == original
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="eos")


def test_all_returned_vyos_commands_and_decisions_match_the_translation():
    verify()
    folder = BASE / "fixtures/captures/vyos/openconfig-filters"
    meta = json.loads((folder / "provenance.json").read_text())
    raw = (folder / "observations.json").read_bytes()
    assert meta["artifacts"] == {"observations.json": hashlib.sha256(raw).hexdigest()}
    assert meta["resources"]["network"] == "none"
    assert meta["resources"]["read_only_root"] and meta["resources"]["cpus"] == 1
    assert meta["iso_sha256"] in (BASE / "lab/vyos/commit_review/boot.sh").read_text()
    report = json.loads(raw)
    assert report["plan"] == "filter_review"
    assert report["baseline"] == {"selected": [], "unknown": 0}
    assert report["candidate_sha256"] == hashlib.sha256(CANDIDATE.read_bytes()).hexdigest()
    assert list(report["phases"]) == ["ipv4", "ipv6"]
    for name, count, extra, cases in (("ipv4", 20, 20, V4), ("ipv6", 38, 18, V4 + V6)):
        stage = report["phases"][name]
        assert stage["set"] == ["prompt"] * extra and stage["commit"] == "prompt"
        required = NATIVE.splitlines()[:count]
        expected = {tuple(shlex.split(line)) for line in required}
        original = to_openconfig(parse("vyos", "\n".join(required) + "\n"), platform="vyos")
        for read in ("immediate", "repeat"):
            assert stage[read]["unknown"] == 0
            lines = stage[read]["selected"]
            assert len(lines) == count
            assert {tuple(shlex.split(line)) for line in lines} == expected
            actual = "\n".join(lines) + "\n"
            require_valid(actual)
            returned = parse("vyos", actual)
            assert not check_references(returned)
            observed = to_openconfig(returned, platform="vyos")
            # VyOS displays named definitions in its own order. Match groups
            # by name, preserving the exact sequence of rules within each.
            for data in (original, observed):
                policy = data[POLICY]
                policy["defined-sets"]["prefix-sets"]["prefix-set"].sort(
                    key=lambda item: item["name"]
                )
                policy["policy-definitions"]["policy-definition"].sort(
                    key=lambda item: item["name"]
                )
            assert observed == original
            assert check_filters("vyos", returned, cases)["passed"]
            assert (
                to_openconfig(
                    parse("iosxe", translate("iosxe", from_openconfig(observed, platform="iosxe"))),
                    platform="iosxe",
                )
                == observed
            )
