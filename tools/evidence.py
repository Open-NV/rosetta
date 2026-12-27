"""Join each case to one primary test objective without assuming feature parity."""

from __future__ import annotations

import csv
import io
import json
from collections import defaultdict
from pathlib import Path

from opennv_rosetta import PLATFORMS

BASE = Path(__file__).resolve().parents[1]

VECTOR_FEATURE = {
    "hostname": "Hostname",
    "ntp": "NTP",
    "description": "Ethernet identity",
    "enabled": "Administrative state",
    "mtu": "Frame size",
    "vrf": "VRF and route leaking",
    "access": "Access VLAN",
    "vlan": "VLAN database",
    "trunk": "Trunk VLANs",
    "static": "Static routes",
    "bgp": "Neighbors",
    "system": "Mode and onboarding",
    "macsec": "MACsec policy",
    "edge": "STP edge protection",
    "feature": "NX-OS feature activation",
    "bundle": "LACP",
}


def typed_feature(case):
    vector = case["id"]
    if vector.startswith("address-"):
        interface = case["expected"]["opennv-rosetta:device"]["interfaces"]["interface"][0]
        return "IPv6 addressing" if ":" in interface["config"]["address"][0] else "IPv4 addressing"
    if vector == "bundle-on":
        return "Port aggregation"
    return VECTOR_FEATURE[vector.split("-")[0]]


def matrix(rows):
    """One row per platform/family. Link only explicit primary coverage."""
    with (BASE / "inventory/research-map.psv").open() as stream:
        pairs = list(csv.DictReader(stream, delimiter="|"))
    mapping = {row["case_id"]: row["primary_feature"] for row in pairs}
    if len(mapping) != len(pairs):
        raise ValueError("Duplicate research case mapping")
    result = io.StringIO()
    writer = csv.writer(result, lineterminator="\n")
    writer.writerow(
        (
            "platform",
            "domain",
            "feature",
            "lab_plan",
            "typed_vectors",
            "typed_research",
            "inspect_only_research",
        )
    )
    for platform in PLATFORMS:
        indexed = defaultdict(lambda: [[], [], []])
        for case in json.loads((BASE / f"fixtures/typed/{platform}.json").read_text()):
            indexed[typed_feature(case)][0].append(case["id"])
        for case_id, case in json.loads(
            (BASE / f"fixtures/baseline/{platform}.json").read_text()
        ).items():
            indexed[mapping.pop(case_id)][1 if case["typed"] is not None else 2].append(case_id)
        for row in rows:
            feature = row["feature"]
            ids = indexed.pop(feature, [[], [], []])
            writer.writerow(
                (
                    platform,
                    row["domain"],
                    feature,
                    row[platform],
                    *(" ".join(sorted(group)) for group in ids),
                )
            )
        if indexed:
            raise ValueError(f"Unregistered features on {platform}: {list(indexed)}")
    if mapping:
        raise ValueError("Mappings for nonexistent cases")
    return result.getvalue()
