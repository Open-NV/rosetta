"""Replay primary examples independently of feature-level image evidence."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from collections import Counter

from opennv_rosetta import capture_setup, check_device, stack_election
from opennv_rosetta.capture_plan import parse_capture_plan, render_capture_plan
from opennv_rosetta.change_marker import parse_change_marker, render_change_marker
from opennv_rosetta.controller import audit as audit_controller
from opennv_rosetta.sdwan_session import audit_sdwan_session
from opennv_rosetta.session import audit_xr_session
from opennv_rosetta.template_audit import audit_template
from opennv_rosetta.xr_admin import parse_xr_admin, render_xr_admin

if __package__:
    from .case_workers import ordered_results
    from .inventory import BASE, INV, PLATFORMS
else:
    from case_workers import ordered_results

    from inventory import BASE, INV, PLATFORMS

GROUPS = {
    "typed_vectors": ("typed", "Typed vector"),
    "typed_research": ("research", "Typed research"),
    "candidate_only_research": ("research", "XR candidate"),
    "inspect_only_research": ("research", "Inspection only"),
    "hardware_or_controller_cases": ("hardware", "Hardware or controller"),
}
STACK_ELECTION = {
    ("ios", "ios-3750x-stack-priority"): "catalyst-3750x",
    ("iosxe", "iosxe-c9300-stackwise-priority"): "catalyst-9300",
}
CENTRAL_POLICIES = {
    "iosxe-sdwan-controller-aar-policy",
    "iosxe-sdwan-controller-omp-preference",
    "iosxe-sdwan-policy-tag-count",
    "iosxe-sdwan-sig-action",
}
CAPTURE_PLANS = {
    ("ios", "ios-epc-v4-in"),
    ("ios", "ios-epc-v4-out"),
    ("ios", "ios-epc-v6-in"),
    ("ios", "ios-epc-v6-both"),
    ("iosxe", "iosxe-epc-c8000v-in1"),
    ("iosxe", "iosxe-epc-c8000v-out2"),
    ("iosxe", "iosxe-epc-c8000v-rev2"),
    ("iosxe", "iosxe-epc-three-ethernet-points"),
    ("iosxe", "iosxe-epc-core-acl"),
    ("iosxe", "iosxe-epc-udp-sampled"),
    ("iosxe", "iosxe-epc-tcp-bounded"),
    ("iosxe", "iosxe-epc-mac-source"),
    ("iosxe", "iosxe-epc-mac-destination"),
    ("iosxe", "iosxe-epc-mac-pair"),
    ("iosxe", "iosxe-epc-all-frames"),
    ("iosxe", "iosxe-epc-ipv6-pair"),
    ("iosxe", "iosxe-epc-ipv6-any"),
    ("iosxe", "iosxe-epc-ipv6-udp"),
    ("iosxe_sdwan", "iosxe-sdwan-epc-named-acl"),
    ("iosxe_sdwan", "iosxe-sdwan-epc-named-class"),
    ("iosxe_sdwan", "iosxe-sdwan-epc-attached-acl"),
    ("iosxe_sdwan", "iosxe-sdwan-epc-attached-class"),
    ("iosxe_sdwan", "iosxe-sdwan-epc-partner-v4"),
    ("iosxe_sdwan", "iosxe-sdwan-epc-v6-dns"),
    ("iosxe_sdwan", "iosxe-sdwan-epc-v6-tcp-range"),
    ("iosxe_sdwan", "iosxe-sdwan-epc-v6-tcp-bounds"),
    ("iosxe_sdwan", "iosxe-sdwan-epc-v6-excluded-port"),
    ("iosxe_sdwan", "iosxe-sdwan-epc-v6-number"),
    ("iosxe_sdwan", "iosxe-sdwan-epc-v6-udp-number"),
    ("ios", "ios-epc-buffer-and-point"),
    ("iosxe", "iosxe-packet-capture-epc"),
    ("iosxe_sdwan", "iosxe-sdwan-capture-filter-v4-source-host"),
    ("iosxe_sdwan", "iosxe-sdwan-capture-filter-v6-host-bidirectional"),
    ("iosxe_sdwan", "iosxe-sdwan-capture-filter-v6-ingress"),
}
CHANGE_MARKERS = {
    ("eos", "eos-config-session-description"),
    ("nxos", "nxos-checkpoint-alphanumeric"),
}
TEMPLATES = {
    ("eos", "eos-macsec-mka-profile"),
    ("eos", "eos-macsec-static-sak-xpn"),
    ("iosxe", "iosxe-macsec-policy"),
    ("nxos", "nxos-macsec-enable"),
    ("nxos", "nxos-macsec-keychain-rotation"),
}
FIELDS = (
    "platform",
    "domain",
    "feature",
    "lab_plan",
    "collection",
    "id",
    "fixture",
    "native_sha256",
    "round_trip",
    "offline_pass",
    "special_handling",
    "review_codes",
    "missing_references",
    "source",
)


def key(row):
    return row["platform"], row["collection"], row["id"]


def check_special(platform, field, case):
    """Test separate artifacts without granting a device pass."""
    native = case["native"]
    if field == "hardware_or_controller_cases" and (
        family := STACK_ELECTION.get((platform, case["id"]))
    ):
        plan = stack_election.parse(platform, family, native)
        if stack_election.render(plan) != native.removesuffix("\n") + "\n":
            raise ValueError("Stack priority action changed")
        return "Stack election"
    if platform == "iosxe_sdwan" and case["id"] == "iosxe-sdwan-system-preview":
        report = audit_sdwan_session(native)
        if report["stages"] != ["pending"] or report["ended"]:
            raise ValueError("Pending SD-WAN transaction changed")
        return "SD-WAN transaction"
    if platform == "iosxe_sdwan" and case["id"] in CENTRAL_POLICIES:
        if not audit_controller(native)["round_trip"]:
            raise ValueError("Controller policy changed")
        return "Controller policy"
    if (
        field == "hardware_or_controller_cases"
        and platform == "iosxr"
        and "hw-module power saving location" in native
    ):
        admin = parse_xr_admin(native)
        if render_xr_admin(admin) != native.removesuffix("\n") + "\n":
            raise ValueError("XR administration settings changed")
        return "XR administration"
    if field == "candidate_only_research":
        if platform != "iosxr":
            raise ValueError("Non-XR candidate")
        audit_xr_session(native)
        return "XR transaction"
    if field == "inspect_only_research" and (platform, case["id"]) in CAPTURE_PLANS:
        plan = parse_capture_plan(platform, native)
        expected = json.loads((BASE / "fixtures/operation-models.json").read_bytes())[case["id"]]
        setup = capture_setup.parse(platform, native)
        canonical = native.removesuffix("\n") + "\n"
        if (
            plan != expected
            or render_capture_plan(platform, plan) != canonical
            or capture_setup.render(platform, setup) != canonical
        ):
            raise ValueError("Capture selection changed")
        return "Capture setup"
    if field == "inspect_only_research" and (platform, case["id"]) in CHANGE_MARKERS:
        marker = parse_change_marker(platform, native)
        if render_change_marker(platform, marker) != native.removesuffix("\n") + "\n":
            raise ValueError("Configuration session or checkpoint changed")
        return "Change marker"
    if field == "inspect_only_research" and (platform, case["id"]) in TEMPLATES:
        result = audit_template(case["id"], native)
        if (
            not result["deployment_blocked"]
            or not result["round_trip"]
            or result["platform"] != platform
        ):
            raise ValueError("Unsafe or inconsistent MACsec template")
        return "MACsec placeholder template"
    return ""


def examples():
    cases = {}
    for platform in PLATFORMS:
        for category in ("typed", "research", "hardware"):
            path = BASE / f"fixtures/{category}/{platform}.json"
            for case in json.loads(path.read_text()):
                index = platform, category, case["id"]
                if index in cases:
                    raise ValueError("Duplicate primary example")
                cases[index] = case
    return cases


def _identity(row, collection, case):
    return {
        **{k: row[k] for k in ("platform", "domain", "feature", "lab_plan")},
        "collection": collection,
        "id": case["id"],
        "fixture": f"fixtures/{collection}/{row['platform']}.json",
        "native_sha256": hashlib.sha256(case["native"].encode()).hexdigest(),
        "source": case.get("source", ""),
    }


def review_one(item):
    row, field, collection, case = item
    platform, name = row["platform"], case["id"]
    native = case["native"]
    result = check_device(platform, native).candidate
    special = check_special(platform, field, case)
    if special and result.round_trip:
        raise ValueError("Separate artifact counted as ordinary device input")
    if collection != "hardware" and result.round_trip != (
        field in {"typed_vectors", "typed_research"}
    ):
        raise ValueError(f"Reconcile typed baseline for {platform} {name}")
    record = {
        **_identity(row, collection, case),
        "round_trip": "yes" if result.round_trip else "no",
        "offline_pass": "yes" if result.passed else "no",
        "special_handling": special,
        "review_codes": " ".join(sorted(set(result.issues))),
        "missing_references": " ".join(sorted({item.code for item in result.unresolved})),
    }
    if any(v.lstrip().startswith(("=", "+", "-", "@")) for v in record.values()):
        raise ValueError("Unsafe spreadsheet cell")
    return record


def review(matrix, jobs=1, *, platforms=()):
    cases = examples()
    work = []
    for row in matrix:
        for field, (collection, _) in GROUPS.items():
            for name in row[field].split():
                case = cases.pop((row["platform"], collection, name))
                work.append((row, field, collection, case))
    if cases:
        raise ValueError("Unmapped primary examples")
    if not platforms:
        yield from ordered_results(review_one, work, jobs)
        return
    cached = _prior_rows(platforms)
    selected = [item for item in work if item[0]["platform"] in platforms]
    # Check every reusable row before spending time running the selected cases.
    for row, field, collection, case in work:
        if row["platform"] in platforms:
            continue
        name = row["platform"], collection, case["id"]
        previous = cached.get(name)
        expected = _identity(row, collection, case)
        if not previous or any(previous[k] != v for k, v in expected.items()):
            raise ValueError(f"Missing or stale case review for {name}")
        if collection != "hardware" and (previous["round_trip"] == "yes") != (
            field in {"typed_vectors", "typed_research"}
        ):
            raise ValueError(f"Stale round-trip class for {name}")
    if len(cached) + len(selected) != len(work):
        raise ValueError("Extra prior case review")
    refreshed = iter(ordered_results(review_one, selected, jobs))
    for row, _, collection, case in work:
        if row["platform"] in platforms:
            yield next(refreshed)
        else:
            yield cached[row["platform"], collection, case["id"]]


def _prior_rows(platforms):
    cached = {}
    with (INV / "case-review.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError("Unexpected prior case-review header")
        for line, row in enumerate(reader, 2):
            if None in row or None in row.values():
                raise ValueError(f"Malformed prior case on line {line}")
            if row["platform"] in platforms:
                continue
            if (
                key(row) in cached
                or row["round_trip"] not in {"yes", "no"}
                or row["offline_pass"] not in {"yes", "no"}
                or any(v.lstrip().startswith(("=", "+", "-", "@")) for v in row.values())
            ):
                raise ValueError(f"Invalid or duplicate prior case on line {line}")
            cached[key(row)] = row
    return cached


_REVIEW_FIELDS = (
    "platform",
    "feature",
    "id",
    "lab_plan",
    "review_group",
    "isolated_check",
    "fixture",
    "source",
    "native_sha256",
)
_REVIEW_GROUPS = {"requires review", "retain rejection", "synthetic value"}


def untyped_reviews(rows, path=INV / "untyped-review.csv"):
    """Bind hand-reviewed test instructions to exact primary inputs."""
    pending = {
        (row["platform"], row["fixture"], row["id"]): row
        for row in rows
        if row["round_trip"] == "no" and not row["special_handling"]
    }
    result = {}
    with path.open(encoding="utf-8", newline="") as stream:
        records = csv.DictReader(stream)
        if tuple(records.fieldnames or ()) != _REVIEW_FIELDS:
            raise ValueError("Unexpected untyped review header")
        for number, item in enumerate(records, 2):
            record = pending.pop((item["platform"], item["fixture"], item["id"]), None)
            if not record or None in item or any(item[k] != record[k] for k in item if k in record):
                raise ValueError(
                    f"Duplicate, stale or inapplicable untyped review on line {number}"
                )
            check = item["isolated_check"] or ""
            if item["review_group"] not in _REVIEW_GROUPS or (
                not check
                or check.strip() != check
                or len(check.splitlines()) != 1
                or check.startswith(("+", "-", "@", "="))
            ):
                raise ValueError(f"Invalid untyped review on line {number}")
            result[key(record)] = {"group": item["review_group"], "check": check}
    if pending:
        raise ValueError(f"Missing untyped review for {next(iter(pending))[2]}")
    return result


def report(matrix, rows):
    counts = {p: Counter() for p in PLATFORMS}
    groups = {}
    for row in rows:
        p = row["platform"]
        c = counts[p]
        c["examples"] += 1
        typed = row["round_trip"] == "yes"
        groups.setdefault((p, row["feature"]), set()).add(typed)
        if row["offline_pass"] == "yes":
            c["pass"] += 1
        elif typed:
            c["flagged"] += 1
        elif row["special_handling"]:
            c["special"] += 1
        else:
            c["untyped"] += 1
    for row in matrix:
        p = row["platform"]
        if row["lab_plan"] in {"N", "-"}:
            continue
        grades = groups.get((p, row["feature"]), set())
        counts[p]["missing"] += not grades
        counts[p]["mixed"] += len(grades) == 2
    lines = [
        "# Configuration variations by platform",
        "",
        "[Every primary example](case-review.csv) · [Feature matrix](matrix.csv) · [Lab evidence and remaining work](qualification.md)",
        "",
        "Each example appears once. The four outcome columns partition the examples. The last two columns count platform and feature combinations in the working set.",
        "",
        "| Profile | Examples | Offline pass | Typed with flags | Separate artifact | Other untyped | Mixed round trips | Missing example |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for p, c in [*counts.items(), ("Total", sum(counts.values(), Counter()))]:
        label = p if p == "Total" else f"[{p}](platforms/{p}.md)"
        columns = ("examples", "pass", "flagged", "special", "untyped", "mixed", "missing")
        lines.append(f"| {label} | " + " | ".join(f"{c[k]:,}" for k in columns) + " |")
    lines += [
        "",
        "An offline pass requires a stable native → model → native → model round trip with no review flags or unresolved references. Each input is checked in isolation. A complete device may supply missing objects. The CSV records only issue and dependency types. Locate the original text by fixture path and ID, then compare its UTF-8 SHA-256 digest.",
        "",
        "Separate artifacts have their own replay check. [Catalyst stack elections](../docs/stack-members.md) retain the command mode and selected family. [Controller policies](../docs/controller-policy.md) use a separate YANG model. Audit site, list and external tag dependencies before activation. IOS XR transactions preserve an explicit commit boundary. [Managed IOS XE sessions](../docs/managed-bootstrap.md) keep staged changes separate from explicit commits. IOS XR administration commands stay outside the router and transaction parsers. Cisco and Arista MACsec templates preserve approved placeholders and block deployment. EOS session openers, NX-OS checkpoint commands and Cisco packet capture setup are checked separately. Ordinary device input checks reject these artifacts by design. Other untyped inputs include partial examples, deliberate negative controls and unsupported syntax.",
        "",
        "Mixed round trips means some examples for a feature round-trip as ordinary device input and others do not. Missing examples include unresolved applicability. Neither column establishes device support. Use the feature matrix for lab planning and read each capture for the exact commands, image and limits. An image observation never transfers to all examples in a family.",
        "",
        "The [untyped review register](untyped-review.csv) records an isolated check for each example outside the ordinary model with no separate handling code. The labels distinguish candidates for research, synthetic values and inputs retained to test rejection. The [context tests](../docs/fragment-context.md) also exercise selected fragments with explicit dependencies. Neither a rejected fragment nor a successful software replay establishes whether a device accepts it.",
        "",
        "Run `make inventory` to rebuild the reports and `python -m tools.case_review --check` to replay the stored cases.",
        "",
    ]
    return "\n".join(lines)


def build(jobs=1, *, platforms=()):
    platforms = frozenset(platforms)
    if not platforms <= set(PLATFORMS):
        raise ValueError("Unknown platform")
    with (INV / "matrix.csv").open() as source:
        matrix = list(csv.DictReader(source))
    rows = list(review(matrix, jobs, platforms=platforms))
    untyped_reviews(rows)
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return {"case-review.csv": out.getvalue(), "case-review.md": report(matrix, rows)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    cli.add_argument(
        "--platform",
        action="append",
        choices=PLATFORMS,
        help="Refresh one platform. Repeat to select more",
    )
    cli.add_argument(
        "--jobs", type=int, choices=range(1, 9), help="Worker processes (default automatic)"
    )
    args = cli.parse_args()
    if args.check and args.platform:
        cli.error("--check cannot be combined with --platform")
    results = build(jobs=args.jobs, platforms=args.platform or ())
    for name, data in results.items():
        path = INV / name
        if args.check:
            if not path.is_file() or path.read_text() != data:
                raise SystemExit(f"Stale inventory/{name}")
        else:
            path.write_text(data)
        print(path.relative_to(BASE))


if __name__ == "__main__":
    main()
