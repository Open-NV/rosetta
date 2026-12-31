"""Exercise one fixed switchport translation on an isolated, disposable cEOS guest."""

import hashlib
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, CampaignError, verify_owned_container
from lab.eos.ethernet_security.probe import status
from lab.eos.vlan_path import frames

BASE = Path(__file__).resolve().parent
SOURCE = (
    BASE.parents[2]
    / "fixtures/captures/sonic/campaigns/sonic-oc-vlan-8/sonic-oc-vlan-xe-mixed.json"
)
IMAGE = "sha256:1ff397acb87dbccfa251f9b8806895066fc8193849ae39bcf23f8ae47815a9dd"
WORKER = BASE / "frames.py"
RENAME = {"Ethernet4": "Ethernet2", "Ethernet8": "Ethernet6"}
TRUNK = "interface Ethernet6"
NATIVE = "switchport trunk native vlan "
ALLOWED = "switchport trunk allowed vlan "


def access(number, vid):
    return (
        f"interface Ethernet{number}",
        "switchport",
        "switchport mode access",
        f"switchport access vlan {vid}",
    )


TRANSLATED = (
    *((f"vlan {vid}", f"name LAB_{vid}") for vid in (220, 221, 222)),
    access(2, 220),
    (TRUNK, "switchport", "switchport mode trunk", NATIVE + "222", ALLOWED + "220-222"),
)
CONTROLS = (
    ("vlan 223", "name LAB_223"),
    access(3, 221),
    access(4, 222),
    access(5, 223),
    (
        "interface Ethernet7",
        "switchport",
        "switchport mode trunk",
        NATIVE + "220",
        ALLOWED + "220-223",
    ),
)
PLAN = {
    "translated": TRANSLATED + CONTROLS,
    "pruned": ((TRUNK, ALLOWED + "remove 221", ALLOWED + "add 223"),),
    "native-moved": ((TRUNK, NATIVE + "223"),),
    "restored": ((TRUNK, NATIVE + "222", ALLOWED + "220-222"),),
}
QUERIES = {
    f"show interfaces Ethernet{n} switchport": {
        "Administrative Mode": r"(?:static )?access|trunk|routed",
        "Operational Mode": r"(?:static )?access|trunk|down|routed",
        "Access Mode VLAN": r"(?:1|22[0-3])(?: \((?:default|vlan1|lab_22[0-3])\))?",
        "Trunking Native Mode VLAN": r"(?:1|22[0-3])(?: \((?:default|vlan1|lab_22[0-3])\))?",
        "Trunking VLANs Enabled": r"(?:22[0-3](?:[-,]22[0-3]){0,3}|all|none)",
    }
    for n in frames.PORTS
}
KNOWN = {root: set(lines) for root, *lines in PLAN["translated"]}
KNOWN[TRUNK].update(
    {NATIVE + "223", ALLOWED + "220,222-223", ALLOWED + "220,222,223", ALLOWED + "220,221,222"}
)
KNOWN["interface Ethernet7"].add(ALLOWED + "220,221,222,223")


def project(raw):
    """Return only the known port and VLAN commands. Count unexpected settings."""
    roots = {}
    root = None
    unknown = 0
    for raw_line in raw.splitlines():
        text = raw_line.strip()
        if text == "end":
            return {"settings": roots, "unknown": unknown}
        if not text or text.startswith("!"):
            continue
        if raw_line == text:
            root = text if text in KNOWN else None
            if root and root.startswith("vlan "):
                roots.setdefault(root, [])
        elif root:
            if text in KNOWN[root]:
                roots.setdefault(root, []).append(text)
            else:
                unknown += 1
    raise CampaignError("incomplete running configuration")


