"""Review fixed EOS command completions in an isolated disposable switch."""

from __future__ import annotations

import json
import os
import re
import select
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, CampaignError, verify_owned_container

PATH = "ip route 198.51.100.0/24 192.0.2.1"
GLOBAL = (
    "ip route",
    PATH,
    PATH + " 1",
    PATH + " bfd",
    PATH + " track",
    "ip route static",
    "ip route static bfd",
    "ip static",
    "ip static route",
    "bfd",
    "bfd static",
    "track",
    "track STATIC",
    "router general",
)
PORT = ("bfd", "bfd static", "bfd static neighbor", "bfd static neighbor 192.0.2.1")
EXEC = ("show bfd", "show ip route", "show ip static route")
# Only retain recognized option keywords. Unfiltered help stays in the private log.
OPTIONS = frozenset(
    """
bfd client clients static neighbor register enable disable route ip address tracking track
echo echo-rx-interval min-rx multiplier interval multihop single-hop profile group protocol
name tag egress-vrf distance metric vrf nexthop-group action interface nexthop recursive
state detail peers neighbors ipv4 ipv6 local-address source-interface source-address
auto permanent p2p resolution resolve unicast multicast failure detection session
down up status shutdown local remote liveness monitor routing next-hop rib fib switchover
""".split()
)


def read_options(cli, cmd):
    if cmd not in GLOBAL + PORT + EXEC:
        raise ValueError("unexpected help request")
    fd = cli.pty.master
    os.write(fd, (cmd + " ?").encode("ascii"))
    buf = bytearray()
    end = time.monotonic() + 4
    while time.monotonic() < end and len(buf) < 65536:
        ready, _, _ = select.select([fd], [], [], 0.5 if buf else 2)
        if not ready:
            break
        buf.extend(os.read(fd, 8192))
    os.write(fd, b"\x15\n")
    cli.pty.wait_prompt(10)
    lines = buf.decode("ascii", "replace").replace("\r", "").splitlines()
    words = set()
    for line in lines:
        if line[:1].isspace() and line.strip():
            word = line.split()[0]
            if word in OPTIONS:
                words.add(word)
            if re.fullmatch(r"(?:[a-z][a-z-]{0,31}|<cr>)", word):
                print(cmd, word, flush=True)
    return sorted(words)


def run(cid, output):
    if not re.fullmatch(r"[0-9a-f]{64}", cid) or output.exists():
        raise ValueError("expected immutable guest ID and new report path")
    verify_owned_container(cid)
    report = {}
    cli = CampaignCli(cid, time.monotonic() + 190)
    try:
        cli.command("terminal length 0", "exec")
        report["exec"] = {key: read_options(cli, key) for key in EXEC}
        cli.command("configure", "global")
        report["global"] = {key: read_options(cli, key) for key in GLOBAL}
        cli.command("interface Ethernet2", "interface")
        cli.command("no switchport", "interface")
        cli.command("ip address 192.0.2.2/29", "interface")
        report["interface"] = {key: read_options(cli, key) for key in PORT}
        cli.command("end", "exec")
    finally:
        cli.close()
        with output.open("x", encoding="ascii") as f:
            json.dump(report, f, indent=2)
            f.write("\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    run(sys.argv[1], Path(sys.argv[2]))
