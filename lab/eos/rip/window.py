"""Bounded, observational replay of the conflicting and interface-only plans."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.rip import invoke
from lab.eos.rip.invoke import campaign, peer, prepare


def script():
    base = Path(__file__).with_name("peer_worker.py").read_text()
    observer = Path(__file__).with_name("window_worker.py").read_text()
    # Both sources are fixed in the checkout. Neither includes device input.
    return (
        "import types\nrip=types.ModuleType('rip')\n"
        + f"exec({base!r},rip.__dict__)\n"
        + observer
        + "\nsample(rip)\n"
    )


def selected(table):
    """Return one bit per known /25, only for verified, unique RIP paths."""
    if not isinstance(table, dict) or invoke.REMOTE in table:
        raise peer.CheckError("invalid sampled route set")
    kept = {k: v for k, v in table.items() if k not in invoke.FILTERED_PREFIXES}
    invoke.project(kept, "b")
    flags = []
    for prefix, mode in zip(invoke.FILTERED_PREFIXES, ("a", "b"), strict=True):
        if prefix in table:
            invoke.project({**kept, prefix: table[prefix]}, mode)
        flags.append("1" if prefix in table else "0")
    return "".join(flags)


def observed_exports(reader):
    events = []
    for _ in range(65):
        message = reader.line(5)
        if message == "EVENT completed":
            if len(events) < 2 or events[-1][0] - events[0][0] < 5000:
                raise peer.CheckError("insufficient export observations")
            return events
        match = re.fullmatch(r"LIVE (0|[1-9][0-9]{0,4}) (01|10|11)", message)
        if not match or int(match[1]) > 45000 or (events and int(match[1]) < events[-1][0]):
            raise peer.CheckError("invalid peer observation")
        events.append([int(match[1]), match[2]])
    raise peer.CheckError("too many observations")


def run(cid, folder, mode):
    if mode not in ("b", "c"):
        raise peer.CheckError("unexpected trial")
    name = f"eos-rip-partner-{mode}-v1"
    code, config = campaign.run_campaign(cid, name)
    if code or config is None:
        raise peer.CheckError("RIP configuration readback failed")
    prepare.prepare(cid)
    peer.verify_container(cid)
    time.sleep(15)
    if selected(invoke.read_table(cid)) != "00":
        raise peer.CheckError("nonempty starting table")
    code = script()
    samples = []
    with subprocess.Popen(
        peer.peer_command(cid, code),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdin=subprocess.DEVNULL,
        bufsize=0,
    ) as proc:
        try:
            reader = peer.EventReader(proc)
            for _ in range(5):
                invoke.expect(reader, "pair_sent", 10)
                time.sleep(2)
                samples.append(selected(invoke.read_table(cid)))
            invoke.expect(reader, "pair_withdrawn", 10)
            exports = observed_exports(reader)
            if proc.wait(timeout=5):
                raise peer.CheckError("observer failed")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
    for _ in range(12):
        time.sleep(1)
        if selected(invoke.read_table(cid)) == "00":
            break
    else:
        raise peer.CheckError("withdrawal did not converge")
    passed = samples == ["01"] * 5 and all(row[1] == "01" for row in exports)
    record = {
        "case_set_id": name,
        "observed_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "network_mode": "none",
        "config_sha256": hashlib.sha256(config.read_bytes()).hexdigest(),
        "worker_sha256": hashlib.sha256(code.encode()).hexdigest(),
        "settle_seconds": 15,
        "import_bit_order": list(invoke.FILTERED_PREFIXES),
        "export_bit_order": [invoke.FILTERED_EOS_PREFIXES[k] for k in "ab"],
        "before": "00",
        "selected_after_each_pair": samples,
        "live_exports_elapsed_ms_and_mask": exports,
        "after_withdrawal": "00",
        "expected_mask": "01",
        "passed_policy_check": passed,
        "packet_forwarding_tested": False,
    }
    with (folder / "window.json").open("x") as output:
        json.dump(record, output, indent=2)
        output.write("\n")
    return 0 if passed else 1


def main():
    if len(sys.argv) != 4:
        return 2
    os.umask(0o077)
    try:
        return run(sys.argv[1], Path(sys.argv[2]), sys.argv[3])
    except (
        ValueError,
        OSError,
        subprocess.SubprocessError,
        peer.CheckError,
        prepare.SetupError,
        campaign.CampaignError,
    ) as err:
        print(type(err).__name__, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
