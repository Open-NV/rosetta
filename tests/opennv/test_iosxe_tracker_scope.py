"""Keep IOS XE tracker and TLS proxy claims separated by device role."""

import csv
import json
from pathlib import Path

BASE = Path(__file__).parents[2]


def inventory_rows(name):
    with (BASE / "inventory" / name).open(encoding="utf-8") as stream:
        return list(csv.DictReader(stream, delimiter="|"))


def test_autonomous_object_tracking_is_separate_from_managed_endpoint_tracker():
    features = {
        row["feature"]: row
        for row in inventory_rows("features.psv")
        if row["domain"] in {"SD-WAN", "Routing"}
    }
    active = next(
        row for row in inventory_rows("features.psv") if row["feature"] == "Active probes"
    )
    endpoint = features["Endpoint tracking"]

    assert endpoint["iosxe"] == "-"
    assert endpoint["iosxe_sdwan"] == "C"
    assert "Named endpoint-tracker" in endpoint["variations and evidence to collect"]
    assert (
        "Autonomous object tracking is under Active probes"
        in endpoint["variations and evidence to collect"]
    )
    assert active["iosxe"] != "-"

    evidence = inventory_rows("virtual-evidence.psv")
    tracker = next(row for row in evidence if row["image"] == "IOS XE autonomous object tracking")
    assert tracker["platform"] == "iosxe"
    assert tracker["evidence"] == "caveat"
    assert tracker["feature"] == "Endpoint tracking,Active probes"
    assert "autonomous SD-Routing" in tracker["scope"]
    assert "object tracking" in tracker["scope"]


def test_tls_proxy_is_autonomous_sd_routing_and_manager_scoped():
    row = next(row for row in inventory_rows("features.psv") if row["feature"] == "TLS inspection")
    assert row["iosxe"] == "P"
    assert row["iosxe_sdwan"] == "C"
    assert (
        "Autonomous XE partial coverage requires Manager-enrolled SD-Routing"
        in row["variations and evidence to collect"]
    )

    evidence = inventory_rows("virtual-evidence.psv")
    tls = next(row for row in evidence if row["image"] == "IOS XE 17.14.1a SD-Routing TLS proxy")
    assert tls["platform"] == "iosxe"
    assert tls["evidence"] == "documented"
    assert "17.14.1a" in tls["image"]
    assert "Autonomous" in tls["scope"]
    assert "Manager" in tls["scope"]
    assert "No standalone router workflow" in tls["scope"]

    operations = json.loads((BASE / "fixtures/operations/iosxe.json").read_text())
    status = next(row for row in operations if row["id"] == "iosxe-ops-sd-routing-tls-status")
    assert status["feature"] == "TLS inspection"
    assert status["native"] == "show sslproxy status"
    assert "Catalyst 8000V or 8300" in status["assumption"]
    assert "17.14.1a" in status["assumption"]
    assert "status query" in status["assumption"]
    assert "No client traffic, certificates or keys" in status["assumption"]
    assert "ip http secure-server" not in status["native"]


def test_scope_notes_do_not_turn_documentation_into_local_support_claims():
    scope = (BASE / "docs/xe-sd-routing-scope.md").read_text(encoding="utf-8")
    assert "leaves standalone, unmanaged configuration unresolved" in scope
    assert "not a portable local CLI block or API/YANG payload" in scope
    assert "obtain a supported schema or sanitized export" in scope
