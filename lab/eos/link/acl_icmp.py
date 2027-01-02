"""Compare cold IPv6 resolution and routed traffic under translated egress rules."""

import json
import re
import subprocess
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, CampaignError, verify_owned_container
from lab.eos.link import acl, acl_frames, acl_traffic, icmp_frames
from lab.eos.static_paths import probe, traffic
from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

SOURCE = Path(__file__).resolve().parents[3] / "fixtures/devices/acl/icmpv6"
NEIGHBORS = ("40 permit icmpv6 any any 135", "50 permit icmpv6 any any 136")
DENY_NEIGHBORS = tuple(line.replace("permit", "deny") for line in NEIGHBORS)
FIXED = (
    acl.ACL6,
    "10 permit udp host 2001:db8:1::53 any eq 5300",
    "30 permit icmpv6 any any 2 0",
    *NEIGHBORS,
    "60 permit icmpv6 any any 1 4",
    "70 permit icmpv6 any any 128",
    "90 deny ipv6 any any",
    acl.PORT,
    acl.MARKER,
    acl.ATTACH6,
)


def translated():
    source = (SOURCE / "iosxe.cfg").read_text()
    data = to_openconfig(parse("iosxe", source), platform="iosxe")
    model = from_openconfig(data, platform="eos", interface_map={"GigabitEthernet1": "Ethernet1"})
    raw = translate("eos", model)
    lines = tuple(s.strip() for s in raw.splitlines() if s.strip() not in ("", "!"))
    if lines != FIXED or raw != (SOURCE / "eos.cfg").read_text():
        raise CampaignError("unexpected ICMPv6 translation")
    return lines


def intended(phase):
    if phase not in icmp_frames.PHASES:
        raise ValueError("unknown phase")
    if phase == "unbound":
        return ()
    if phase in {"restricted", "removed"}:
        return tuple(line for line in FIXED if line not in NEIGHBORS)
    if phase == "explicit-deny":
        return tuple(
            line.replace("permit", "deny") if line in NEIGHBORS else line for line in FIXED
        )
    return FIXED[:-1] if phase == "detached" else FIXED


def selected(text, phase):
    """Keep only the two test stanzas. Compare aliases using the portable model."""
    lines, sections = [], set()
    context = None
    routed = False
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if not raw[0].isspace():
            context = line
            if line in (acl.ACL6, acl.PORT):
                if line in sections:
                    raise CampaignError("duplicate section")
                sections.add(line)
                if line != acl.PORT or phase != "unbound":
                    lines.append(line)
            elif line.startswith(("ip access-list ", "ipv6 access-list ")):
                raise CampaignError("unexpected ACL")
        elif context == acl.ACL6:
            lines.append(" " + line)
        elif context == acl.PORT and line == acl.NO_SWITCHPORT:
            routed = True
        elif (
            "access-group" in line
            or "traffic-filter" in line
            or (context == acl.PORT and line.startswith("description"))
        ):
            if context != acl.PORT or line not in (acl.MARKER, acl.ATTACH6):
                raise CampaignError("unexpected port configuration")
            lines.append(" " + line)
    if not routed:
        raise CampaignError("missing routed port")
    expected = intended(phase)
    if not expected:
        if lines:
            raise CampaignError("unexpected initial binding or rule")
        return ""
    config = "\n".join(lines) + "\n"
    want = "\n".join(s if s in (acl.PORT, acl.ACL6) else " " + s for s in expected) + "\n"
    if to_openconfig(parse("eos", config), platform="eos") != to_openconfig(
        parse("eos", want), platform="eos"
    ):
        raise CampaignError("ACL readback changed the policy")
    return config


def measure(cid, stage):
    verify_owned_container(cid)
    directory = "/tmp/rosetta-icmpv6"
    if stage == 0:
        subprocess.run(["docker", "exec", cid, "mkdir", "-m700", directory], check=True, timeout=10)
        for module in (icmp_frames, acl_frames, traffic):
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
                    f"{directory}/{path.name}",
                ],
                input=path.read_bytes(),
                check=True,
                timeout=12,
            )
    output = subprocess.check_output(
        [
            "docker",
            "exec",
            cid,
            *probe.PEER_NS,
            "python3",
            "-I",
            f"{directory}/icmp_frames.py",
            str(stage),
        ],
        text=True,
        timeout=30,
    )
    result = json.loads(output)
    validate(result, stage)
    return result


def validate(row, stage):
    keys = {"counts", "duplicates", "drops", "fresh", "solicitations"}
    if row.keys() != keys or row["fresh"] != f"2001:db8:2::{20 + stage}":
        raise ValueError("unexpected measurement")
    if row["counts"].keys() != {name for name, _, _ in icmp_frames.CASES} | {"new-neighbor"}:
        raise ValueError("unexpected probes")
    for key in ("duplicates", "drops", "solicitations"):
        if type(row[key]) is not int or row[key] < 0:
            raise ValueError("invalid counter")
    for n in row["counts"].values():
        if type(n) is not int or not 0 <= n <= icmp_frames.REPEATS:
            raise ValueError("invalid delivery count")


def run(cid, out):
    if not re.fullmatch(r"[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("expected isolated guest and new capture")
    verify_owned_container(cid)
    commands = translated()
    edits = {
        "restricted": tuple(s for s in commands if s not in NEIGHBORS),
        "neighbors": (acl.ACL6, *NEIGHBORS),
        "removed": (acl.ACL6, "no 40", "no 50"),
        "explicit-deny": (acl.ACL6, *DENY_NEIGHBORS),
        "reapplied": (acl.ACL6, "no 40", "no 50", *NEIGHBORS),
        "detached": (acl.PORT, "no " + acl.ATTACH6),
    }
    report = {"complete": False, "network_mode": "none", "phases": {}}
    cli = CampaignCli(cid, time.monotonic() + 310)
    try:
        acl_traffic.prepare_peers(cid)
        cli.command("terminal length 0", "exec")
        cli.command("configure", "global")
        for command, mode in acl_traffic.ROUTING_SETUP:
            cli.command(command, mode)
        cli.command("end", "exec")
        time.sleep(1)
        for stage, phase in enumerate(icmp_frames.PHASES):
            if phase in edits:
                cli.command("configure", "global")
                acl_traffic._apply(cli, edits[phase])
                cli.command("end", "exec")
            else:
                acl_traffic._warm_neighbors(cli)
            time.sleep(1)
            row = report["phases"][phase] = {}
            row["selected"] = selected(cli.command("show running-config", "exec"), phase)
            row["traffic"] = measure(cid, stage)
        report["complete"] = True
    finally:
        cli.close()
        with out.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
