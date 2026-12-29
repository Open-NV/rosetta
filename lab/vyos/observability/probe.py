"""Commit and read back a bounded VyOS observability configuration sample."""

from __future__ import annotations

import json
import os
import shlex
import sys
from pathlib import Path

if __package__:
    from ..forwarding import probe as fixed
else:
    import fixed

CANDIDATE = """set system login banner pre-login 'Authorized lab configuration only.'
set system time-zone Etc/UTC
set system flow-accounting netflow interface eth0
set system flow-accounting netflow server 192.0.2.240 port 4739
set system flow-accounting netflow version 9
set system frr bmp
"""
IPFIX = """set system login banner pre-login 'Isolated observation lab.'
set system login banner post-login 'Test session established.'
set system time-zone Etc/UTC
set system flow-accounting netflow interface eth0
set system flow-accounting netflow interface eth1
set system flow-accounting netflow server 192.0.2.240 port 4739
set system flow-accounting netflow server 2001:db8:100::10 port 4740
set system flow-accounting netflow version 10
set system flow-accounting netflow active-timeout 1800
set system flow-accounting netflow inactive-timeout 15
set system flow-accounting netflow sampling-rate 1000
"""
FAILURES = {"preflight", "isolation", "configure", "commit", "show", "readback", "internal"}
Failed = fixed.Failed
run = fixed.run


def preflight():
    if (
        os.geteuid() != 0
        or Path(sys.argv[0]).resolve() != Path("/run/rosetta.py")
        or not Path("/opt/vyatta/etc/functions/script-template").is_file()
        or not any(
            line.split()[1:3] == ["/run", "tmpfs"]
            for line in Path("/proc/mounts").read_text().splitlines()
        )
    ):
        raise Failed("preflight")
    fixed.verify_topology(
        json.loads(run(["ip", "-j", "link", "show"], "isolation")),
        json.loads(run(["ip", "-4", "-j", "route", "show", "default"], "isolation"))
        + json.loads(run(["ip", "-6", "-j", "route", "show", "default"], "isolation")),
        run(["ip", "netns", "list"], "isolation"),
    )


def _tokens(line):
    lexer = shlex.shlex(line, posix=False)
    lexer.whitespace_split = True
    lexer.commenters = ""
    return list(lexer)


def encode_readback(lines, *, ipfix=False):
    """Return exact token quote positions for only the four tested scopes."""
    plan = IPFIX if ipfix else CANDIDATE
    expected = {tuple(shlex.split(line)): i for i, line in enumerate(plan.splitlines())}
    seen = {}
    scopes = (
        "set system login banner ",
        "set system time-zone ",
        "set system flow-accounting ",
        "set system frr bmp",
    )
    for line in lines:
        if not line.startswith(scopes):
            continue
        try:
            raw = _tokens(line)
            words = tuple(
                token[1:-1]
                if len(token) >= 2 and token[0] == token[-1] and token[0] in "'\""
                else token
                for token in raw
            )
        except (ValueError, IndexError):
            raise Failed("readback") from None
        if words not in expected or len(raw) != len(words):
            raise Failed("readback")
        index = expected[words]
        if index in seen:
            raise Failed("readback")
        mask = 0
        for pos, (raw_token, word) in enumerate(zip(raw, words, strict=True)):
            if raw_token == word:
                continue
            if raw_token != "'" + word + "'":
                raise Failed("readback")
            mask |= 1 << pos
        seen[index] = mask
    if len(seen) != len(expected):
        raise Failed("readback")
    return ",".join(str(seen[n]) for n in range(len(expected)))


def configure(ipfix):
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    init = ["unset HISTFILE", "set +o history", "source /opt/vyatta/etc/functions/script-template"]
    script = [
        *init,
        "configure || exit 20",
        *(line + " || exit 21" for line in (IPFIX if ipfix else CANDIDATE).splitlines()),
        "printf '\\nROSETTA_SET_OK\\n'",
        "commit || exit 22",
        "printf '\\nROSETTA_COMMITTED\\n'",
        "exit",
    ]
    response = run(launch, "configure", ("\n".join(script) + "\n").encode("ascii"), 120)
    if "ROSETTA_SET_OK" not in response:
        raise Failed("configure")
    print("\nROSETTA_OBSERVABILITY set-ok", flush=True)
    if "ROSETTA_COMMITTED" not in response:
        raise Failed("commit")
    print("\nROSETTA_OBSERVABILITY committed", flush=True)
    output = run(
        launch,
        "show",
        ("\n".join(init + ["run show configuration commands"]) + "\n").encode("ascii"),
        40,
    )
    return encode_readback(output.splitlines(), ipfix=ipfix)


def main(*, ipfix=False):
    print("\nROSETTA_STARTED", flush=True)
    failure = None
    try:
        preflight()
        print("\nROSETTA_OBSERVABILITY preflight", flush=True)
        mask = configure(ipfix)
        print("\nROSETTA_OBSERVABILITY readback " + mask, flush=True)
    except Failed as exc:
        failure = str(exc) if str(exc) in FAILURES else "internal"
    except Exception:
        failure = "internal"
    print("\nROSETTA_OBSERVABILITY " + ("fail " + failure if failure else "complete"), flush=True)
    return int(bool(failure))


if __name__ == "__main__":
    sys.exit(main())
