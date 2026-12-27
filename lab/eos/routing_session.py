#!/usr/bin/env python3
"""Apply and verify a synthetic cEOS BGP configuration through a private PTY."""

from __future__ import annotations

import re
import sys
import time
from pathlib import Path

from cli_session import CliPty


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: routing_session.py CONTAINER_ID CAPTURE_DIR", file=sys.stderr)
        return 2
    container_id, capture_root = sys.argv[1:]
    capture_dir = Path(capture_root)
    capture_dir.mkdir(parents=True, exist_ok=True)
    capture_dir.chmod(0o700)
    session: CliPty | None = None
    stage = "opening the privileged CLI"
    try:
        session = CliPty(container_id)
        first_prompt, _ = session.wait_prompt(timeout=90)
        name_match = re.fullmatch(r"([A-Za-z0-9_.:-]+)#", first_prompt)
        if not name_match:
            raise RuntimeError("EOS CLI did not start at privileged EXEC level")
        initial_name = name_match.group(1)
        hostname = "ROSETTA-EOS-BGP"

        session.command("terminal length 0", "exec", initial_name)
        status = session.command("show interfaces status", "exec", initial_name)
        ports = re.findall(r"(?m)^\s*Et(?:hernet)?(1(?:/1)?)\s", status)
        if len(ports) != 1:
            raise RuntimeError("No unique Eth1 or Eth1/1 port on this guest")
        port_line = "interface Ethernet" + ports[0]
        print("Detected", port_line, flush=True)
        steps = [
            ("hostname ROSETTA-EOS-BGP", "global"),
            ("ip routing", "global"),
            ("interface Loopback101", "interface"),
            ("description LAB-ROSETTA-BGP-ROUTER-ID", "interface"),
            ("ip address 192.0.2.10/32", "interface"),
            ("exit", "global"),
            (port_line, "interface"),
            ("description LAB-ROSETTA-BGP-PEER-LINK", "interface"),
            ("no switchport", "interface"),
            ("ip address 192.0.2.101/30", "interface"),
            ("exit", "global"),
            ("ip route 198.51.100.0/24 Null0", "global"),
            ("router bgp 64512", "bgp"),
            ("router-id 192.0.2.101", "bgp"),
            ("neighbor 192.0.2.102 remote-as 64513", "bgp"),
            ("address-family ipv4", "bgp-af"),
            ("neighbor 192.0.2.102 activate", "bgp-af"),
            ("network 198.51.100.0/24", "bgp-af"),
            ("end", "exec"),
        ]
        stage = "entering global configuration"
        session.command("configure", "global", initial_name)
        candidate = []
        for command, mode in steps:
            stage = f"applying synthetic command {len(candidate) + 1} ({mode})"
            # A freshly initialized switch can expose the CLI before routing agents are ready.
            for attempt in range(7):
                try:
                    session.command(command, mode, hostname)
                    break
                except RuntimeError as err:
                    if command != "ip routing" or "unavailable command" not in str(err).lower():
                        raise
                    print("ip routing unavailable at attempt", attempt + 1, flush=True)
                    if attempt == 6:
                        raise
                    time.sleep(15)
            candidate.append(command)

        stage = "reading back running configuration"
        running = session.command("show running-config", "exec", hostname)
        required = {
            "hostname ROSETTA-EOS-BGP",
            "ip routing",
            "interface Loopback101",
            "description LAB-ROSETTA-BGP-ROUTER-ID",
            "ip address 192.0.2.10/32",
            port_line,
            "description LAB-ROSETTA-BGP-PEER-LINK",
            "no switchport",
            "ip address 192.0.2.101/30",
            "ip route 198.51.100.0/24 Null0",
            "router bgp 64512",
            "router-id 192.0.2.101",
            "neighbor 192.0.2.102 remote-as 64513",
            "address-family ipv4",
            "neighbor 192.0.2.102 activate",
            "network 198.51.100.0/24",
        }
        safe_patterns = [re.compile(r"^" + re.escape(line) + r"$") for line in required]
        readback = [
            line.rstrip()
            for line in running.splitlines()
            if any(pattern.fullmatch(line.strip()) for pattern in safe_patterns)
        ]
        missing = required - {line.strip() for line in readback}
        if missing:
            print("Missing expected synthetic lines:", sorted(missing), file=sys.stderr)
            raise RuntimeError(
                "EOS running-config readback missed required synthetic routing lines"
            )

        candidate_path = capture_dir / "eos-routing-candidate.txt"
        readback_path = capture_dir / "eos-routing-readback-verified.txt"
        notes_path = capture_dir / "eos-routing-notes.txt"
        candidate_path.write_text("\n".join(candidate) + "\n", encoding="utf-8")
        readback_path.write_text("\n".join(readback) + "\n", encoding="utf-8")
        notes_path.write_text(
            "Configuration was accepted and matched the allowlisted running-config lines.\n"
            "The isolated veth peer has no BGP daemon; session establishment is not asserted.\n",
            encoding="utf-8",
        )
        for path in (candidate_path, readback_path, notes_path):
            path.chmod(0o600)
        print("cEOS routing prompt checks and synthetic running-config readback passed.")
        print("BGP peer state was not tested; the isolated dummy peer has no BGP service.")
        return 0
    except Exception as exc:
        detail = (
            str(exc)
            if isinstance(exc, (RuntimeError, ValueError, TimeoutError))
            else type(exc).__name__
        )
        print(f"cEOS routing CLI check failed during {stage}: {detail}", file=sys.stderr)
        return 124 if isinstance(exc, TimeoutError) else 1
    finally:
        if session is not None:
            session.close()


if __name__ == "__main__":
    raise SystemExit(main())
