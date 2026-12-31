"""Save one translated trunk, change it, and measure the same cEOS guest after restart."""

import hashlib
import io
import json
import re
import subprocess
import sys
import time
import zipfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, CampaignError
from lab.eos.vlan_path import probe as lan
from lab.eos.vlan_restart import unicast

BASE = Path(__file__).resolve().parent
ROLES = {"aa01": "access", "bb02": "uplink", "cc03": "unknown"}
MAC = re.compile(r"\b0200\.0051\.(aa01|bb02|cc03)\b", re.I)
ENTRY = re.compile(
    r"\b(22[0-3])\s+0200\.0051\.(aa01|bb02|cc03)\s+DYNAMIC\s+Et(?:hernet)?([2-7])\b", re.I
)
EXECUTE = """import pathlib, subprocess, sys, tempfile
with tempfile.TemporaryDirectory() as directory:
    path = pathlib.Path(directory) / "traffic.pyz"
    path.write_bytes(sys.stdin.buffer.read())
    subprocess.run([sys.executable, "-I", str(path)], check=True)
"""


def inputs():
    result = lan.inputs()
    for path in (BASE / "probe.py", BASE / "unicast.py"):
        result[str(path.relative_to(BASE.parents[2]))] = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()
    return result


def learned(raw):
    """Keep only the VLAN, role and port for this experiment's three addresses."""
    entries = []
    unmatched = 0
    for line in raw.splitlines():
        if MAC.search(line):
            hit = ENTRY.search(line)
            if hit:
                vlan, role, port = hit.groups()
                entries.append({"vlan": int(vlan), "role": ROLES[role.lower()], "port": int(port)})
            else:
                unmatched += 1
    return {"entries": entries, "unmatched": unmatched}


def check_counts(report):
    if (
        set(report) != {"cases", "anomalies", "sent_per_case"}
        or report["sent_per_case"] != lan.frames.COUNT
        or len(report["cases"]) != len(unicast.ROWS)
    ):
        raise CampaignError("incomplete unicast report")
    if type(report["anomalies"]) is not int or not 0 <= report["anomalies"] <= 65535:
        raise CampaignError("unexpected anomaly count")
    for row, case in zip(report["cases"], unicast.ROWS, strict=True):
        if (
            set(row) != {"kind", "ingress", "tag", "received"}
            or (row["kind"], row["ingress"], row["tag"]) != case
        ):
            raise CampaignError("unexpected unicast case")
        for port, counts in row["received"].items():
            if port not in {str(p) for p in lan.frames.PORTS} or not counts:
                raise CampaignError("unexpected receiver")
            for tag, count in counts.items():
                if (
                    tag not in {str(t) for t in lan.frames.TAGS}
                    or type(count) is not int
                    or not 1 <= count <= lan.frames.COUNT
                ):
                    raise CampaignError("unexpected tag count")
    return report


def matches_plan(report, unsaved):
    """Require every expected copy and no delivery on any other port or tag."""
    native, allowed = (223, {220, 222, 223}) if unsaved else (222, {220, 221, 222})
    check_counts(report)
    for row in report["cases"]:
        expected = {}
        if row["kind"] == "return":
            vlan = row["ingress"] + 218
            port, untagged = ("6", native) if vlan in allowed else ("7", 220)
            expected[port] = {str(0 if vlan == untagged else vlan): lan.frames.COUNT}
        else:
            vlan = row["tag"] or native
            if vlan in allowed:
                expected[str(vlan - 218)] = {"0": lan.frames.COUNT}
                if row["kind"] == "unknown":
                    expected["7"] = {str(0 if vlan == 220 else vlan): lan.frames.COUNT}
        if row["received"] != expected:
            return False
    return report["anomalies"] == 0


