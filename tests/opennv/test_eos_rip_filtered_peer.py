"""Both import and export trials must discriminate between enabled paths."""

from copy import deepcopy

import pytest

from lab.eos.campaign.run import filter_readback, get_case_set
from lab.eos.rip import invoke
from opennv_rosetta import ROOT, check_device, parse, translate
from opennv_rosetta.references import check_references


def route(origin, port, **other):
    return {"routeType": origin, "vias": [{"interface": port, **other}]}


BASE = {
    "192.0.2.100/30": route("connected", "Ethernet1"),
    "198.51.100.1/32": route("connected", "Loopback101"),
    "198.51.100.2/32": route("connected", "Loopback102"),
}
REMOTE = route("RIP", "Ethernet1", nexthopAddr="192.0.2.102")
TRIALS = [
    ("a", "203.0.113.0/25", "203.0.113.128/25", "198.51.100.1/32"),
    ("d", "203.0.113.128/25", "203.0.113.0/25", "198.51.100.2/32"),
    ("b", "203.0.113.128/25", "203.0.113.0/25", "198.51.100.2/32"),
]


@pytest.mark.parametrize("mode,permit,deny,local", TRIALS)
def test_partner_plan_and_directions(mode, permit, deny, local):
    assert invoke.targets(mode) == (local, permit)
    _, cases, _ = get_case_set(f"eos-rip-partner-{mode}-v1")
    assert len(cases) == (8 if mode == "b" else 6)
    body = "\n".join(line for c in cases for line in c["expected"]) + "\n"
    for case in cases:
        assert filter_readback(body, case["expected"]) == (case["expected"], [])
    data = parse("eos", body)
    assert not check_references(data)
    assert parse("eos", translate("eos", data)) == data
    assert (
        "eos-rip-filter-precedence-and-match-review-required"
        in check_device("eos", body).candidate.issues
    )
    root = data[ROOT]
    process = root["rip"]["rip-process"][0]
    assert process["enabled"] is True
    assert {row["address"] for row in process["rip-network"]} == set(BASE)
    assert process["distribute-route-map-in"] == "EOS-RIP-G-IN"
    assert process["distribute-route-map-out"] == "EOS-RIP-G-OUT"
    assert ("rip-interface" in process) == (mode == "b")
    selected = process["rip-interface"][0] if mode == "b" else process
    if mode == "b":
        assert selected["name"] == "Ethernet1"
    filters = {f["name"]: f["rule"] for f in root["routing-policy"]["prefix-list"]}
    for direction, expected in (("in", permit), ("out", local)):
        name = selected["distribute-route-map-" + direction]
        assert filters[name] == [{"sequence": 10, "prefix": expected, "action": "permit"}]
        assert f"route-map {name} permit 10\n   match ip address prefix-list {name}\n" in body
    assert set(invoke.project(BASE, mode)) == set(BASE)
    assert set(invoke.project({**BASE, permit: REMOTE}, mode)) == set(BASE) | {permit}
    with pytest.raises(invoke.peer.CheckError):
        invoke.project({**BASE, permit: REMOTE, deny: REMOTE}, mode)


@pytest.mark.parametrize("mode,permit,deny,local", TRIALS)
@pytest.mark.parametrize(
    "mutation",
    [
        "extra",
        "summary",
        "wrong-interface",
        "wrong-origin",
        "wrong-hop",
        "missing-local",
        "multipath",
        "only-denied",
        "leak-after-withdrawal",
    ],
)
def test_incomplete_or_overbroad_partner_observations_fail(mode, permit, deny, local, mutation):
    table = deepcopy({**BASE, permit: REMOTE})
    if mutation == "extra":
        table["192.0.2.128/25"] = REMOTE
    elif mutation == "summary":
        table["203.0.113.0/24"] = REMOTE
    elif mutation == "wrong-interface":
        table[permit]["vias"][0]["interface"] = "Management1"
    elif mutation == "wrong-origin":
        table[permit]["routeType"] = "static"
    elif mutation == "wrong-hop":
        table[permit]["vias"][0]["nexthopAddr"] = "192.0.2.101"
    elif mutation == "missing-local":
        del table[local]
    elif mutation == "multipath":
        table[permit]["vias"].append({"interface": "Ethernet1"})
    else:
        del table[permit]
        table[deny] = REMOTE if mutation == "only-denied" else route("connected", "Ethernet1")
    with pytest.raises(invoke.peer.CheckError):
        invoke.project(table, mode)


def test_invalid_mode_never_opens_a_session():
    with pytest.raises(invoke.peer.CheckError):
        invoke.run(None, None, "unknown")


@pytest.mark.parametrize("mode,permit,deny,local", TRIALS[:2])
def test_published_config_and_peer_evidence_are_linked(tmp_path, mode, permit, deny, local):
    import json
    from pathlib import Path

    from lab.eos.rip.verify_filters import verify

    root = Path(__file__).parents[2] / "fixtures/captures/eos/rip-filters"
    config = root / f"partner-{mode}.json"
    exchange = root / f"exchange-{mode}.json"
    model = verify(config, exchange, mode)
    assert model[ROOT]["rip"]["profile"] == "eos"
    with pytest.raises(ValueError):
        verify(config, exchange, "a" if mode == "b" else "b")
    report = json.loads(exchange.read_text())
    assert report["checks"]["peer_received"] == local
    assert permit in report["checks"]["learned"]
    assert deny not in report["checks"]["learned"]
    assert set(report["checks"]["withdrawn"]) == set(BASE)
    for mutation in (
        "leak",
        "withdrawal",
        "digest",
        "min-ads",
        "extra",
        "wrong-peer",
        "worker",
        "time",
        "origin",
    ):
        altered = deepcopy(report)
        checks = altered["checks"]
        if mutation == "leak":
            checks["before_withdrawal"][deny] = checks["learned"][permit]
        elif mutation == "withdrawal":
            checks["withdrawn"][permit] = checks["learned"][permit]
        elif mutation == "digest":
            altered["config_sha256"] = "0" * 64
        elif mutation == "min-ads":
            altered["verified_export_minimum_updates"] = 1
        elif mutation == "extra":
            altered["unexpected"] = "unreviewed data"
        elif mutation == "worker":
            altered["worker_sha256"] = "1" * 64
        elif mutation == "time":
            altered["captured_utc"] = "2000-01-01T00:00:00+00:00"
        elif mutation == "origin":
            checks["learned"][permit]["routeType"] = "static"
        else:
            checks["learned"][permit]["nexthopAddr"] = "192.0.2.101"
        fake = tmp_path / "edited.json"
        fake.write_text(json.dumps(altered))
        with pytest.raises(ValueError):
            verify(config, fake, mode)
