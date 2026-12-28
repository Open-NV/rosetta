#!/usr/bin/env python3
"""Configure an isolated two-way BGP prefix IPv6 policy on a fresh cEOS guest."""

from __future__ import annotations

import re
import sys
import time
from pathlib import Path

PEER_IP = "2001:db8:1::2"
HOSTNAME = "ROSETTA-EOS-BGP-IPV6"
ALLOWED_IN = "2001:db8:110::/64"
DENIED_IN = "2001:db8:111::/64"
ALLOWED_OUT = "2001:db8:210::/64"
DENIED_OUT = "2001:db8:211::/64"

STEPS = [
    ("hostname " + HOSTNAME, "global"),
    ("ip routing", "global"),
    ("ipv6 unicast-routing", "global"),
    ("interface Ethernet1", "interface"),
    ("description LAB-ROSETTA-BGP-IPV6-PEER-LINK", "interface"),
    ("no switchport", "interface"),
    ("ipv6 address 2001:db8:1::1/64", "interface"),
    ("exit", "global"),
    ("ipv6 route " + ALLOWED_OUT + " Null0", "global"),
    ("ipv6 route " + DENIED_OUT + " Null0", "global"),
    ("ipv6 prefix-list LAB-V6-IN", "ipv6-pfx"),
    ("seq 10 permit " + ALLOWED_IN, "ipv6-pfx"),
    ("exit", "global"),
    ("ipv6 prefix-list LAB-V6-OUT", "ipv6-pfx"),
    ("seq 10 permit " + ALLOWED_OUT, "ipv6-pfx"),
    ("exit", "global"),
    ("route-map LAB-V6-IN permit 10", "route-map"),
    ("match ipv6 address prefix-list LAB-V6-IN", "route-map"),
    ("exit", "global"),
    ("route-map LAB-V6-OUT permit 10", "route-map"),
    ("match ipv6 address prefix-list LAB-V6-OUT", "route-map"),
    ("exit", "global"),
    ("router bgp 64512", "bgp"),
    ("router-id 192.0.2.101", "bgp"),
    ("neighbor " + PEER_IP + " remote-as 64513", "bgp"),
    ("address-family ipv6", "bgp-af"),
    ("neighbor " + PEER_IP + " activate", "bgp-af"),
    ("neighbor " + PEER_IP + " route-map LAB-V6-IN in", "bgp-af"),
    ("neighbor " + PEER_IP + " route-map LAB-V6-OUT out", "bgp-af"),
    ("network " + ALLOWED_OUT, "bgp-af"),
    ("network " + DENIED_OUT, "bgp-af"),
    ("end", "exec"),
]
EXPECTED = {command for command, _ in STEPS if command not in {"exit", "end"}}

WITHDRAW_STEPS = [
    ("configure", "global"),
    ("router bgp 64512", "bgp"),
    ("address-family ipv6", "bgp-af"),
    ("no network " + ALLOWED_OUT, "bgp-af"),
    ("end", "exec"),
]


def scoped_readback(output: str, expected: set[str]) -> list[str]:
    """Retain only the exact synthetic configuration lines."""
    return sorted({line.strip() for line in output.splitlines()} & expected)


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: session.py CONTAINER_ID CAPTURE_DIR", file=sys.stderr)
        return 2
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from cli_session import CliPty
    from prepare import check_identity

    cid, capture_dir = sys.argv[1:]
    root = Path(capture_dir)
    root.mkdir(parents=True, exist_ok=True)
    root.chmod(0o700)
    session = None
    stage = "opening privileged CLI"
    try:
        check_identity(cid)
        session = CliPty(cid)
        prompt, _ = session.wait_prompt(timeout=90)
        match = re.fullmatch(r"([A-Za-z0-9_.:-]+)#", prompt)
        if not match:
            raise RuntimeError("unexpected initial CLI level")
        initial_name = match.group(1)
        session.command("terminal length 0", "exec", initial_name)
        status = session.command("show interfaces status", "exec", initial_name)
        ports = re.findall(r"(?m)^\s*Et(?:hernet)?(1(?:/1)?)\s", status)
        if len(ports) != 1:
            raise RuntimeError("no unique Ethernet1 or Ethernet1/1 port")
        port_line = "interface Ethernet" + ports[0]
        steps = [
            (port_line if command == "interface Ethernet1" else command, mode)
            for command, mode in STEPS
        ]
        expected = {
            line.replace("interface Ethernet1", port_line, 1)
            if line == "interface Ethernet1"
            else line
            for line in EXPECTED
        }
        session.command("configure", "global", initial_name)
        candidate = []
        for index, (command, mode) in enumerate(steps, start=1):
            stage = f"applying allowlisted command {index}"
            for attempt in range(7):
                try:
                    session.command(command, mode, HOSTNAME)
                    candidate.append(command)
                    break
                except RuntimeError as exc:
                    if (
                        command not in {"ip routing", "ipv6 unicast-routing"}
                        or "unavailable command" not in str(exc).lower()
                    ):
                        raise
                    if attempt == 6:
                        raise
                    time.sleep(15)
        stage = "checking exact running-config subset"
        running = session.command("show running-config", "exec", HOSTNAME)
        readback = scoped_readback(running, expected)
        if expected != set(readback):
            raise RuntimeError("allowlisted IPv6 policy readback did not match exactly")
        (root / "candidate.txt").write_text("\n".join(candidate) + "\n")
        (root / "verified-lines.txt").write_text("\n".join(sorted(readback)) + "\n")
        for path in (root / "candidate.txt", root / "verified-lines.txt"):
            path.chmod(0o600)
        print("EOS synthetic BGP IPv6 policy configuration matched its allowlist.")
        return 0
    except Exception as exc:
        safe = (
            str(exc)
            if isinstance(exc, (RuntimeError, ValueError, TimeoutError))
            else type(exc).__name__
        )
        print(f"EOS BGP IPv6 policy setup failed during {stage}: {safe}", file=sys.stderr)
        return 124 if isinstance(exc, TimeoutError) else 1
    finally:
        if session is not None:
            session.close()


if __name__ == "__main__":
    raise SystemExit(main())
