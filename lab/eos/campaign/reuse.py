"""Run compatible readbacks on a single disposable cEOS access switch."""

from __future__ import annotations

import json
import os
import sys
import time
from contextlib import closing
from pathlib import Path

# All of these use the same Ethernet1 access topology in run.sh. Keep traffic
# generators, management changes and tests that restart agents out of this list.
PLANS = {
    "campaign-standard-acl": "eos-standard-acl-v1",
    "campaign-route-metric-2": "eos-route-metric-v2",
    "campaign-pvlan": "eos-pvlan-v1",
    "campaign-rip-filters": "eos-rip-filters-v2",
    "campaign-ospfv3": "eos-ospfv3-v2",
    "campaign-icmp6-neighbors": "eos-icmp6-v3",
    "campaign-prefix-limits-2": "eos-prefix-limits-v2",
    "campaign-pbr": "eos-pbr-v2",
    "campaign-pbr-numbered": "eos-pbr-numbered-v1",
    "campaign-route-metric": "eos-route-metric-v1",
    "campaign-prefix-limits": "eos-prefix-limits-v1",
    "campaign-icmp6": "eos-icmp6-v1",
    "campaign-icmp6-names": "eos-icmp6-v2",
}
SAVE = "copy running-config flash:rosetta-initial.cfg"
RESTORE = "configure replace flash:rosetta-initial.cfg skip-checkpoint"


def plan(names):
    if len(names) < 2 or len(names) != len(set(names)) or set(names) - PLANS.keys():
        raise ValueError("Select distinct cEOS access campaigns from lab/eos/campaign/reuse.py")
    return [PLANS[name] for name in names]


def execute(cid, names, runner):
    case_sets = plan(names)
    runner.verify_owned_container(cid)
    for case_set in case_sets:
        runner.get_case_set(case_set)
    mismatches = []
    deadline = time.monotonic() + runner.RUN_DEADLINE_SECONDS
    with closing(runner.CampaignCli(cid, deadline)) as cli:

        def command(text):
            return cli.command(text, "exec", retries=0)

        command("terminal length 0")
        initial = command("show running-config")
        if not initial.strip() or initial.strip().splitlines()[-1] != "end":
            raise ValueError("Incomplete initial configuration")
        command(SAVE)
        for index, case_set in enumerate(case_sets, 1):
            status, path = runner.run_campaign(cid, case_set)
            if path is None:
                raise ValueError(f"No readback at group {index}")
            if status:
                # A complete report may contain rejected syntax. Preserve the failure,
                # but do not abandon later independent groups once the switch resets.
                if json.loads(path.read_bytes()).get("overall_status") != "mismatches":
                    raise ValueError(f"Readback failed at group {index}")
                mismatches.append(case_set)
            runner.verify_owned_container(cid)
            command(RESTORE)
            if command("show running-config") != initial:
                raise ValueError(f"Initial configuration changed after group {index}")
    return {"case_sets": case_sets, "verified_restores": len(case_sets), "mismatches": mismatches}


def main(cid, *names):
    if os.environ.get("ROSETTA_BATCH_PROFILE") != "eos":
        raise ValueError("Expected an isolated EOS batch")
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from lab.eos.campaign import run

    result = execute(cid, names, run)
    dest = Path(os.environ["ROSETTA_CACHE_DIR"]) / "captures" / "restores.json"
    with dest.open("x", encoding="ascii") as output:
        json.dump(result, output, indent=2)
        output.write("\n")
    return int(bool(result["mismatches"]))


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
