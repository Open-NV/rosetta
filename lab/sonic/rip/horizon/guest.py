"""Exercise four dual-stack policies in one supervised SONiC VS FRR boot."""

import json
import select
import subprocess
import sys
import time
from pathlib import Path

if __package__:
    from lab.sonic.rip.partner import guest as partner
else:
    import partner

require = partner.require
V4 = "ip rip split-horizon"
V6 = "ipv6 ripng split-horizon"
MODES = {
    "baseline": (),
    "poison4": (V4 + " poisoned-reverse", "no " + V6),
    "poison6": ("no " + V4, V6 + " poisoned-reverse"),
    "restored": (V4, V6),
}
ALLOWED = {cmd for lines in MODES.values() for cmd in lines}


def project(text, base):
    """Only the selected port and candidate routing statements may be captured."""
    port = None
    lines = []
    for raw in text.splitlines():
        cmd = raw.strip()
        if not raw or cmd.startswith("!") or cmd == "exit":
            port = None
        elif raw == cmd:
            port = cmd if cmd.startswith("interface ") else None
        if "split-horizon" in cmd:
            require(port == "interface Ethernet0" and cmd in ALLOWED and cmd not in lines)
            lines.append(cmd)
    captured = partner.project(text, base)
    return (
        "interface Ethernet0\n" + "".join(" " + c + "\n" for c in lines) + "!\n" if lines else ""
    ) + captured


def event(peer, action):
    peer.stdin.write(action + "\n")
    peer.stdin.flush()
    require(select.select([peer.stdout], [], [], 22)[0])
    return json.loads(peer.stdout.readline(1024))


def main():
    children = []
    step = "isolation"
    phases = {}
    try:
        base, peer_code = sys.argv[1:]
        partner.preflight()
        step = "peer"
        peer = subprocess.Popen(
            ["unshare", "--net", "/usr/bin/python3", "-I", "-c", peer_code],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        children.append(peer)
        partner.provision(peer)
        step = "daemons"
        partner.start_daemons(children)
        step = "configure"
        with Path("/tmp/horizon.cfg").open("x", encoding="ascii") as f:
            f.write(base)
        partner.run("vtysh", "-f", "/tmp/horizon.cfg")
        time.sleep(2)
        before = partner.routes()
        require(before == 0)
        step = "learn"
        event(peer, "learn")
        for name, commands in MODES.items():
            step = name + "-change"
            notes = 0
            if commands:
                args = ["vtysh", "-c", "configure terminal", "-c", "interface Ethernet0"]
                for cmd in commands:
                    args.extend(["-c", cmd])
                result = subprocess.run(
                    [*args, "-c", "end"], check=True, capture_output=True, text=True, timeout=6
                )
                # A second daemon sometimes reports no changes. Check both actual
                # settings twice and compare the peer observations independently.
                note = "% Configuration applied with notes:\nNo changes found to be committed!\n"
                notes = result.stdout.count(note)
                require(not result.stderr and result.stdout == note * notes and notes <= 4)
            step = name + "-read"
            row = phases[name] = {
                "routes": [partner.routes()],
                "reads": [],
                "no_change_notes": notes,
            }
            row["reads"].append(project(partner.run("vtysh", "-c", "show running-config"), base))
            step = name + "-updates"
            row["metrics"] = event(peer, "sample")
            row["routes"].append(partner.routes())
            row["reads"].append(project(partner.run("vtysh", "-c", "show running-config"), base))
        step = "withdraw"
        event(peer, "withdraw")
        after = partner.routes()
        peer.stdin.write("stop\n")
        peer.stdin.flush()
        require(peer.wait(timeout=5) == 0 and all(p.poll() is None for p in children[1:]))
        return {"phase": "complete", "before": before, "after": after, "phases": phases}
    except Exception as error:
        return {"phase": step, "error": type(error).__name__, "phases": phases}
    finally:
        for child in reversed(children):
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=3)


if __name__ == "__main__":
    print(json.dumps(main()))
