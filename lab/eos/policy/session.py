#!/usr/bin/env python3
"""Configure an isolated two-way BGP prefix policy on a fresh cEOS guest."""

from __future__ import annotations

import re
import sys
import time
from pathlib import Path

PEER_IP = "192.0.2.102"
HOSTNAME = "ROSETTA-EOS-BGP-POLICY"

STEPS = [
    ("hostname " + HOSTNAME, "global"),
    ("ip routing", "global"),
    ("interface Loopback101", "interface"),
    ("description LAB-ROSETTA-BGP-POLICY-ROUTER-ID", "interface"),
    ("ip address 192.0.2.10/32", "interface"),
    ("exit", "global"),
    ("interface Ethernet1", "interface"),
    ("description LAB-ROSETTA-BGP-POLICY-PEER-LINK", "interface"),
    ("no switchport", "interface"),
    ("ip address 192.0.2.101/30", "interface"),
    ("exit", "global"),
    ("ip route 198.51.100.0/25 Null0", "global"),
    ("ip route 198.51.100.128/25 Null0", "global"),
    ("ip prefix-list LAB-PEER-IN seq 10 permit 203.0.113.0/25", "global"),
    ("ip prefix-list LAB-EOS-OUT seq 10 permit 198.51.100.0/25", "global"),
    ("route-map LAB-PEER-IN permit 10", "route-map"),
    ("match ip address prefix-list LAB-PEER-IN", "route-map"),
    ("exit", "global"),
    ("route-map LAB-EOS-OUT permit 10", "route-map"),
    ("match ip address prefix-list LAB-EOS-OUT", "route-map"),
    ("exit", "global"),
    ("router bgp 64512", "bgp"),
    ("router-id 192.0.2.101", "bgp"),
    ("neighbor " + PEER_IP + " remote-as 64513", "bgp"),
    ("neighbor " + PEER_IP + " route-map LAB-PEER-IN in", "bgp"),
    ("neighbor " + PEER_IP + " route-map LAB-EOS-OUT out", "bgp"),
    ("address-family ipv4", "bgp-af"),
    ("neighbor " + PEER_IP + " activate", "bgp-af"),
    ("network 198.51.100.0/25", "bgp-af"),
    ("network 198.51.100.128/25", "bgp-af"),
    ("end", "exec"),
]

EXPECTED = {
    "hostname ROSETTA-EOS-BGP-POLICY",
    "ip routing",
    "interface Loopback101",
    "description LAB-ROSETTA-BGP-POLICY-ROUTER-ID",
    "ip address 192.0.2.10/32",
    "interface Ethernet1",
    "description LAB-ROSETTA-BGP-POLICY-PEER-LINK",
    "no switchport",
    "ip address 192.0.2.101/30",
    "ip route 198.51.100.0/25 Null0",
    "ip route 198.51.100.128/25 Null0",
    "ip prefix-list LAB-PEER-IN seq 10 permit 203.0.113.0/25",
    "ip prefix-list LAB-EOS-OUT seq 10 permit 198.51.100.0/25",
    "route-map LAB-PEER-IN permit 10",
    "match ip address prefix-list LAB-PEER-IN",
    "route-map LAB-EOS-OUT permit 10",
    "match ip address prefix-list LAB-EOS-OUT",
    "router bgp 64512",
    "router-id 192.0.2.101",
    "neighbor 192.0.2.102 remote-as 64513",
    "neighbor 192.0.2.102 route-map LAB-PEER-IN in",
    "neighbor 192.0.2.102 route-map LAB-EOS-OUT out",
    "address-family ipv4",
    "neighbor 192.0.2.102 activate",
    "network 198.51.100.0/25",
    "network 198.51.100.128/25",
}


def preference_steps():
    """Guard Rosetta's rendered policy against the exact commands for the isolated peer."""
    import json

    from opennv_rosetta import parse, translate

    source = Path(__file__).resolve().parents[3] / "fixtures/research/eos.json"
    native = next(
        item["native"]
        for item in json.loads(source.read_text())
        if item["id"] == "eos-bgp-inbound-policy-complete"
    )
    rendered = translate("eos", parse("eos", native))
    plan = STEPS.copy()
    first = plan.index(("ip prefix-list LAB-PEER-IN seq 10 permit 203.0.113.0/25", "global"))
    plan.insert(
        plan.index(("match ip address prefix-list LAB-PEER-IN", "route-map")) + 1,
        ("set local-preference 150", "route-map"),
    )
    # Router ID and network originations belong to the surrounding lab.
    end = plan.index(("address-family ipv4", "bgp-af"))
    approved = [line for line, _ in plan[first:end] if not line.startswith("router-id ")]
    actual = ["exit" if line == "!" else line.strip() for line in rendered.splitlines()]
    if actual != approved + ["exit"]:
        raise ValueError("Rendered policy differs from the isolated guest plan")
    return plan