def traffic(cid):
    lan.verify(cid)
    payload = io.BytesIO()
    with zipfile.ZipFile(payload, "w") as archive:
        archive.write(lan.WORKER, "frames.py")
        archive.write(BASE / "unicast.py", "__main__.py")
    data = subprocess.run(
        ["docker", "exec", "-i", cid, "python3", "-I", "-c", EXECUTE],
        input=payload.getvalue(),
        capture_output=True,
        timeout=24,
    )
    if data.returncode:
        raise CampaignError("unicast worker failed")
    return check_counts(json.loads(data.stdout))


def startup(raw):
    # Some releases omit 'end' in the saved file. The CLI has returned to its prompt.
    if not raw.strip() or any(line.lstrip().startswith("%") for line in raw.splitlines()):
        raise CampaignError("startup configuration unavailable")
    return lan.project(raw + "\nend\n")


def observe(cid, cli, phase, settle):
    def read():
        return lan.project(cli.command("show running-config", "exec", retries=0))

    def table():
        return learned(cli.command("show mac address-table dynamic", "exec", retries=0))

    phase["running"] = read()
    phase["startup"] = startup(cli.command("show startup-config", "exec", retries=0))
    time.sleep(settle)
    phase["ports"] = lan.status(cli, lan.QUERIES)
    phase["before_learning"] = table()
    phase["traffic"] = traffic(cid)
    phase["after_learning"] = table()
    phase["repeat"] = read()


def started(cid):
    lan.verify(cid)
    return subprocess.run(
        ["docker", "inspect", "--format", "{{.State.StartedAt}}", cid],
        capture_output=True,
        check=True,
        timeout=12,
    ).stdout.strip()


def restart(cid):
    before = started(cid)
    subprocess.run(
        ["docker", "restart", "--time", "20", cid], capture_output=True, check=True, timeout=65
    )
    after = started(cid)
    if not before or not after or before == after:
        raise CampaignError("could not confirm a new boot of the same guest")
    deadline = time.monotonic() + 160
    while time.monotonic() < deadline:
        try:
            ready = subprocess.run(
                ["docker", "exec", cid, "Cli", "-p", "15", "-c", "show version"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=8,
            )
            if not ready.returncode:
                lan.verify(cid)
                return
        except subprocess.TimeoutExpired:
            pass
        time.sleep(4)
    raise CampaignError("switch did not become ready after restart")


def run(cid, path):
    if not re.fullmatch("[0-9a-f]{64}", cid) or path.exists():
        raise CampaignError("expected a new isolated trial")
    lan.verify(cid)
    deadline = time.monotonic() + 565
    phases = {}
    report = {
        "image": lan.IMAGE,
        "started": datetime.now(timezone.utc).isoformat(),
        "inputs": inputs(),
        "phases": phases,
        "restart_observed": False,
        "complete": False,
    }
    try:
        with closing(CampaignCli(cid, deadline)) as cli:
            cli.command("terminal length 0", "exec", retries=0)
            report["before"] = lan.project(cli.command("show running-config", "exec", retries=0))
            if report["before"] != {"settings": {}, "unknown": 0}:
                raise CampaignError("expected fresh switch")
            lan.configure(cli, lan.PLAN["translated"])
            reply = cli.command("copy running-config startup-config", "exec", retries=0)
            report["copy_success_message"] = "success" in reply.lower()
            observe(cid, cli, phases.setdefault("saved", {}), 70)
            lan.verify(cid)
            for name in ("pruned", "native-moved"):
                lan.configure(cli, lan.PLAN[name])
            observe(cid, cli, phases.setdefault("unsaved", {}), 12)
        restart(cid)
        report["restart_observed"] = True
        with closing(CampaignCli(cid, deadline)) as cli:
            cli.command("terminal length 0", "exec", retries=0)
            observe(cid, cli, phases.setdefault("restarted", {}), 70)
        report["traffic_matches_plan"] = all(
            matches_plan(phase["traffic"], name == "unsaved") for name, phase in phases.items()
        )
        report["complete"] = True
        if not report["traffic_matches_plan"]:
            raise CampaignError("unicast differs from plan")
    finally:
        report["finished"] = datetime.now(timezone.utc).isoformat()
        with path.open("x") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    run(sys.argv[1], Path(sys.argv[2]))
