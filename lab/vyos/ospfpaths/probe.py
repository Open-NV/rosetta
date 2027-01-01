#!/usr/bin/env python3
"""Bounded VyOS OSPFv2 maximum-paths configuration and readback probe."""

from __future__ import annotations

import re
import subprocess
import time

if __package__:
    from lab.vyos.pref64 import probe as fixed
else:
    import fixed

PROCESS = "set protocols ospf parameters router-id 192.0.2.27"
PATHS = "set protocols ospf maximum-paths"
STAGES = (2, 1, 4, 64)


def apply(commands):
    script = [
        "unset HISTFILE",
        "set +o history",
        "source /opt/vyatta/etc/functions/script-template",
        "configure || exit 20",
        *(line + " || exit 21" for line in commands),
        "commit || exit 22",
        "printf '\\nROSETTA_COMMITTED\\n'",
        "exit",
    ]
    output = fixed.run(
        ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"],
        "configure",
        stdin=("\n".join(script) + "\n").encode("ascii"),
        timeout=100,
    )
    if "ROSETTA_COMMITTED" not in output:
        raise fixed.Failed("commit")


def frr_maximum_paths():
    """Return only a bounded OSPF limit from a stanza with the test router ID."""
    try:
        output = fixed.run(["vtysh", "-c", "show running-config"], "readback", timeout=20)
    except (fixed.Failed, OSError, subprocess.SubprocessError):
        return "unavailable"
    selected = []
    inside = False
    for line in output.splitlines():
        if not line.startswith(" "):
            inside = line == "router ospf"
        elif inside:
            selected.append(line.strip())
    if selected.count("ospf router-id 192.0.2.27") != 1:
        return "unavailable"
    caps = [x for x in selected if x.startswith("maximum-paths")]
    if not caps:
        return "absent"
    if len(caps) != 1 or not re.fullmatch("maximum-paths [1-9][0-9]{0,2}", caps[0]):
        return "other"
    return caps[0].split()[-1]


def run():
    initial = fixed.verify_preflight(paired=True)
    if not initial or any(row[:3] == ("set", "protocols", "ospf") for row in initial):
        raise fixed.Failed("baseline")
    baseline = [row for row in initial if row != ("set", "protocols")]
    for count in (*STAGES, None):
        change = f"{PATHS} {count}" if count else "delete protocols ospf maximum-paths"
        apply([PROCESS, change] if count == STAGES[0] else [change])
        extra = fixed.rows(PROCESS + ("\n" + change if count else ""))
        match = sorted(baseline + extra) == sorted(fixed.read_config())
        stage = str(count or "implicit")
        configured = (str(count) if count else "absent") if match else "other"
        for i in range(3):
            time.sleep(1)
            value = frr_maximum_paths()
            if value == configured:
                break
        print(f"OSPF_PATHS stage={stage} configured={configured} frr={value}", flush=True)
        if not match:
            raise fixed.Failed("readback")

    apply(["delete protocols ospf"])
    returned = sorted(fixed.read_config())
    restored = "other"
    if returned == sorted(initial):
        restored = "baseline"
    elif returned == sorted(baseline + [("set", "protocols")]):
        restored = "empty-parent"
    print(f"OSPF_PATHS stage=restored configured={restored} frr=not-queried", flush=True)


def main():
    print("\nROSETTA_STARTED", flush=True)
    try:
        run()
    except fixed.Failed as exc:
        print(f"OSPF_PATHS_FAILED {exc.reason}", flush=True)
        return 1
    except subprocess.SubprocessError:
        print("OSPF_PATHS_FAILED control", flush=True)
        return 1
    except Exception:
        print("OSPF_PATHS_FAILED internal", flush=True)
        return 1
    print("OSPF_PATHS_DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
