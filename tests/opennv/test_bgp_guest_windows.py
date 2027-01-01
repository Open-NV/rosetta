"""Preserve interrupted attempts and require serial intervals across the BGP lab."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).parents[2]


def test_guest_windows_are_sequential_and_bound_to_recorded_results():
    ledger = json.loads((BASE / "lab/bgp-guest-runs.json").read_text())
    rows = ledger["runs"]
    expected = {
        "iosxe/c8000v-limits/trial-1.json",
        "iosxe/c8000v-limitdefaults/trial-1.json",
        "iosxe/c8000v-limitdefaults/trial-2.json",
        "iosxe/c8000v-limitdefaults/trial-3.json",
        "eos/prefix-boundaries/provenance.json",
        "eos/prefix-boundaries/provenance-2.json",
        "eos/community-selection/provenance.json",
        "sonic/campaigns/sonic-prefix-limits-9/manifest.json",
        "vyos/aflimits/provenance.json",
        "vyos/bgp-limits/trial-1/provenance.json",
        "vyos/bgp-limits/trial-2/provenance.json",
        *(
            f"vyos/bgp-limits/{trial}/provenance.json"
            for trial in ("policy-first", "policy", "policy-boot", "policy-dual")
        ),
        *(
            f"eos/prefix-limits/{trial}/trial.json"
            for trial in (
                "hard-1",
                "count-1",
                "percent-1",
                "percent-2",
                "warning-1",
                "unlimited-1",
                "combined-1",
            )
        ),
        "eos/policy-standard/trial-1.json",
        "eos/policy-extended/trial-1.json",
    }
    assert len(rows) == len(expected)
    assert {r["record"] for r in rows} == {"fixtures/captures/" + name for name in expected}
    previous = None
    for row in rows:
        path = BASE / row["record"]
        assert row["platform"] == row["record"].split("/")[2]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row["record_sha256"]
        result = json.loads(path.read_text())
        if row["platform"] == "sonic":
            assert result["campaign_id"] == "sonic-prefix-limits-9"
            assert result["passed"] == 9 and result["failed"] == 0
        else:
            assert all(result[k] == row[k] for k in ("started_utc", "finished_utc"))
        start, finish = (datetime.fromisoformat(row[k]) for k in ("started_utc", "finished_utc"))
        assert start.tzinfo == finish.tzinfo == timezone.utc and start < finish
        if previous is not None:
            assert previous <= start
        previous = finish
