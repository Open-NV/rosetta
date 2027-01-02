"""Compare the same four UDP flows before, during and after static EOS NAT."""

import json
import re
import subprocess
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, filter_readback, verify_owned_container
from lab.eos.link import acl_frames, acl_traffic, nat_frames
from lab.eos.static_paths import traffic
from lab.eos.static_paths.probe import PEER_NS
from opennv_rosetta import parse, translate

SOURCE = Path(__file__).with_name("nat-static.cfg")
GUEST = "/tmp/rosetta-nat-peer"
RULES = (
    "ip nat source static 192.0.2.53 198.51.100.53",
    "ip nat destination static 192.0.2.55 5300 192.0.2.56 53 protocol udp",
)


def active_rules(phase):
    if phase == "configured":
        return RULES
    if phase == "source-only":
        return RULES[:1]
    if phase == "destination-only":
        return RULES[1:]
    return ()


def expected(phase):
    if phase not in nat_frames.EXTENDED:
        raise ValueError("Unknown static NAT stage")
    return [
        line
        for line in SOURCE.read_text().splitlines()
        if line != "!" and (line.strip() in active_rules(phase) or line.strip() not in RULES)
    ]


def selected(text, phase):
    want = expected(phase)
    present, missing = filter_readback(text, want)
    rules = [s.strip() for s in text.splitlines() if s.strip().startswith("ip nat ")]
    if missing or sorted(present) != sorted(want) or sorted(rules) != sorted(active_rules(phase)):
        raise ValueError("Missing or unexpected NAT or routing configuration")
    return present


def compare(report, phases=nat_frames.EXTENDED):
    differences = {}
    if (
        set(report) != {"network_mode", "rounds", "complete"}
        or report["network_mode"] != "none"
        or report["complete"] is not True
    ):
        raise ValueError("Incomplete isolated EOS trial")
    for phase, row in zip(phases, report["rounds"], strict=True):
        if set(row) != {"phase", "selected", "traffic"} or row["phase"] != phase:
            raise ValueError("Unexpected order or incomplete observations")
        text = "\n".join(row["selected"]) + "\n"
        if selected(text, phase) != row["selected"] or parse("eos", text) != parse(
            "eos", "\n".join(expected(phase)) + "\n"
        ):
            raise ValueError("Different configuration on the routed interface")
        differences[phase] = nat_frames.mismatches(phase, row["traffic"])
    return differences


def check(report, phases=nat_frames.EXTENDED):
    differences = compare(report, phases)
    if any(differences.values()):
        raise ValueError(
            "Unexpected UDP deliveries in " + ", ".join(p for p, n in differences.items() if n)
        )


def prepare(cid):
    acl_traffic.prepare_peers(cid)
    subprocess.run(
        [
            "docker",
            "exec",
            cid,
            *PEER_NS,
            "sh",
            "-ec",
            "for n in 54 55 56; do ip addr add 192.0.2.$n/24 dev labdata0; done",
        ],
        check=True,
        timeout=15,
    )
    subprocess.run(["docker", "exec", cid, "mkdir", "-m700", GUEST], check=True, timeout=10)
    for module in (nat_frames, traffic, acl_frames):
        path = Path(module.__file__)
        subprocess.run(
            [
                "docker",
                "exec",
                "-i",
                cid,
                "sh",
                "-ec",
                'umask 077 && cat > "$1"',
                "rosetta",
                f"{GUEST}/{path.name}",
            ],
            input=path.read_bytes(),
            check=True,
            timeout=15,
        )


def measure(cid, phase):
    verify_owned_container(cid)
    result = subprocess.run(
        ["docker", "exec", cid, *PEER_NS, "python3", "-I", f"{GUEST}/nat_frames.py", phase],
        text=True,
        stdout=subprocess.PIPE,
        check=True,
        timeout=60,
    )
    return json.loads(result.stdout)


def run(cid, out):
    if not re.fullmatch(r"[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected a fresh isolated guest")
    verify_owned_container(cid)
    model = parse("eos", SOURCE.read_text())
    if parse("eos", translate("eos", model)) != model:
        raise ValueError("Static NAT candidate changed in translation")
    report = {"network_mode": "none", "rounds": [], "complete": False}
    cli = CampaignCli(cid, time.monotonic() + 320)
    try:
        prepare(cid)
        cli.command("terminal length 0", "exec")
        previous = ()
        for phase in nat_frames.EXTENDED:
            cli.command("configure", "global")
            if phase == "before":
                for command, mode in acl_traffic.ROUTING_SETUP:
                    if not command.startswith("ipv6 "):
                        cli.command(command, mode)
            else:
                cli.command("interface Ethernet2", "interface")
                for rule in previous:
                    cli.command("no " + rule, "interface")
                for rule in active_rules(phase):
                    cli.command(rule, "interface")
            previous = active_rules(phase)
            cli.command("end", "exec")
            time.sleep(2)
            if phase in {"before", "source-only", "destination-only"}:
                for ip in ("192.0.2.53", "192.0.2.54", "192.0.2.55", "192.0.2.56", "198.51.100.10"):
                    cli.command("ping " + ip + " repeat 2 timeout 1", "exec")
            observed = selected(cli.command("show running-config", "exec"), phase)
            row = {"phase": phase, "selected": observed}
            report["rounds"].append(row)
            row["traffic"] = measure(cid, phase)
        report["complete"] = True
    finally:
        cli.close()
        with out.open("x", encoding="utf-8") as file:
            json.dump(report, file, indent=2)
            file.write("\n")
    check(report)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    if sys.argv[1] in ("--replay", "--replay-initial"):
        phases = nat_frames.PHASES if sys.argv[1] == "--replay-initial" else nat_frames.EXTENDED
        counts = compare(json.loads(Path(sys.argv[2]).read_text()), phases)
        for phase, count in counts.items():
            print(f"{phase}  {12 - count} of 12 probes matched")
        raise SystemExit(int(any(counts.values())))
    else:
        run(sys.argv[1], Path(sys.argv[2]))
