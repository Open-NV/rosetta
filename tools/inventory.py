"""Generate reviewable inventories from the scope register and actual test cases."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
from collections import Counter
from pathlib import Path

from opennv_rosetta import PLATFORMS, ConfigError, inspect, parse, parse_xr_session, translate

BASE = Path(__file__).resolve().parents[1]
INV = BASE / "inventory"
HEADINGS = ["IOS", "XE", "XE SD-WAN", "NX-OS", "XR", "EOS", "SONiC", "VyOS"]
LEGEND = {
    "T": "Cisco reports a passing CML test for a subset. See the image-specific references below.",
    "V": "Virtual candidate. Check acceptance, persistence and software behavior on the named image. Peer tests require a test harness.",
    "P": "Partial. Try syntax and readback if available. A peer, particular build, hardware or service is needed for the rest.",
    "C": "Controller-managed. Use an onboarded virtual cEdge and compatible Manager and control components. A standalone CLI cannot prove policy delivery.",
    "H": "Physical platform needed for the behavior under test. Preserve candidate text and verify it against the hardware guide.",
    "N": "The cited platform source expressly limits support. Check the exact vendor distribution and release.",
    "X": "Documented limitation of the selected virtual image. This says nothing about all physical SKUs.",
    "?": "Unresolved applicability or lab path. Do not assume support.",
    "-": "Outside this profile's intended role. No equivalent is asserted.",
}
REFERENCES = {
    "ios": (
        "Classic IOS 15.x router and switch",
        "[IOSv](https://developer.cisco.com/docs/modeling-labs/iosv/) and [IOSvL2](https://developer.cisco.com/docs/modeling-labs/iosvl2/) separately",
    ),
    "iosxe": (
        "Autonomous IOS XE 17.x",
        "[Catalyst 8000V](https://developer.cisco.com/docs/modeling-labs/cat-8000v/) for routing. Check Catalyst hardware for switching",
    ),
    "iosxe_sdwan": (
        "Controller-managed IOS XE cEdge",
        "[Catalyst 8000V SD-WAN](https://software.cisco.com/download/home/286327102/type) plus managed lab",
    ),
    "nxos": (
        "Nexus NX-OS",
        "[Nexus 9000v](https://developer.cisco.com/docs/modeling-labs/nx-os-9000/), CML 9500v test subset",
    ),
    "iosxr": (
        "IOS XR",
        "[IOS XRv 9000](https://developer.cisco.com/docs/modeling-labs/2-9/ios-xrv-9000/) or separately licensed XRd",
    ),
    "eos": (
        "Arista EOS",
        "[cEOS-lab](https://www.arista.com/en/support/software-download) ARM on Apple Silicon",
    ),
    "sonic": (
        "Community SONiC",
        "[SONiC VS](https://github.com/sonic-net/sonic-buildimage/blob/master/platform/vs/README.vsdocker.md) CONFIG_DB and software paths",
    ),
    "vyos": (
        "VyOS rolling",
        "[Signed rolling ISO](https://vyos.io/vyos-rolling-release) in an isolated VM",
    ),
}


def read_features():
    with (INV / "features.psv").open() as stream:
        reader = csv.DictReader(stream, delimiter="|")
        if reader.fieldnames[3:] != list(PLATFORMS):
            raise ValueError("Platform order differs from public API")
        rows = list(reader)
    seen = set()
    for row in rows:
        if None in row or not all(row.values()) or any(row[p] not in LEGEND for p in PLATFORMS):
            raise ValueError(f"Malformed row {row}")
        if row["feature"] in seen:
            raise ValueError("Duplicate feature")
        seen.add(row["feature"])
    return rows


def unresolved_examples():
    """Show external dependencies separately from fragment syntax and lab results."""
    from opennv_rosetta.references import check_references

    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(("platform", "collection", "case", "issue", "item"))
    for profile in PLATFORMS:
        for directory, collection in [
            ("typed", "typed"),
            ("baseline", "research"),
            ("hardware-baseline", "hardware"),
        ]:
            path = BASE / "fixtures" / directory / (profile + ".json")
            data = json.loads(path.read_text())
            if directory == "typed":
                models = ((row["id"], row["expected"]) for row in data)
            else:
                models = ((key, row["typed"]) for key, row in data.items())
            for key, model in models:
                if model is None:
                    continue
                for issue in check_references(model):
                    writer.writerow((profile, collection, key, issue.code, issue.item))
    return stream.getvalue()


def research_state(item):
    platform, native = item
    inspect(platform, native)
    try:
        translate(platform, parse(platform, native))
        return "Typed"
    except ConfigError:
        if platform == "iosxr":
            try:
                translate(platform, parse_xr_session(native).candidate)
                return "Candidate only"
            except ConfigError:
                pass
        return "Inspect only"


def saved_research_states(research):
    """Reuse reviewed expectations for a documentation refresh with unchanged inputs."""
    states = {}
    for platform, cases in research.items():
        path = BASE / "fixtures" / "baseline" / f"{platform}.json"
        saved = json.loads(path.read_bytes())
        for case in cases:
            name = case["id"]
            baseline = saved.pop(name, None)
            digest = hashlib.sha256(case["native"].encode()).hexdigest()
            if baseline is None or baseline["native_sha256"] != digest:
                raise ValueError(f"Missing or stale baseline for {platform}/{name}")
            if baseline["typed"] is not None:
                state = "Typed"
            elif platform == "iosxr" and "xr_session" in baseline:
                state = "Candidate only"
            else:
                state = "Inspect only"
            states[platform, name] = state
        if saved:
            raise ValueError(f"Unused baselines for {platform}")
    return states


def generate(jobs=1, *, from_baselines=False):
    if __package__:
        from .case_workers import ordered_results
        from .common_scope import report as common_report
        from .evidence import hardware_plan, matrix
        from .feature_paths import guide, references
        from .operations import guide as operation_guide
        from .operations import index as operation_index
        from .profile_report import profiles
        from .qualification import build as qualification
        from .readme_features import readme_tables
    else:
        from case_workers import ordered_results
        from common_scope import report as common_report
        from evidence import hardware_plan, matrix
        from feature_paths import guide, references
        from operations import guide as operation_guide
        from operations import index as operation_index
        from profile_report import profiles
        from qualification import build as qualification
        from readme_features import readme_tables

    rows = read_features()
    csv_data = matrix(rows)
    yield INV / "matrix.csv", csv_data
    ops = operation_index()
    yield INV / "operations.md", operation_guide(ops)
    hints = references({row["feature"]: row for row in rows}, PLATFORMS)
    gaps, summary_md = qualification(csv_data, ops, hints)
    yield INV / "gaps.csv", gaps
    yield INV / "common.md", common_report(gaps)
    readme = BASE / "README.md"
    yield readme, readme_tables(readme.read_text(), gaps)
    yield INV / "unresolved-references.csv", unresolved_examples()
    yield INV / "qualification.md", summary_md
    yield INV / "schema/search.md", guide(rows, PLATFORMS)
    yield from profiles(csv_data, rows, REFERENCES, LEGEND, hints)
    yield INV / "hardware.md", hardware_plan()
    output = [
        "# Rosetta feature and lab inventory",
        "",
        f"{len(rows)} feature families across {len(PLATFORMS)} operating profiles. Each cell is a **test plan**. Only T and X report an external virtual test result or explicit limitation. N records an explicit platform limitation. Local captures and offline translation results have separate evidence.",
        "",
        "The physical data-link scope is Ethernet, including WAN handoffs. Management consoles are a separate access path. The variation column is a set of cases to investigate across the row. A cell does not imply that every variation exists on that platform. Version, hardware, role, license, interface type and dependencies must be recorded before qualifying a feature.",
        "",
        "[Qualification gaps](qualification.md) · [Research notes and next checks](research-notes.psv) · [Every configuration variation](case-review.md) · [Fragment dependencies](unresolved-references.csv) · [Operational examples](operations.md) · [Per-feature test cases](matrix.csv) · [Hardware and controller cases](hardware.md) · [Image evidence and limitations](virtual-evidence.psv) · [Source register](features.psv) · [Offline fixture coverage](coverage.md) · [Release-specific schema index](schema/README.md) · [Schema search by feature](schema/search.md) · [Lab status](../lab/README.md)",
        "",
        "| Code | Interpretation |",
        "|---|---|",
        *[f"| **{k}** | {v} |" for k, v in LEGEND.items()],
        "",
        "## Platform and image references",
        "",
        "| Profile inventory | Target | Candidate lab |",
        "|---|---|---|",
    ]
    for p, h in zip(PLATFORMS, HEADINGS, strict=True):
        target, image = REFERENCES[p]
        output.append(f"| [{h}](platforms/{p}.md) | {target} | {image} |")
    output += [
        "",
        "Cisco’s image pages report a CML test subset. Image versions and test cases vary between releases. IOSv is the routed target, IOSvL2 is the switching target. X covers IOSv BFD, VPLS, OTV and AVC, IOSvL2 SPAN and private VLANs, the CML NX-OS DHCP server case and [9300v Lite IPsec](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/n9000v-9300v-9500v/cisco-n9000v-n9300v-n9500v-configuration-guide-release-10-7-x/n9300v-and-n9500v-lite-nx-os-image/features-supported.html). Port mirroring and threat inspection group additional variants whose availability remains unresolved. Catalyst 8000V subinterfaces depend on the virtual NIC. CML reference images are [licensed for use in CML](https://developer.cisco.com/docs/modeling-labs/vm-images-for-cml-labs/) unless separately licensed.",
        "",
        "A one-guest run can prove that a particular build accepted and retained a command. The [EOS IPv4 peer trial](../fixtures/captures/eos/peer/) also demonstrates a specific BGP session, route exchange and withdrawal. Multi-chassis failover and forwarding at scale need separate evidence. Use a separate authorized environment for multi-node tests.",
        "",
    ]
    for group in dict.fromkeys(row["domain"] for row in rows):
        output.extend(
            [
                f"## {group}",
                "",
                "| Feature | " + " | ".join(HEADINGS) + " | Variations to check |",
                "|---|" + "---:|" * 8 + "---|",
            ]
        )
        for row in rows:
            if row["domain"] == group:
                output.append(
                    "| "
                    + row["feature"]
                    + " | "
                    + " | ".join(row[p] for p in PLATFORMS)
                    + " | "
                    + row["variations and evidence to collect"]
                    + " |"
                )
        output.append("")
    yield INV / "README.md", "\n".join(output)
    summary = [
        "# Release-specific model index",
        "",
        "[Look up configuration paths by feature and platform](search.md). These are search hints only.",
        "",
        "| Target | Source snapshot | Contributing files | Branches | Configuration paths | Schema diagnostics |",
        "|---|---|---:|---:|---:|---|",
    ]
    for p in PLATFORMS:
        if p == "ios":
            summary.append(
                "| Classic IOS | [Cisco virtual feature lists](../README.md#platform-and-image-references) | — | — | — | No matching native model set selected |"
            )
            continue
        meta = json.loads((INV / "schema" / f"{p}.json").read_text())
        with (INV / "schema" / f"{p}.csv").open() as stream:
            index = list(csv.DictReader(stream))
        if len(index) != meta["branches"] or sum(int(x["paths"]) for x in index) != meta["paths"]:
            raise ValueError(f"Invalid schema index totals for {p}")
        for branch in index:
            if (
                not re.fullmatch("[a-f0-9]{64}", branch["path_set_sha256"])
                or int(branch["paths"]) < 1
            ):
                raise ValueError(f"Invalid digest or path count for {p}")
        issues = (
            ", ".join(f"{tag} × {n}" for tag, n in meta["pyang_error_counts"].items())
            or "None reported"
        )
        summary.append(
            f"| [{p}]({p}.csv) | [Upstream]({meta['source']}) | {meta['source_files_contributing']} | {meta['branches']:,} | {meta['paths']:,} | {issues} |"
        )
    summary += [
        "",
        "The published index filters named non-Ethernet access technologies and obsolete aggregation modes before computing branch digests and building the VyOS path checker. Shared modules remain available for Ethernet references, logical interfaces, management and routing, including RIP. Unconstrained values, dynamic names and generic paths can still refer to other media. The diagnostics describe the original schema load.",
        "",
        "The counts measure schema surface. They do not count independent features, supported SKUs or native forms that Rosetta can translate. File and branch pairs group paths by origin. The digest covers sorted path and type pairs within each group. Identical paths can appear under different origins or releases.",
        "",
        "IOS XE 17.15.1, cEdge 17.2.1, IOS XR 24.2.1 and NX-OS 10.4(4) use selected Cisco native modules. The cEdge snapshot is historical and includes shared IOS XE modules. It cannot establish which commands Manager permits. The SONiC snapshot uses upstream static modules only. Generated templates, deviations, advertised capabilities, when conditions, licensing and dependencies still need per-image reconciliation. Unresolved references remain visible above. Never treat these indexes as validated schemas for a live device.",
        "",
        "Arista EOS 4.35.0F includes read+write paths from its path report. That report is distinct from the 4.35.8M lab image. VyOS rolling uses XML leaf commands after resolving local includes. A {key} denotes a user-supplied name. Blank diagnostics on these two sources reflect extraction without pyang.",
        "",
        "Run `python tools/schema_index.py --full` after installing the development extras to fetch the pinned sources and emit local per-path TSVs under `.lab-cache/sources/`. Review diffs before refreshing the checked-in summaries. The source checkouts and full vendor models stay outside the published distribution.",
        "",
    ]
    yield INV / "schema/README.md", "\n".join(summary)
    report = [
        "# Offline fixture coverage",
        "",
        "Each typed vector supplies independent expected YANG data. Each research case carries a reference URL and the author's assumptions. The research column counts curated fragments. The strict column counts how many of those fragments also pass full typed parse and render. Candidate only means the IOS XR session reader separately preserved one plain final commit and round-tripped the candidate. Those sessions are excluded from the strict column. Other examples exercise native syntax inspection and rejection by strict mode. No offline case establishes device acceptance.",
        "",
        "The [per-feature matrix](matrix.csv) identifies native cases and test gaps by platform. Each example has one primary objective. A blank cell means no primary fixture of that kind. Incidental commands and tests of a related feature do not qualify the whole family. The lab plan column uses the [inventory legend](README.md). Image references give the source lines in [virtual-evidence.psv](virtual-evidence.psv). Read each image separately. Vendor-published results, documented support, caveats, exclusions and local readbacks, control-plane checks, mismatches or rejections have different meanings. Missing evidence leaves the question open.",
        "",
        "| Profile | Typed vectors | Research | Strict | Candidate only | Research topics |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    detail = []
    research = {
        p: json.loads((BASE / f"fixtures/research/{p}.json").read_text()) for p in PLATFORMS
    }
    work = {(p, case["id"]): (p, case["native"]) for p, rows in research.items() for case in rows}
    if from_baselines:
        states = saved_research_states(research)
    else:
        states = dict(
            zip(work, ordered_results(research_state, list(work.values()), jobs), strict=True)
        )
    for p, cases in research.items():
        typed = json.loads((BASE / f"fixtures/typed/{p}.json").read_text())
        results = Counter()
        topics = set()
        detail += [
            f"## {p}",
            "",
            "| Case | Topic | Typed coverage | Reference |",
            "|---|---|---|---|",
        ]
        for case in cases:
            topics.add(case["feature"])
            state = states[p, case["id"]]
            results[state] += 1
            detail.append(
                f"| {case['id']} | {case['feature']} | {state} | [Source]({case['source']}) |"
            )
        report.append(
            f"| {p} | [{len(typed)}](../fixtures/typed/{p}.json) | [{len(cases)}](../fixtures/research/{p}.json) | {results['Typed']} | {results['Candidate only']} | {len(topics)} |"
        )
        detail.append("")
    yield INV / "coverage.md", "\n".join([*report, "", *detail])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--check", action="store_true")
    cli.add_argument(
        "--jobs", type=int, choices=range(1, 9), help="Worker processes (default automatic)"
    )
    cli.add_argument(
        "--from-baselines",
        action="store_true",
        help="Refresh reports from saved, hash-checked inputs without rerunning parsers",
    )
    args = cli.parse_args()
    if args.from_baselines and (args.check or args.jobs is not None):
        cli.error("--from-baselines is only for generating reports. Omit --check and --jobs.")
    for dest, content in generate(jobs=args.jobs, from_baselines=args.from_baselines):
        if args.check:
            if not dest.exists() or dest.read_text() != content:
                raise SystemExit(f"Stale inventory, regenerate {dest.name}")
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content)
