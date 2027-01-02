"""Observe keyless profile retention, operational status and isolated Ethernet delivery."""

import hashlib
import json
import re
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.macsec import portable, probe, status
from lab.eos.stp_live import probe as link
from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

SOURCE = portable.CASES["xe"][1] + "!\ninterface GigabitEthernet1\n macsec\n mka policy LAB\n!\n"
PROFILE = "mac security\n profile LAB\n  cipher aes256-gcm-xpn\n  mka key-server priority 32\n"
BIND = "mac security profile LAB"
TARGET = PROFILE + " !\n!\ninterface Ethernet2\n " + BIND + "\n!\n"
SETUP = (*link.SETUP[:2], (link.PORT, *link.ACCESS), *link.SETUP[3:])
ATTACHED = {"attached": "iosxe", "rebound": "iosxe_sdwan"}
STAGES = ("baseline", "detached", "attached", "unbound", "rebound", "clean")


def candidate(platform):
    data = to_openconfig(parse(platform, SOURCE), platform=platform)
    mapped = from_openconfig(data, platform="eos", interface_map={"GigabitEthernet1": "Ethernet2"})
    if translate("eos", mapped) != TARGET:
        raise ValueError("Unexpected Ethernet policy or port")
    return {"source": SOURCE, "openconfig": data, "target": TARGET}


def select(raw):
    """Export only the allowed LAB profile and a single direct port binding."""
    keep = []
    context = None
    seen = attached = False
    depth = None
    for line in raw.splitlines():
        cmd = line.strip()
        if not cmd or cmd.startswith("!"):
            continue
        if cmd == line:
            context = cmd
            if cmd == link.PORT:
                if seen:
                    raise probe.CampaignError("Duplicate Ethernet2")
                seen = True
        elif context == link.PORT and depth is None:
            depth = len(line) - len(line.lstrip())
        if cmd.startswith(("mac security profile", "no mac security profile")):
            if context != link.PORT or cmd != BIND or attached or line != " " * depth + BIND:
                raise probe.CampaignError("Unexpected MACsec attachment")
            attached = True
        else:
            keep.append(line)
    if not seen:
        raise probe.CampaignError("Expected Ethernet2 in the running configuration")
    profile = probe.select("\n".join(keep), allowed={portable.CIPHER, probe.ANCHOR})
    return profile + ("!\ninterface Ethernet2\n " + BIND + "\n" if attached else "")


def counts(report):
    rows = report["observations"]
    if (
        report.get("complete") is not True
        or list(rows) != list(STAGES)
        or report["candidates"] != {p: candidate(p) for p in ATTACHED.values()}
        or report["peer_sha256"] != hashlib.sha256(link.WORKER.read_bytes()).hexdigest()
    ):
        raise ValueError("Unexpected keyless port experiment")
    passed = 0
    for name, row in rows.items():
        a, b = row["reads"]
        expected = TARGET if name in ATTACHED else PROFILE
        if name in {"baseline", "clean"}:
            expected = ""
        config = a["configuration"]
        passed += int(
            config == b["configuration"]
            and (
                parse("eos", config) == parse("eos", expected)
                if config and expected
                else config == expected
            )
        )
        state = a["status"]
        passed += int(
            state == b["status"]
            and state.get("Secured Interfaces") == "0"
            and set(state) == set(status.FIELDS)
            and all(re.fullmatch(status.FIELDS[k], v, re.I | re.ASCII) for k, v in state.items())
        )
        received = row["received"]
        if len(received) != 3 or not all(type(n) is int and 0 <= n <= 4 for n in received):
            raise ValueError("Invalid delivery counts")
        # A staged profile alone must never count as proof of a secured link.
        # Record clear delivery as a mismatch against the isolation requirement.
        passed += int(received == ([0, 4, 0] if name in ATTACHED else [4, 4, 0]))
    return passed, 3 * len(STAGES)


def collect(cid, cli, report):
    def command(cmd, mode="exec"):
        return cli.command(cmd, mode, retries=0)

    def apply(path):
        command("configure", "global")
        mode = "vlan" if path[0].startswith("vlan ") else "interface"
        try:
            for cmd in path:
                command(cmd, mode)
        finally:
            command("end")

    def sample():
        return {
            "configuration": select(command("show running-config")),
            "status": status.select(command("show mac security status")),
        }

    command("terminal length 0")
    for path in SETUP:
        apply(path)
    for name in STAGES:
        print(name, flush=True)
        if name == "detached":
            block = (probe.ROOT, probe.PROFILE, portable.CIPHER, probe.ANCHOR)
            if probe._send(cli, block) != ["prompt"] * len(block):
                raise probe.CampaignError("Failed to stage the keyless profile")
        if name in ATTACHED:
            rendered = report["candidates"][ATTACHED[name]]["target"]
            apply((link.PORT, rendered.splitlines()[-2].strip()))
        if name in {"unbound", "clean"}:
            apply((link.PORT, "no " + BIND))
        if name == "clean":
            if probe.configure(cli, probe.PLAN["remove"]) != ["prompt", "prompt"]:
                raise probe.CampaignError("Could not remove the profile")
        time.sleep(10 if name == "baseline" else 3)
        before = sample()
        received = link.peer(cid, "test")
        report["observations"][name] = {"reads": [before, sample()], "received": received}
    report["complete"] = True


def run(cid, out):
    if not re.fullmatch("[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected a new isolated lab")
    probe.verify_owned_container(cid)
    report = {
        "complete": False,
        "peer_sha256": hashlib.sha256(link.WORKER.read_bytes()).hexdigest(),
        "candidates": {p: candidate(p) for p in ATTACHED.values()},
        "observations": {},
    }
    cli = probe.CampaignCli(cid, time.monotonic() + 300)
    try:
        collect(cid, cli, report)
    finally:
        cli.close()
        with out.open("x", encoding="ascii") as handle:
            handle.write(json.dumps(report, indent=2) + "\n")
    return counts(report)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    print("Keyless MACsec attachments", run(sys.argv[1], Path(sys.argv[2])))
