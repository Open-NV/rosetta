"""Recheck the translation, routing policy scopes and sanitized cEOS peer observations offline."""

import hashlib
import json
from ipaddress import ip_network
from pathlib import Path

import pytest

from lab.eos.peer.openconfig_session import CampaignError, candidate, select
from opennv_rosetta import ROOT, parse
from opennv_rosetta.openconfig import INSTANCES
from opennv_rosetta.openconfig_policy import ROOT as POLICY

BASE = Path(__file__).resolve().parents[2]
CAPTURE = BASE / "fixtures/captures/eos/openconfig-filters"


def load(name):
    return json.loads((CAPTURE / name).read_text())


def test_exact_translated_input_and_readback():
    meta = load("provenance.json")
    assert meta["resources"]["cpus"] == 1
    assert meta["resources"]["network"] == "none"
    assert meta["resources"]["mounts"] == 0
    assert meta["archive_sha512"] in (BASE / "lab/eos/run.sh").read_text()
    assert meta["artifacts"] == {
        file.name: hashlib.sha256(file.read_bytes()).hexdigest()
        for file in CAPTURE.iterdir()
        if file.name != "provenance.json"
    }
    data, rendered = candidate(filtered=True)
    assert data == load("openconfig.json")
    assert rendered == (CAPTURE / "translated.cfg").read_text()
    raw = (CAPTURE / "observed.cfg").read_text()
    assert select(raw, filtered=True) == raw
    device = parse("eos", raw)[ROOT]
    (family,) = device["routing"]["bgp"]["afi-safi"]
    assert set(family["network"]) == {"198.51.100.0/25", "198.51.100.128/25"}
    assert "network" not in parse("eos", rendered)[ROOT]["routing"]["bgp"]["afi-safi"][0]
    assert family["peer"] == [
        {
            "address": "192.0.2.102",
            "config": {
                "activate": True,
                "route-map-in": "FROM-PARTNER",
                "route-map-out": "TO-PARTNER",
            },
        }
    ]
    for changed in (
        raw.replace("deny 10", "permit 10"),
        raw.replace("PARTNER in", "PARTNER out"),
        raw.replace("ge 25 le 26", "ge 25 le 28"),
        raw.replace("match ip address prefix-list BLOCKED", "match ip address prefix-list LOCAL"),
    ):
        with pytest.raises(CampaignError):
            select(changed, filtered=True)


def _expected_result(data, direction, prefix):
    """Independently apply just this fixture's ordered prefix matches to a proposed route."""
    route = ip_network(prefix)
    sets = data[POLICY]["defined-sets"]["prefix-sets"]["prefix-set"]
    members = {group["name"]: group["prefixes"]["prefix"] for group in sets}
    (table,) = data[INSTANCES]["network-instance"]
    (protocol,) = table["protocols"]["protocol"]
    (peer,) = protocol["bgp"]["neighbors"]["neighbor"]
    (af,) = peer["afi-safis"]["afi-safi"]
    config = af["apply-policy"]["config"]
    (name,) = config[direction + "-policy"]
    definitions = data[POLICY]["policy-definitions"]["policy-definition"]
    rules = next(group for group in definitions if group["name"] == name)
    for row in rules["statements"]["statement"]:
        match = row["conditions"]["match-prefix-set"]["config"]
        assert match["match-set-options"] == "ANY"
        for member in members[match["prefix-set"]]:
            network = ip_network(member["ip-prefix"])
            length = member["masklength-range"]
            if length == "exact":
                matches = route == network
            else:
                low, high = map(int, length.split(".."))
                matches = route.subnet_of(network) and low <= route.prefixlen <= high
            if matches:
                return row["actions"]["config"]["policy-result"]
    return config["default-" + direction + "-policy"]


def test_four_actual_route_decisions_and_withdrawal():
    data = load("openconfig.json")
    exchange = load("exchange.json")
    assert exchange["container_network_mode"] == "none"
    assert exchange["synthetic_policy"] == {
        "accepted_inbound": "203.0.113.0/25",
        "denied_inbound": "203.0.113.128/25",
        "accepted_outbound": "198.51.100.0/25",
        "denied_outbound": "198.51.100.128/25",
    }
    for label, route in exchange["synthetic_policy"].items():
        direction = "import" if label.endswith("inbound") else "export"
        verdict = "ACCEPT_ROUTE" if label.startswith("accepted") else "REJECT_ROUTE"
        assert _expected_result(data, direction, route) == verdict
    assert exchange["checks"] == {
        "inbound_allowed_selected_via_peer": True,
        "inbound_denied_absent": True,
        "both_export_candidates_selected_locally": True,
        "outbound_exact_set": ["198.51.100.0/25"],
        "outbound_denied_absent": True,
        "accepted_inbound_absent_after_withdrawal": True,
        "local_allowed_export_still_present": True,
        "local_denied_export_still_present": True,
    }


def test_additional_offline_boundaries_and_rule_order():
    data = load("openconfig.json")
    for prefix in ("203.0.113.0/26", "203.0.113.64/26"):
        assert _expected_result(data, "import", prefix) == "ACCEPT_ROUTE"
    for prefix in ("203.0.113.0/24", "203.0.113.0/27", "203.0.113.128/26", "203.0.113.192/26"):
        assert _expected_result(data, "import", prefix) == "REJECT_ROUTE"
    assert _expected_result(data, "export", "198.51.100.0/26") == "REJECT_ROUTE"
    first = data[POLICY]["policy-definitions"]["policy-definition"][0]
    first["statements"]["statement"].reverse()
    assert _expected_result(data, "import", "203.0.113.128/25") == "ACCEPT_ROUTE"