def configure(cli, blocks):
    if blocks not in PLAN.values():
        raise CampaignError("unrecognized test configuration")
    cli.command("configure", "global", retries=0)
    for root, *commands in blocks:
        mode = "vlan" if root.startswith("vlan ") else "interface"
        for line in (root, *commands):
            result = cli.command(line, mode, retries=0)
            if any(t.lstrip().startswith("%") for t in result.splitlines()):
                raise CampaignError("unexpected diagnostic")
        cli.command("exit", "global", retries=0)
    cli.command("end", "exec", retries=0)


def check_counts(result):
    if (
        set(result) != {"cases", "anomalies"}
        or type(result["anomalies"]) is not int
        or not 0 <= result["anomalies"] <= 65535
    ):
        raise CampaignError("invalid counters")
    if len(result["cases"]) != len(frames.CASES):
        raise CampaignError("incomplete traffic report")
    for row, (source, tag) in zip(result["cases"], frames.CASES, strict=True):
        if set(row) != {"port", "tag", "sent", "received"} or [
            row["port"],
            row["tag"],
            row["sent"],
        ] != [source, tag, frames.COUNT]:
            raise CampaignError("invalid test sequence")
        for port, counts in row["received"].items():
            if port not in {str(p) for p in frames.PORTS} or not counts:
                raise CampaignError("invalid receiver")
            for key, value in counts.items():
                if (
                    key not in {str(t) for t in frames.TAGS}
                    or type(value) is not int
                    or not 1 <= value <= frames.COUNT
                ):
                    raise CampaignError("invalid tag count")
    return result


def inputs():
    paths = (
        Path(__file__).resolve(),
        WORKER,
        BASE.parent / "run.sh",
        BASE.parent / "campaign/run.py",
        BASE.parent / "ethernet_security/probe.py",
        SOURCE,
    )
    return {
        str(p.relative_to(BASE.parents[2])): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in paths
    }


def verify(cid):
    verify_owned_container(cid)
    inspected = subprocess.run(
        ["docker", "inspect", cid], capture_output=True, check=True, timeout=15
    )
    row = json.loads(inspected.stdout)[0]
    host = row["HostConfig"]
    if (
        row["Image"] != IMAGE
        or host["Privileged"]
        or host["Binds"]
        or any(item["Type"] != "tmpfs" for item in row["Mounts"])
        or host["PortBindings"]
        or host["NanoCpus"] != 1000000000
        or host["Memory"] != 3 * 1024**3
    ):
        raise CampaignError("expected pinned private cEOS guest")


def run(cid, path):
    if not re.fullmatch("[0-9a-f]{64}", cid) or path.exists():
        raise CampaignError("expected a new isolated trial")
    verify(cid)
    report = {
        "image": IMAGE,
        "started": datetime.now(timezone.utc).isoformat(),
        "inputs": inputs(),
        "phases": {},
        "complete": False,
    }
    cli = CampaignCli(cid, time.monotonic() + 360)
    try:
        cli.command("terminal length 0", "exec", retries=0)

        def read():
            return project(cli.command("show running-config", "exec", retries=0))

        report["before"] = read()
        if report["before"] != {"settings": {}, "unknown": 0}:
            raise CampaignError("expected fresh switch")
        for name, blocks in PLAN.items():
            configure(cli, blocks)
            phase = report["phases"][name] = {"first": read()}
            # Allow normal spanning-tree convergence on the isolated segments.
            time.sleep(70 if name == "translated" else 12)
            phase["ports"] = status(cli, QUERIES)
            verify(cid)
            data = subprocess.run(
                ["docker", "exec", "-i", cid, "python3", "-"],
                input=WORKER.read_bytes(),
                capture_output=True,
                timeout=18,
            )
            if data.returncode:
                raise CampaignError("private frame counter failed")
            phase["traffic"] = check_counts(json.loads(data.stdout))
            phase["repeat"] = read()
        report["complete"] = True
    finally:
        cli.close()
        report["finished"] = datetime.now(timezone.utc).isoformat()
        with path.open("x") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    run(sys.argv[1], Path(sys.argv[2]))
