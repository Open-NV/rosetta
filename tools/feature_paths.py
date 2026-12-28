"""Reproducible, conservative search hints across pinned upstream config schemas.

A matched path is a place for a human to investigate. It never sets any of the
claim, lab, translation or capture columns.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import itertools
import json
import re
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
SCHEMA = BASE / "inventory/schema"
SOURCES = BASE / ".lab-cache/sources"
OUTPUT = SCHEMA / "feature-paths.csv"


def selectors(features):
    index = defaultdict(list)
    seen = set()
    with (SCHEMA / "feature-selectors.psv").open() as stream:
        for item in csv.DictReader(stream, delimiter="|"):
            name = item["feature"]
            if name not in features or name in seen:
                raise ValueError(f"Unknown or duplicate selector family {name}")
            seen.add(name)
            for term in item["path terms"].split():
                parts = tuple(term.split("/"))
                index[parts[-1]].append((name, parts))
    return index


def terms(path):
    return tuple(
        segment.lower().replace("_", "-").removesuffix("-items") for segment in path.split("/")
    )


def plausible(name, parts):
    # Suppress misleading homonyms and references outside the intended context.
    if parts[0] == "sonic-flex-counter":
        return name == "SONiC counter polling"
    if parts[0] in {"perf-mgmt", "performance-mgmt", "tracks"}:
        return False
    if name not in {"SNMP", "Environmental alarms"} and any(
        x in parts for x in {"snmp", "snmp-server"}
    ):
        return False
    if name in {
        "Neighbors",
        "Templates",
        "Instance and AS",
        "Timers and restart",
        "Path selection",
        "Route reflection",
        "Prefix limits",
        "BGP monitoring",
        "Address families",
    }:
        return any(x.startswith(("bgp", "sonic-bgp", "bmp", "sonic-bmp")) for x in parts)
    limits = {
        "DHCP relay": ("dhcpv6", "ipv6", "sonic-dhcpv6-relay"),
        "VLAN database": ("pvlan", "spanning-tree", "stp", "class-map"),
        "802.1Q subinterfaces": ("ngoam", "cfm"),
        "Shaping and scheduling": ("event", "fm"),
        "VRF and route leaking": ("tm",),
        "OSPF convergence": ("isis", "is-is"),
        "VXLAN": ("mldsnoop", "igmpsnoop"),
        "IPsec and IKE": ("snmp",),
        "ICMP and path discovery": ("standby",),
        "Access VLAN": ("template",),
        "IPv6 ACLs": ("ssh",),
    }
    return not any(x in parts for x in limits.get(name, ()))


def matches(path, index):
    segments = terms(path)
    for i, word in enumerate(segments, 1):
        for name, suffix in index.get(word, ()):
            if (
                i >= len(suffix)
                and segments[i - len(suffix) : i] == suffix
                and plausible(name, segments)
            ):
                yield name, "/".join(suffix), i - len(suffix)


def branch(platform, path):
    depth = {"eos": 3, "iosxr": 1}.get(platform, 2)
    return "/".join(path.split("/")[:depth])


def branches(platform):
    with (SCHEMA / (platform + ".csv")).open() as stream:
        return {
            (row["source"], row["branch"]): row["path_set_sha256"] for row in csv.DictReader(stream)
        }


def full_paths(platform):
    # The cache must exactly reproduce all upstream branch digests before use.
    remaining = branches(platform)
    with (SOURCES / (platform + "-paths.tsv")).open() as stream:
        parsed = (line.rstrip("\n").split("\t") for line in stream)
        for key, rows in itertools.groupby(parsed, lambda row: (row[0], branch(platform, row[1]))):
            digest = hashlib.sha256()
            for source, path, kind in rows:
                digest.update(f"{path}\t{kind}\n".encode())
                yield source, path, kind
            if remaining.pop(key) != digest.hexdigest():
                raise ValueError(f"Changed upstream branch {platform}/{key}")
    if remaining:
        raise ValueError(f"Incomplete cache for {platform}")


def search(features, platforms):
    index = selectors(features)
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["platform", "feature", "selector", "source", "path", "kind", "branch_sha256"])
    for platform in platforms:
        if platform == "ios":
            continue
        ranked = {}
        known = branches(platform)
        for source, path, kind in full_paths(platform):
            for feature, term, start in matches(path, index):
                if features[feature][platform] in {"-", "N"}:
                    continue
                rank = (
                    start,
                    -term.count("/"),
                    path.count("/"),
                    len(path),
                    path,
                    source,
                    kind,
                    term,
                )
                if feature not in ranked or rank < ranked[feature]:
                    ranked[feature] = rank
        for feature in features:
            if feature in ranked:
                *_, path, source, kind, term = ranked[feature]
                writer.writerow(
                    (
                        platform,
                        feature,
                        term,
                        source,
                        path,
                        kind,
                        known[source, branch(platform, path)],
                    )
                )
    return out.getvalue()


def references(features, platforms):
    """Validate and link the compact lookup without downloading any dependencies."""
    index = selectors(features)
    sources = {p: branches(p) for p in platforms if p != "ios"}
    found = {}
    with OUTPUT.open() as stream:
        for line, row in enumerate(csv.DictReader(stream), 2):
            p, feature, path = row["platform"], row["feature"], row["path"]
            key = (p, feature)
            if key in found or features[feature][p] in {"-", "N"}:
                raise ValueError(f"Conflicting lookup at line {line}")
            if (feature, row["selector"]) not in {
                (name, term) for name, term, _ in matches(path, index)
            }:
                raise ValueError(f"Inconsistent lookup at line {line}")
            if row["branch_sha256"] != sources[p][row["source"], branch(p, path)]:
                raise ValueError(f"Changed schema, refresh {p} path hints")
            slug = re.sub("[^a-z0-9]+", "-", feature.lower()).strip("-")
            found[key] = (p + "-" + slug, row)
    return found


def guide(rows, platforms):
    features = {r["feature"]: r for r in rows}
    found = references(features, platforms)
    report = [
        "# Feature search in vendor schemas",
        "",
        f"The [lookup table](feature-paths.csv) gives one possible reference for each of {len(found)} platform and feature combinations. These are **search results only**. A field can be a reference to another feature, appear in a shared model, require a capability, or be unavailable on an actual release. No result certifies support, controller authorization, operational behavior or translation. No match does not establish absence.",
        "",
        "The [search terms](feature-selectors.psv) match whole path segments. Matching ignores case, replaces underscores with hyphens and strips the NX-OS suffix `-items`. Paths retain the original spelling. Selection favors earlier segments, more specific terms and shallower paths. Rows marked outside the profile or explicitly limited are excluded. Classic IOS uses platform documentation. Review [snapshot revisions and diagnostics](README.md), especially the historical cEdge model.",
        "",
        "To refresh, run `python tools/schema_index.py --full`, then `python tools/feature_paths.py` and `make inventory`. The search checks every cached branch against its recorded SHA-256. CI checks the selected terms and branch identities offline. Review the diff before accepting results.",
        "",
    ]
    for platform in platforms:
        if platform == "ios":
            continue
        link = json.loads((SCHEMA / (platform + ".json")).read_text())["source"].replace(
            "/tree/", "/blob/"
        )
        report += [
            f"## {platform}",
            "",
            "| Feature | Upstream definition | Matched path |",
            "|---|---|---|",
        ]
        for (p, feature), (anchor, row) in found.items():
            if p != platform:
                continue
            source = row["source"]
            report.append(
                f'| <a id="match-{anchor}"></a>{feature} | [{source}]({link}/{source}) | `{row["path"]}` |'
            )
        report.append("")
    return "\n".join(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with (BASE / "inventory/features.psv").open() as stream:
        reader = csv.DictReader(stream, delimiter="|")
        platforms = reader.fieldnames[3:]
        features = {row["feature"]: row for row in reader}
    result = search(features, platforms)
    if args.check:
        if OUTPUT.read_text() != result:
            raise SystemExit("Outdated configuration path references")
    else:
        OUTPUT.write_text(result)