def main() -> int:
    if len(sys.argv) not in (3, 4) or sys.argv[3:] not in (
        [],
        ["policy"],
        ["policy-preference"],
        ["policy-continue"],
        ["policy-med"],
        ["policy-standard"],
        ["policy-extended"],
    ):
        print(
            "Usage: session.py CONTAINER_ID CAPTURE_DIR [policy|policy-preference|policy-continue|policy-med|policy-standard|policy-extended]",
            file=sys.stderr,
        )
        return 2
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from cli_session import CliPty

    cid, capture_dir = sys.argv[1:3]
    import continue_policy

    selector = continue_policy.MODES.get(sys.argv[3]) if len(sys.argv) == 4 else None
    med = sys.argv[3:] == ["policy-med"] or selector is not None
    continuation = med or sys.argv[3:] == ["policy-continue"]
    preference = sys.argv[3:] == ["policy-preference"]
    plan = preference_steps() if preference else STEPS
    if continuation:
        plan = continue_policy.steps(STEPS, med=med, selector=selector)
    del cid  # CliPty owns the exact guest identity checks used by the lab.
    root = Path(capture_dir)
    root.mkdir(parents=True, exist_ok=True)
    root.chmod(0o700)
    session = None
    stage = "opening privileged CLI"
    try:
        session = CliPty(sys.argv[1])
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
            for command, mode in plan
        ]
        expected = {
            line.replace("interface Ethernet1", port_line, 1)
            if line == "interface Ethernet1"
            else line
            for line in EXPECTED
        }
        expected_name = HOSTNAME
        if preference:
            # Keep the guest's original prompt throughout the preference test.
            steps.remove(("hostname " + HOSTNAME, "global"))
            expected.remove("hostname " + HOSTNAME)
            expected_name = initial_name
            expected.add("set local-preference 150")
        session.command("configure", "global", initial_name)
        candidate = []
        for index, (command, mode) in enumerate(steps, start=1):
            stage = f"applying allowlisted command {index}"
            for attempt in range(7):
                try:
                    session.command(command, mode, expected_name)
                    candidate.append(command)
                    break
                except RuntimeError as exc:
                    if command != "ip routing" or "unavailable command" not in str(exc).lower():
                        raise
                    if attempt == 6:
                        raise
                    time.sleep(15)
        stage = "checking exact running-config subset"
        running = session.command("show running-config", "exec", expected_name)
        pattern = [re.compile(r"^" + re.escape(line) + r"$") for line in expected]
        readback = {
            line.strip()
            for line in running.splitlines()
            if any(item.fullmatch(line.strip()) for item in pattern)
        }
        if expected != readback:
            raise RuntimeError("allowlisted policy readback did not match exactly")
        if preference:
            wanted = []
            parent = None
            for line, mode in plan:
                if line.startswith(("route-map ", "ip prefix-list ", "router bgp ")):
                    wanted.append((None, line))
                    parent = line
                elif mode == "route-map" or mode == "bgp" and line.startswith("neighbor "):
                    wanted.append((parent, line))
            scoped = continue_policy.scoped_policy(running, wanted)
            (root / "preference.cfg").write_text(scoped, encoding="ascii")
        if continuation:
            scoped = continue_policy.selected_config(running, med=med, selector=selector)
            verified = root / (
                "communities.cfg" if selector else "med.cfg" if med else "continuation.cfg"
            )
            verified.write_text(scoped, encoding="ascii")
            verified.chmod(0o600)
        (root / "policy-candidate.txt").write_text("\n".join(candidate) + "\n")
        (root / "policy-config-verified.txt").write_text("\n".join(sorted(readback)) + "\n")
        for path in (root / "policy-candidate.txt", root / "policy-config-verified.txt"):
            path.chmod(0o600)
        print("EOS synthetic BGP policy configuration matched its allowlist.")
        return 0
    except Exception as exc:
        safe = (
            str(exc)
            if isinstance(exc, (RuntimeError, ValueError, TimeoutError))
            else type(exc).__name__
        )
        print(f"EOS BGP policy setup failed during {stage}: {safe}", file=sys.stderr)
        return 124 if isinstance(exc, TimeoutError) else 1
    finally:
        if session is not None:
            session.close()


if __name__ == "__main__":
    raise SystemExit(main())
