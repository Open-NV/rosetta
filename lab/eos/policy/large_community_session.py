#!/usr/bin/env python3
"""Configure one fixed, disposable RFC 8092 export-policy experiment."""

from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    from .session import EXPECTED as BASE_EXPECTED
    from .session import HOSTNAME, PEER_IP, STEPS
except ImportError:  # pragma: no cover - direct script invocation from run.sh
    from session import EXPECTED as BASE_EXPECTED
    from session import HOSTNAME, PEER_IP, STEPS

VALUES = "64512:120:1 4200000001:4294967295:4294967294"
SEED_VALUE = "64512:120:99"
MODES = {
    "policy-large": ("large", False),
    "policy-large-additive": ("large", True),
    "policy-large-disabled": ("standard", False),
}


def plan(mode: str):
    try:
        selector, additive = MODES[mode]
    except KeyError as exc:
        raise ValueError("unknown large-community peer mode") from exc
    result = []
    for command, context in STEPS:
        if command == "router bgp 64512":
            result.extend(
                (
                    ("route-map LAB-EOS-SEED permit 10", "route-map"),
                    (f"set large-community {SEED_VALUE}", "route-map"),
                    ("exit", "global"),
                )
            )
        if command == "network 198.51.100.0/25":
            command = "network 198.51.100.0/25 route-map LAB-EOS-SEED"
        result.append((command, context))
        if command == "match ip address prefix-list LAB-EOS-OUT":
            suffix = " additive" if additive else ""
            result.append((f"set large-community {VALUES}{suffix}", "route-map"))
        if command == "neighbor " + PEER_IP + " route-map LAB-EOS-OUT out":
            result.append((f"neighbor {PEER_IP} send-community {selector}", "bgp"))
    return result, selector


def scoped_count(running: str, parent: str | tuple[str, ...], child: str) -> int:
    """Require the complete parent path so another VRF cannot satisfy the check."""
    parents = (parent,) if isinstance(parent, str) else parent
    stack: list[tuple[int, str]] = []
    count = 0
    for line in running.splitlines():
        if not line.strip() or line.lstrip().startswith("!"):
            continue
        depth = len(line) - len(line.lstrip())
        while stack and stack[-1][0] >= depth:
            stack.pop()
        command = line.strip()
        if command == child and tuple(ancestor for _, ancestor in stack) == parents:
            count += 1
        stack.append((depth, command))
    return count


def exact_line_count(running: str, command: str) -> int:
    return sum(line.strip() == command for line in running.splitlines())


def main() -> int:
    if len(sys.argv) != 4 or sys.argv[3] not in MODES:
        print("Usage: large_community_session.py CONTAINER_ID CAPTURE_DIR MODE", file=sys.stderr)
        return 2
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from cli_session import CliPty

    cid, capture_dir, mode = sys.argv[1:]
    root = Path(capture_dir)
    root.mkdir(parents=True, exist_ok=True)
    root.chmod(0o700)
    session = None
    stage = "opening privileged CLI"
    try:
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
        steps, selector = plan(mode)
        steps = [
            (port_line if command == "interface Ethernet1" else command, context)
            for command, context in steps
        ]
        expected = {
            line.replace("interface Ethernet1", port_line, 1)
            if line == "interface Ethernet1"
            else line
            for line in BASE_EXPECTED
        }
        expected.remove("network 198.51.100.0/25")
        expected.add("network 198.51.100.0/25 route-map LAB-EOS-SEED")
        expected.add("route-map LAB-EOS-SEED permit 10")
        expected.add("set large-community " + SEED_VALUE)
        expected.add("set large-community " + VALUES + (" additive" if MODES[mode][1] else ""))
        expected.add(f"neighbor {PEER_IP} send-community {selector}")
        session.command("configure", "global", initial_name)
        candidate = []
        for index, (command, context) in enumerate(steps, start=1):
            stage = f"applying allowlisted command {index}"
            for attempt in range(7):
                try:
                    session.command(command, context, HOSTNAME)
                    candidate.append(command)
                    break
                except RuntimeError as exc:
                    if command != "ip routing" or "unavailable command" not in str(exc).lower():
                        raise
                    if attempt == 6:
                        raise
                    import time

                    time.sleep(15)
        stage = "checking exact running-config subset"
        running = session.command("show running-config", "exec", HOSTNAME)
        patterns = [re.compile(r"^" + re.escape(line) + r"$") for line in expected]
        readback = {
            line.strip()
            for line in running.splitlines()
            if any(pattern.fullmatch(line.strip()) for pattern in patterns)
        }
        if readback != expected:
            missing = sorted(expected - readback)
            # Report only fixed allowlisted inputs, never a line from the terminal.
            for line in missing:
                print("Absent expected setting " + line, file=sys.stderr)
            raise RuntimeError("allowlisted large-community policy readback did not match exactly")
        setter = "set large-community " + VALUES + (" additive" if MODES[mode][1] else "")
        if scoped_count(running, "route-map LAB-EOS-OUT permit 10", setter) != 1:
            raise RuntimeError(
                "large-community setter was not uniquely scoped to the outbound route-map"
            )
        selector_line = f"neighbor {PEER_IP} send-community {selector}"
        if scoped_count(running, "router bgp 64512", selector_line) != 1:
            raise RuntimeError(
                "large-community selector was not uniquely scoped to the pinned peer"
            )
        seed_setter = "set large-community " + SEED_VALUE
        network = "network 198.51.100.0/25 route-map LAB-EOS-SEED"
        if scoped_count(running, "route-map LAB-EOS-SEED permit 10", seed_setter) != 1:
            raise RuntimeError("seed large-community was not uniquely scoped to its route-map")
        if scoped_count(running, ("router bgp 64512", "address-family ipv4"), network) != 1:
            raise RuntimeError("seed network was not uniquely scoped to IPv4 BGP")
        for command in (
            setter,
            selector_line,
            "route-map LAB-EOS-SEED permit 10",
            seed_setter,
            network,
        ):
            if exact_line_count(running, command) != 1:
                raise RuntimeError("large-community policy readback was duplicated or misplaced")
        (root / "policy-candidate.txt").write_text("\n".join(candidate) + "\n", encoding="ascii")
        (root / "policy-config-verified.txt").write_text(
            "\n".join(sorted(readback)) + "\n", encoding="ascii"
        )
        for path in (root / "policy-candidate.txt", root / "policy-config-verified.txt"):
            path.chmod(0o600)
        print("EOS large-community peer configuration matched its allowlist.")
        return 0
    except Exception as exc:
        safe = type(exc).__name__
        print(f"EOS large-community setup failed during {stage}: {safe}", file=sys.stderr)
        return 124 if isinstance(exc, TimeoutError) else 1
    finally:
        if session is not None:
            session.close()


if __name__ == "__main__":
    raise SystemExit(main())
