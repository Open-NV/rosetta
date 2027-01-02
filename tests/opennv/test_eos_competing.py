"""Replay the competing eBGP run, including both attachments, exit ports and host counts."""

import hashlib
import json
import sys
from pathlib import Path

import pytest

from lab.eos.campaign.run import CampaignError
from lab.eos.peer.openconfig_session import select_policy
from lab.eos.policy import competing as lab
from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.bgp_filter_check import check_filters
from opennv_rosetta.cli import main
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

ROOT = Path(__file__).resolve().parents[2]
SAVED = ROOT / "fixtures/captures/eos/policy-competing"
CASES = ROOT / "examples/bgp-routes-failover.json"
BACKUP = SAVED / "trial-1/backup-bgp.json"


def cases():
    return json.loads(CASES.read_text())


@pytest.mark.parametrize("profile", ["ios", "iosxe", "eos"])
def test_read_the_same_six_route_decisions_on_either_side_of_conversion(profile):
    document, rendered = lab.candidate()
    model = from_openconfig(document, platform=profile)
    native = translate(profile, model)
    assert native == (rendered if profile == "eos" else lab.SOURCE.read_text())
    actual = parse(profile, native)
    assert to_openconfig(actual, platform=profile) == document
    report = check_filters(profile, actual, cases())
    assert report["passed"]
    assert [row.get("local-preference") for row in report["routes"]] == [
        200,
        None,
        None,
        120,
        None,
        None,
    ]


def test_permit_still_matches_when_local_preference_is_reversed_but_cli_fails(
    tmp_path, monkeypatch, capsys
):
    wrong = (
        lab.SOURCE.read_text()
        .replace("200\n", "TEMP\n")
        .replace("120\n", "200\n")
        .replace("TEMP\n", "120\n")
    )
    path = tmp_path / "reversed.cfg"
    path.write_text(wrong)
    monkeypatch.setattr(
        sys, "argv", ["rosetta", "check-bgp-filters", "iosxe", str(path), "--routes", str(CASES)]
    )
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 1
    report = json.loads(capsys.readouterr().out)
    assert not report["passed"]
    assert all(row["actual"] == row["expected"] for row in report["routes"])
    assert report["routes"][0]["local-preference"] == 120
    assert report["routes"][0]["expected-local-preference"] == 200


@pytest.mark.parametrize("value", [None, False, -1, 2**32, "120", 1.5])
def test_invalid_preference_expectations_are_rejected(value):
    case = cases()[0]
    case["expect-local-preference"] = value
    with pytest.raises(ConfigError):
        check_filters("iosxe", parse("iosxe", lab.SOURCE.read_text()), [case])


@pytest.mark.parametrize("index", [1, 2])
def test_denied_or_export_cases_do_not_define_a_local_preference(index):
    case = cases()[index]
    case["expect-local-preference"] = 200
    with pytest.raises(ConfigError):
        check_filters("eos", parse("eos", lab.TARGET.read_text()), [case])


def test_absent_preference_is_not_the_same_as_a_router_default():
    model = parse("eos", lab.TARGET.read_text().replace(" set local-preference 200\n", ""))
    case = cases()[0]
    case["expect-local-preference"] = 100
    report = check_filters("eos", model, [case])
    assert not report["passed"]
    assert report["routes"][0]["local-preference"] is None
    del case["expect-local-preference"]
    assert check_filters("eos", model, [case])["passed"]


@pytest.mark.parametrize("profile", ["ios", "iosxe", "eos"])
def test_ipv6_policy_retains_only_the_matched_statement_preference(profile):
    native = (
        lab.SOURCE.with_name("iosxe-bgp-ipv6-filters.cfg")
        .read_text()
        .replace(
            "match ipv6 address prefix-list PARTNER-V6\n",
            "match ipv6 address prefix-list PARTNER-V6\n set local-preference 200\n",
        )
    )
    doc = to_openconfig(parse("iosxe", native), platform="iosxe")
    model = from_openconfig(doc, platform=profile)
    actual = parse(profile, translate(profile, model))
    assert to_openconfig(actual, platform=profile) == doc
    allow = {
        "neighbor": "2001:db8:1::2",
        "direction": "import",
        "prefix": "2001:db8:110::/64",
        "expect": "permit",
        "expect-local-preference": 200,
    }
    deny = {
        "neighbor": "2001:db8:1::2",
        "direction": "import",
        "prefix": "2001:db8:111::/64",
        "expect": "deny",
    }
    report = check_filters(profile, actual, [allow, deny])
    assert report["passed"]
    assert "local-preference" not in report["routes"][1]


