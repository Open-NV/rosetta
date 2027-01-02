"""Build the maintenance roadmap from a short list of everyday features."""

from __future__ import annotations

import csv
import io
from collections import Counter
from pathlib import Path

if __package__:
    from .research_notes import load as load_notes
else:
    from research_notes import load as load_notes

INVENTORY = Path(__file__).resolve().parents[1] / "inventory"


def areas(path=INVENTORY / "common.psv"):
    with path.open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source, delimiter="|")
        if reader.fieldnames != ["area", "feature"]:
            raise ValueError("Expected area|feature in the common feature list")
        result = {}
        for row in reader:
            if None in row or not row["area"] or not row["feature"] or row["feature"] in result:
                raise ValueError("Missing or duplicate common feature")
            result[row["feature"]] = row["area"]
    if not result:
        raise ValueError("Empty common feature list")
    return result


def select_rows(rows, scope):
    unknown = scope.keys() - {r["feature"] for r in rows}
    if unknown:
        raise ValueError(f"Unknown common features {sorted(unknown)}")
    return [r for r in rows if r["feature"] in scope and r["lab_plan"] not in {"-", "N"}]


def report(gaps):
    scope = areas()
    rows = select_rows(list(csv.DictReader(io.StringIO(gaps))), scope)
    examples = [r for r in rows if r["primary_case"] == "typed fragment"]
    pending = [r for r in rows if r["primary_case"] != "typed fragment"]
    uncertain = [r for r in pending if r["lab_plan"] == "?"]
    missing = [r for r in pending if r["lab_plan"] != "?"]
    readbacks = sum("local-readback" in r["local_observations"].split() for r in rows)
    probes = sum("local-software-forwarding" in r["local_observations"].split() for r in rows)
    with (INVENTORY / "untyped-review.csv").open(encoding="utf-8", newline="") as stream:
        held = Counter(r["review_group"] for r in csv.DictReader(stream) if r["feature"] in scope)
    lines = [
        "# Everyday network changes",
        "",
        "Start with the settings below. Keep existing support for other features. "
        "Revisit specialties when someone can supply a sanitized deployment example or contribute a test.",
        "",
        "## Current priorities",
        "",
        "1. Keep [SNMP link traps and link logging](../docs/interface-logging.md) independent on each port. "
        "Distinguish an explicit override, a reset and an omitted setting.",
        "2. Check Ethernet ports, VLANs, trunks and gateways together with IP addressing and routes.",
        "3. Check BGP peers, address families, route filters and redistribution. Include RIP for partner links.",
        "4. Match VXLAN tunnel endpoints to the intended VLAN and VNI. Check EVPN separately.",
        "5. Verify [NAT direction, ports and overload](../docs/nat44.md) together with access lists. "
        "Check [partner subnet mappings](../docs/nat44.md#translate-a-whole-partner-subnet) in both directions.",
        "",
        "## What is covered",
        "",
        f"The [working list](common.psv) has **{len(scope)} topics**. We count a topic once per operating system. "
        f"**{len(examples)}** combinations have at least one example that Rosetta can read and write. "
        f"**{len(missing)}** need a native example and **{len(uncertain)}** need confirmation that the feature applies.",
        "",
        f"Virtual labs returned at least one saved setting for **{readbacks}** combinations and "
        f"recorded software packet forwarding for **{probes}**. A test can cover a separate routing process "
        "even when the operating system has no native example. "
        "This evidence covers the specific test. "
        "It does not prove every variation, packet forwarding, alert delivery or production readiness.",
        "",
        "| Area | OS and topic pairs with examples | Pairs read back | Topics |",
        "|---|---:|---:|---|",
    ]
    for group in dict.fromkeys(scope.values()):
        entries = [r for r in rows if scope[r["feature"]] == group]
        typed = sum(r["primary_case"] == "typed fragment" for r in entries)
        reads = sum("local-readback" in r["local_observations"].split() for r in entries)
        names = ", ".join(f for f, area in scope.items() if area == group)
        lines.append(f"| {group} | {typed}/{len(entries)} | {reads} | {names} |")
    lines.extend(
        [
            "",
            "## Saved fragments",
            "",
            f"Of the **{sum(held.values())}** [fragments](untyped-review.csv) that cannot be converted alone, "
            f"**{held['retain rejection']}** should still be rejected, **{held['synthetic value']}** "
            f"contain placeholders and **{held['requires review']}** await review. "
            "These counts describe the saved inputs only. New combinations and live behavior still need testing.",
            "",
            "See the [BGP routing tables](../docs/nxos-bgp-vrf.md), [NAT rules](../docs/nat44.md), "
            "[managed service tunnels](../docs/managed-bootstrap.md#service-tunnels-and-controller-commands) "
            "and [SONiC VLAN mappings](../docs/sonic-vxlan.md) for examples and test limits.",
            "",
            "## Open questions",
            "",
            "| OS | Topic | Next check |",
            "|---|---|---|",
        ]
    )
    notes = load_notes()
    for r in missing + uncertain:
        device = r["platform"]
        note = notes.get((device, r["feature"]), {})
        action = note.get("remaining", "Confirm native configuration on the target release.")
        if r["lab_plan"] == "?" and "local-rejection" in r["local_observations"].split():
            action = (
                f"[Tested syntax rejected](../docs/common-platform-limits.md#{device}). {action}"
            )
        elif device == "sonic" and r.get("frr_file_examples"):
            action = f"[Files persisted, services absent](../lab/sonic/split/startup/README.md). {action}"
        elif note.get("source"):
            action += f" [Reference]({note['source']})"
        lines.append(f"| [{device}](platforms/{device}.md) | {r['feature']} | {action} |")
    lines.extend(
        [
            "",
            "## How to test a change",
            "",
            "Run these from a [development checkout](../docs/project-guide.md#try-it-offline). "
            "The first check combines multiple features on each of the eight systems. "
            "The second replays stored configurations for the working list. Both run without Docker.",
            "",
            "~~~sh",
            "python -m pytest -q tests/opennv/test_common_*.py",
            "python -m tools.replay_snippets --common --jobs 3",
            "~~~",
            "",
            "For fast iteration add a platform, for example "
            "`--platform iosxe`. "
            "Use a lab for unanswered behavior, then save a sanitized result for future replays. "
            "Check uncommon settings against a representative production sample before expanding scope.",
            "",
            "[Link notifications](../docs/interface-logging.md) · [Full inventory](README.md) · "
            "[Detailed limits](qualification.md) · [Contribute examples](../README.md#help-test-rosetta-on-real-networks)",
            "",
        ]
    )
    return "\n".join(lines)
