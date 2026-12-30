"""Audit archived cEOS case reports without running a guest or printing configuration values."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path

from lab.eos.campaign.run import expected_scopes
from lab.eos.campaign.validate_report import validate_report
from opennv_rosetta import check_device

ROOT = Path(__file__).resolve().parents[1]
EOS = ROOT / "fixtures/captures/eos"
# The first six reports predate the current campaign manifest. The QinQ
# envelope includes additional fields checked in test_eos_carrier_lab.py.
HISTORY = {f"campaign/trial-{i}.json" for i in range(1, 7)}
PACKET = "qinq/trial-1.json"
STATUSES = ("passed", "cli_rejected", "prompt_mismatch", "readback_mismatch")
COMPARISONS = ("identical", "equivalent-model", "different", "unavailable")


def _require(condition, record):
    if not condition:
        raise ValueError(f"Inconsistent cEOS evidence in {record}")


def _native(lines):
    if any(line.startswith(" ") for line in lines):
        return "\n".join(lines) + "\n"
    # Earlier one-level campaigns recorded scoped lines with indentation stripped.
    return "".join(
        ("   " if parent else "") + line + "\n" for parent, line in expected_scopes(lines)
    )


def inspect_case(case, record):
    """Classify a selected-line check. Only replay matches with every command accepted."""
    expected = case["expected_readback"]
    seen = case["readback"]
    _require(expected and len(set(seen)) == len(seen) and set(seen) <= set(expected), record)
    _require([s for s in expected if s not in seen] == case["missing"], record)
    commands = [item["status"] for item in case["commands"]]
    cli = case["cli_status"]
    if cli == "accepted":
        _require(commands and all(s == "accepted" for s in commands), record)
        label = "readback_mismatch" if case["missing"] else "passed"
    else:
        _require(cli in {"cli_rejected", "unexpected_prompt"} and cli in commands, record)
        label = "cli_rejected" if cli == "cli_rejected" else "prompt_mismatch"
    _require(label == case["status"], record)
    entry = {"id": case["id"], "status": label}
    if label == "passed":
        result = check_device("eos", _native(expected), readback=_native(seen))
        _require(result.comparison in COMPARISONS, record)
        entry.update(comparison=result.comparison, offline_pass=result.passed_offline_checks)
    return entry


def reports():
    """Check plan membership when the original manifest is still available."""
    for path in sorted(EOS.rglob("*.json")):
        raw = path.read_bytes()
        doc = json.loads(raw)
        record = path.relative_to(EOS).as_posix()
        if path.match("source-guard/trial-*/observations.json"):
            # Diagnostic snapshots include staged prerequisites, incomplete
            # attempts and withdrawals. They are not independent CLI cases.
            meta = json.loads(path.with_name("provenance.json").read_bytes())
            _require(
                isinstance(doc, dict)
                and isinstance(doc.get("cases"), dict)
                and "dhcp_snooping" in doc["cases"]
                and meta.get("platform") == "eos"
                and meta.get("container", {}).get("network") == "none"
                and meta.get("removed") is True
                and meta.get("exit_status") in (0, 1)
                and doc.get("complete") is (meta["exit_status"] == 0)
                and doc.get("plan_sha256")
                and doc["plan_sha256"] == meta.get("plan_sha256")
                and meta.get("artifact_sha256")
                == {"observations.json": hashlib.sha256(raw).hexdigest()},
                record,
            )
            continue
        if not isinstance(doc, dict) or "cases" not in doc:
            continue
        if path.match("isis/passive/trial-*/observations.json"):
            # Peer transitions reference a campaign baseline but are not CLI cases.
            # The capture tests replay each peer's state machine separately.
            baseline = path.with_name("baseline.json").read_bytes()
            _require(
                doc.get("case_set_id") == "eos-isis-passive-peer-v1"
                and doc.get("network_mode") == "none"
                and doc.get("raw_cli_retained") is False
                and doc.get("data_forwarding_asserted") is False
                and doc.get("source_case_set_id") == json.loads(baseline)["case_set_id"]
                and doc.get("config_sha256") == hashlib.sha256(baseline).hexdigest(),
                record,
            )
            continue
        _require(
            doc.get("network_mode") == "none" and doc.get("raw_cli_output_retained") is False,
            record,
        )
        cases = doc["cases"]
        _require(cases and len(cases) == len({c["id"] for c in cases}), record)
        if record in HISTORY:
            method = "historical"
        elif record == PACKET:
            method = "packet-extended"
            _require(doc["frames"]["status"] == "passed", record)
        else:
            method = "current-plan"
            checked = validate_report(path)
            _require(
                [(c["id"], c["status"]) for c in cases] == [(r[0], r[1]) for r in checked], record
            )
        rows = [inspect_case(c, record) for c in cases]
        overall = "passed" if all(r["status"] == "passed" for r in rows) else "mismatches"
        _require(doc["overall_status"] == overall, record)
        yield {
            "record": record,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "plan_check": method,
            "cases": rows,
        }


def summary(records):
    rows = [case for record in records for case in record["cases"]]
    return {
        "reports": dict(Counter(r["plan_check"] for r in records)),
        "checks": len(rows),
        "status": dict(Counter(c["status"] for c in rows)),
        "comparison": dict(Counter(c["comparison"] for c in rows if "comparison" in c)),
        "offline_pass": sum(c.get("offline_pass", False) for c in rows),
    }


def ledger(records):
    stream = io.StringIO()
    writer = csv.writer(stream, delimiter="|", lineterminator="\n")
    writer.writerow(
        [
            "record",
            "sha256",
            "plan_check",
            *STATUSES,
            *COMPARISONS,
            "offline_pass",
            "unmatched_fragments",
        ]
    )
    for report in records:
        totals = summary([report])
        gaps = [
            c["id"] for c in report["cases"] if c.get("comparison") in {"different", "unavailable"}
        ]
        writer.writerow(
            [
                report["record"],
                report["sha256"],
                report["plan_check"],
                *(totals["status"].get(k, 0) for k in STATUSES),
                *(totals["comparison"].get(k, 0) for k in COMPARISONS),
                totals["offline_pass"],
                " ".join(gaps),
            ]
        )
    return stream.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument(
        "--details",
        action="store_true",
        help="Include record paths, hashes, case IDs and outcomes.",
    )
    options.add_argument(
        "--ledger", action="store_true", help="Print the per-trial ledger for review."
    )
    args = parser.parse_args()
    records = list(reports())
    if args.ledger:
        print(ledger(records), end="")
        return
    result = {"totals": summary(records)}
    if args.details:
        result["trials"] = records
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