@pytest.mark.parametrize("trial", [1, 2])
def test_real_policy_and_run_receipts(trial):
    folder = SAVED / f"trial-{trial}"
    meta = json.loads((folder / "provenance.json").read_text())
    assert meta["trial"] == trial and meta["removed"] and meta["network"] == "none"
    assert meta["result"] == ("matched" if trial == 2 else "incomplete")
    for name, digest in meta["capture_sha256"].items():
        assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest
    doc, rendered = lab.candidate()
    observed = (folder / "observed.cfg").read_text()
    assert select_policy(observed, tuple(rendered.splitlines())) == observed
    assert check_filters("eos", parse("eos", observed), cases())["passed"]
    if trial == 1:
        assert not (folder / "exchange.json").exists()
        assert lab.project_bgp(BACKUP.read_text()) == lab.expected_paths({"backup"})
        return
    assert (folder / "openconfig.json").read_text() == lab.encode(doc)
    report = (folder / "exchange.json").read_text()
    assert report == lab.encode(lab.expected())
    stages = json.loads(report)
    assert [s["route"] and s["route"]["interface"] for s in stages] == [
        "Ethernet2",
        "Ethernet1",
        "Ethernet2",
        "Ethernet1",
        None,
    ]
    assert [s["received"]["primary"] for s in stages] == [0, 3, 0, 3, 0]
    assert [s["received"]["backup"] for s in stages] == [3, 0, 3, 0, 0]
    assert all(s["received"]["denied"] == 0 for s in stages)
    assert (
        stages[1]["paths"]
        == stages[3]["paths"]
        == [
            {
                "peer": "192.0.2.102",
                "local_preference": 200,
                "as_path": [64513, 64513],
                "best": True,
            },
            {"peer": "192.0.2.106", "local_preference": 120, "as_path": [64514], "best": False},
        ]
    )


@pytest.mark.parametrize(
    "field,value", [("stale", True), ("valid", False), ("suppressed", True), ("active", 1)]
)
def test_stale_or_malformed_route_cannot_establish_best_path(field, value):
    data = json.loads(BACKUP.read_text())
    path = data["vrfs"]["default"]["bgpRouteEntries"][lab.NETWORK]["bgpRoutePaths"][0]
    path["routeType"][field] = value
    with pytest.raises(CampaignError):
        lab.project_bgp(json.dumps(data))


def test_empty_requires_live_bgp_table_and_lan_route():
    data = json.loads(BACKUP.read_text())
    entries = data["vrfs"]["default"]["bgpRouteEntries"]
    entries[lab.DENIED] = entries.pop(lab.NETWORK)
    with pytest.raises(CampaignError):
        lab.project_bgp(json.dumps(data))
    entries.clear()
    assert lab.project_bgp(json.dumps(data)) == []
    data["vrfs"]["default"]["asn"] = "64515"
    with pytest.raises(CampaignError):
        lab.project_bgp(json.dumps(data))
    with pytest.raises(CampaignError):
        lab.route(json.dumps({"vrfs": {"default": {"routes": {}}}}))


def test_an_unexpected_peer_or_route_map_cannot_pass_the_readback():
    expected = tuple(lab.TARGET.read_text().splitlines())
    text = (SAVED / "trial-2/observed.cfg").read_text()
    for old, new in [("64514", "64513"), ("PRIMARY-IN in", "BACKUP-IN in"), ("200\n", "120\n")]:
        with pytest.raises((ConfigError, CampaignError)):
            select_policy(text.replace(old, new), expected)
