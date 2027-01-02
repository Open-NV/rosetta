"""Check the same per-port overrides in Rosetta, cEOS and two local UDP receivers."""

import json
import re
import subprocess
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import verify_owned_container
from opennv_rosetta import parse, translate

HERE = Path(__file__).resolve().parent
CAMPAIGN = HERE.parent / "campaign" / "interface-events-v1.json"
LOG = "no logging event link-status"
TRAP = "no snmp trap link-change"
OVERRIDES = {"Ethernet1": [LOG, TRAP], "Ethernet2": [TRAP], "Ethernet3": [LOG], "Ethernet4": []}
WINDOW = 5


def commands():
    """Send only exact allowlisted commands after a native -> model -> native round trip."""
    cases = json.loads(CAMPAIGN.read_text())["cases"]
    config = "".join(
        case["expected"][0] + "\n" + "".join(f" {line}\n" for line in case["expected"][2:])
        for case in cases
    )
    rendered = translate("eos", parse("eos", config))
    expected = [
        line
        for name, settings in OVERRIDES.items()
        if settings
        for line in (f"interface {name}", *settings, "!")
    ]
    actual = [line.strip() for line in rendered.splitlines()]
    if actual != expected:
        raise ValueError("unexpected translated interface commands")
    changed = ["exit" if line == "!" else line for line in actual]
    restored = [
        line.replace("no ", "default ", 1) if line in (TRAP, LOG) else line for line in changed
    ]
    return {"before": [], "changed": changed, "restored": restored}


def verify(samples):
    """Require a working positive control in both directions on every transition."""
    all_ports = [1, 2, 3, 4]
    for phase in ("before", "changed", "restored"):
        changed = phase == "changed"
        expected = {
            "settings": OVERRIDES if changed else {key: [] for key in OVERRIDES},
            **{
                state: {
                    "confirmed": all_ports,
                    "snmp": [3, 4] if changed else all_ports,
                    "syslog": [2, 4] if changed else all_ports,
                }
                for state in ("down", "up")
            },
        }
        if json.dumps(samples.get(phase), sort_keys=True) != json.dumps(expected, sort_keys=True):
            raise ValueError(f"unexpected link evidence during {phase}")
    if set(samples) != {"before", "changed", "restored"}:
        raise ValueError("unexpected link trial phases")


def run(cid, destination):
    if not re.fullmatch(r"[0-9a-f]{64}", cid):
        raise ValueError("invalid lab identifier")
    verify_owned_container(cid)
    code = "\n".join((HERE / name).read_text() for name in ("alert_packets.py", "alert_guest.py"))
    code += f"\nprint(json.dumps(measure({commands()!r}, trap, syslog, {WINDOW})))\n"
    result = subprocess.run(
        ["docker", "exec", "-i", cid, "python3", "-I", "-"],
        input=code,
        capture_output=True,
        text=True,
        timeout=210,
    )
    if result.returncode:
        # Report just the line number in the in-memory program, never device output.
        lines = re.findall(r'File "<stdin>", line (\d+)', result.stderr)
        raise RuntimeError(f"link trial failed at guest lines {lines}")
    samples = json.loads(result.stdout)
    verify(samples)
    with destination.open("x") as output:
        json.dump({"seconds_per_transition": WINDOW, "samples": samples}, output, indent=2)
        output.write("\n")


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
