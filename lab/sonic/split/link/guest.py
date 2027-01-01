"""Exercise a peer configuration change with Ethernet left up on both ends."""

import json
import re
import runpy
import sys
import time
from pathlib import Path


def apply_change(base, lab, filename):
    # A daemon without pending edits can report a no-op during a multi-daemon
    # reload. Accept only this exact note, then require the full scoped readback.
    result = base["command"](
        [
            *lab.ns["blue"],
            "vtysh",
            "--config_dir",
            "/tmp/blue",
            "--vty_socket",
            str(base["ROOT"] / "blue"),
            "-f",
            str(filename),
        ]
    )
    lines = (result.stdout + "\n" + result.stderr).splitlines()
    progress = r"\[\d+\|(?:zebra|mgmtd|isisd|ospf6d)\] (?:sending configuration|done)"
    messages = [
        line
        for line in lines
        if line
        and not re.fullmatch(progress, line)
        and line != "Waiting for children to finish applying config..."
    ]
    base["require"](
        messages
        in ([], ["% Configuration applied with notes:", "No changes found to be committed!"])
    )
    return bool(messages)


def test_link(base, protocol, inputs, changes):
    require = base["require"]
    lab = base["Lab"](protocol, inputs)
    results = []
    try:
        base["preflight"](base["DAEMON"][protocol])
        for step in ("namespace", "interfaces", "daemons", "load"):
            lab.phase = step
            getattr(lab, step)()
        for stage, command, expected, online in changes:
            lab.phase = stage + "-configure"
            note = False
            if command:
                filename = Path("/tmp/modify.cfg")
                filename.write_text(f"interface Ethernet0\n {command}\n!\n", encoding="ascii")
                note = apply_change(base, lab, filename)
            # The pinned isisd suppresses the explicit value 3 on display.
            # Record the actual line set, keep the original input independently.
            lab.source["blue"] = expected.replace(" isis hello-interval 3\n", "")
            lab.phase = stage + "-readback"
            captured = lab.capture()
            lab.phase = stage + "-check"
            measurements = lab.checkpoint(online)
            # Check once more after a second hello opportunity, with carrier still up.
            time.sleep(3.2)
            for side in base["SIDES"]:
                (link,) = json.loads(lab.ip(side, "-j", "link", "show", "dev", "Ethernet0"))
                require(link["operstate"] == "UP" and "LOWER_UP" in link["flags"])
                require(lab.ready(side, online))
            require(captured == lab.capture())
            results.append(
                {
                    "stage": stage,
                    "no_change_note": note,
                    "scoped": captured,
                    "carrier": ["red", "blue"],
                    "measurements": measurements,
                }
            )
        return {"phase": "complete", "results": results}
    except Exception:
        return {"phase": lab.phase, "results": results}
    finally:
        lab.close()


if __name__ == "__main__":
    module = Path("/tmp/peer.py")
    with module.open("x", encoding="ascii") as f:
        f.write(sys.argv[1])
    print(json.dumps(test_link(runpy.run_path(str(module)), *json.loads(sys.argv[2]))))
