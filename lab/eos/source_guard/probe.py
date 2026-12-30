"""Fixed, sanitized EOS source-guard CLI probe for an isolated cEOS guest."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import (  # noqa: E402
    CampaignCli,
    CampaignError,
    cli_error_reason,
    verify_owned_container,
)

VLAN = 231
PORT = "Ethernet1"
SNOOP = "ip dhcp snooping"
OPTION82 = "ip dhcp snooping information option"
SNOOP_VLAN = f"ip dhcp snooping vlan {VLAN}"
BRIDGING = "ip dhcp snooping bridging"
BINDING = f"ip source binding 192.0.2.31 0200.0000.0031 vlan {VLAN} interface {PORT}"
DAI_VLAN = f"ip arp inspection vlan {VLAN}"
IPSG = "ip verify source"
DAI_TRUST = "ip arp inspection trust"

GLOBAL = "global"
PORT_MODE = "interface"
PORT_PREREQS = ("switchport", "switchport mode access", f"switchport access vlan {VLAN}")
CASES = (
    ("dhcp_snooping", GLOBAL, SNOOP, (SNOOP,)),
    ("option82", GLOBAL, OPTION82, (OPTION82,)),
    ("dhcp_snooping_vlan", GLOBAL, SNOOP_VLAN, (SNOOP_VLAN,)),
    ("dhcp_snooping_bridging", GLOBAL, BRIDGING, (BRIDGING,)),
    ("source_binding_global", GLOBAL, BINDING, (BINDING,)),
    ("dai_vlan", GLOBAL, DAI_VLAN, (DAI_VLAN,)),
    ("ip_source_guard", PORT_MODE, IPSG, (IPSG,)),
    ("dai_trust", PORT_MODE, DAI_TRUST, (DAI_TRUST,)),
)
WITHDRAW = {
    SNOOP: "no " + SNOOP,
    OPTION82: "no " + OPTION82,
    SNOOP_VLAN: "no " + SNOOP_VLAN,
    # The observed bridge mode replaces, rather than supplements, plain snooping.
    BRIDGING: SNOOP,
    BINDING: "no " + BINDING,
    DAI_VLAN: "no " + DAI_VLAN,
    IPSG: "no " + IPSG,
    DAI_TRUST: "no " + DAI_TRUST,
}
ALLOWED_COMMANDS = (
    {case[2] for case in CASES} | set(WITHDRAW.values()) | set(PORT_PREREQS) | {"vlan 231"}
)
EXPECTED_REJECTIONS = frozenset(
    {
        "invalid_input",
        "incomplete_command",
        "ambiguous_command",
        "unavailable_command",
        "unsupported_platform",
    }
)


def signature() -> str:
    plan = {"prereqs": ["vlan 231", *PORT_PREREQS], "cases": CASES, "withdraw_reverse": WITHDRAW}
    return hashlib.sha256(json.dumps(plan, separators=(",", ":")).encode("ascii")).hexdigest()


def select(text: str) -> dict:
    """Return only fixed source-guard lines and their observed context."""
    selected: list[dict[str, str]] = []
    parent: str | None = None
    ended = False
    banner = False
    spellings = []
    allowed_globals = {SNOOP, OPTION82, SNOOP_VLAN, BRIDGING, DAI_VLAN, BINDING, "vlan 231"}
    allowed_port = set(PORT_PREREQS) | {IPSG, DAI_TRUST, BINDING}
    for raw in text.splitlines():
        if banner:
            banner = raw != "EOF"
            continue
        if ended:
            if raw.strip():
                raise ValueError("Unexpected text after running-config terminator")
            continue
        if raw == "end":
            ended = True
            parent = None
            continue
        if raw.startswith("banner "):
            banner = True
            parent = None
            continue
        line = raw.strip()
        if not line or line == "!":
            if line == "!":
                parent = None
            continue
        if not raw[0].isspace():
            parent = (
                "interface Ethernet1" if re.fullmatch(r"(?i)interface ethernet ?1", line) else None
            )
            if _binding_matches(line):
                spellings.append(line)
                selected.append({"line": BINDING, "context": GLOBAL})
            elif line in allowed_globals:
                selected.append({"line": line, "context": GLOBAL})
            elif line.startswith(
                ("ip dhcp snooping", "ip arp inspection", "ip source binding", "ip verify source")
            ):
                tokens = {
                    "ip",
                    "source",
                    "binding",
                    "dhcp",
                    "snooping",
                    "inspection",
                    "vlan",
                    "interface",
                    "ethernet",
                    "ethernet1",
                    "et1",
                    "1",
                    "231",
                    "192.0.2.31",
                    "0200.0000.0031",
                    "02:00:00:00:00:31",
                    "static",
                    "address",
                    "mac",
                    "verify",
                    "arp",
                    "option",
                    "information",
                    "bridging",
                }
                shape = " ".join(t if t in tokens else "?" for t in line.lower().split()[:16])
                raise ValueError("Unrecognized source-guard global configuration " + shape)
            continue
        if parent == "interface Ethernet1" and _binding_matches(line):
            spellings.append(line)
            selected.append({"line": BINDING, "context": PORT_MODE})
        elif parent == "interface Ethernet1" and line in allowed_port:
            selected.append({"line": line, "context": PORT_MODE})
        elif parent == "interface Ethernet1" and line.startswith(
            (
                "ip dhcp snooping",
                "ip arp inspection",
                "ip source binding",
                "ip verify source",
                "switchport",
            )
        ):
            raise ValueError("Unrecognized Ethernet1 source-guard configuration")
    if not ended or banner:
        raise ValueError("Unframed running-config readback")
    keys = [(row["line"], row["context"]) for row in selected]
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate selected source-guard configuration")
    return {"selected": selected, **({"binding_spelling": spellings} if spellings else {})}


def _binding_matches(line: str) -> bool:
    return (
        re.fullmatch(
            r"(?i)ip source binding 192\.0\.2\.31 (?:0200\.0000\.0031|02:00:00:00:00:31|020000000031|02-00-00-00-00-31) vlan 231 interface (?:Ethernet1|Et1|Ethernet 1)",
            line,
        )
        is not None
    )


def _expected_prompt(cli, mode: str) -> str:
    if mode == GLOBAL:
        return cli.hostname + "(config)#"
    if mode == PORT_MODE:
        return cli.hostname + "(config-if-Et1)#"
    raise CampaignError("Unknown source-guard command context")


def _send_candidate(cli, line: str, mode: str) -> dict:
    """Send one literal command; retain only a bounded result classification."""
    if line not in ALLOWED_COMMANDS or mode not in {GLOBAL, PORT_MODE}:
        raise CampaignError("Command is outside the fixed source-guard plan")
    prompt_expected = _expected_prompt(cli, mode)
    if time.monotonic() >= cli.deadline:
        raise CampaignError("Source-guard probe deadline exceeded")
    os.write(cli.pty.master, line.encode("ascii") + b"\n")
    prompt, response = cli.pty.wait_prompt(
        timeout=min(25, max(1, int(cli.deadline - time.monotonic())))
    )
    reason = cli_error_reason(response)
    prompt = prompt.strip()
    if reason is not None:
        if prompt != prompt_expected or reason not in EXPECTED_REJECTIONS:
            raise CampaignError("Unexpected CLI rejection state")
        return {"status": "rejected", "reason": reason, "prompt": mode}
    if prompt != prompt_expected:
        raise CampaignError("Unexpected prompt after source-guard command")
    return {"status": "accepted", "prompt": mode}


def _snapshot(cli) -> dict:
    return select(cli.command("show running-config", "exec", retries=0))


def _same_selected(left, right) -> bool:
    return sorted((row["line"], row["context"]) for row in left) == sorted(
        (row["line"], row["context"]) for row in right
    )


def _set_context(cli, mode: str) -> None:
    if mode == GLOBAL:
        cli.command("configure", GLOBAL, retries=0)
    elif mode == PORT_MODE:
        cli.command("configure", GLOBAL, retries=0)
        cli.command(f"interface {PORT}", PORT_MODE, retries=0)
    else:
        raise CampaignError("Unknown source-guard command context")


def _end(cli) -> None:
    cli.command("end", "exec", retries=0)


def _run_one(cli, line: str, mode: str) -> dict:
    _set_context(cli, mode)
    try:
        outcome = _send_candidate(cli, line, mode)
    finally:
        _end(cli)
    return outcome


def _observe(cli) -> dict:
    first = _snapshot(cli)
    time.sleep(1)
    second = _snapshot(cli)
    return {"immediate": first, "repeat": second, "stable": first == second}


def experiment(cli, report: dict) -> dict:
    cli.command("terminal length 0", "exec", retries=0)
    baseline = _snapshot(cli)
    protected = {
        SNOOP,
        OPTION82,
        SNOOP_VLAN,
        BRIDGING,
        BINDING,
        DAI_VLAN,
        IPSG,
        DAI_TRUST,
        "vlan 231",
    }
    if any(row["line"] in protected for row in baseline["selected"]):
        raise CampaignError("Selected source-guard configuration already exists")
    report["baseline"] = baseline
    report["prerequisites"] = {}
    report["cases"] = {}
    report["complete"] = False

    cli.command("configure", GLOBAL, retries=0)
    try:
        cli.command("vlan 231", "vlan", retries=0)
        prereq_vlan = {"status": "accepted", "prompt": "vlan"}
    finally:
        _end(cli)
    report["prerequisites"]["vlan_231"] = {"outcome": prereq_vlan}
    for line in PORT_PREREQS:
        outcome = _run_one(cli, line, PORT_MODE)
        report["prerequisites"][line] = {"outcome": outcome}
        if outcome["status"] != "accepted":
            raise CampaignError("Ethernet1 Layer 2 prerequisite was rejected")
    report["prerequisites"]["readback"] = _observe(cli)

    current = report["prerequisites"]["readback"]
    expected = list(current["repeat"]["selected"])
    if not current["stable"] or not all(
        row in expected
        for row in (
            {"line": "vlan 231", "context": GLOBAL},
            {"line": PORT_PREREQS[-1], "context": PORT_MODE},
        )
    ):
        raise CampaignError("VLAN and port prerequisites did not persist")
    pending = []
    for case_id, mode, command, _ in CASES:
        item = {"command": command, "attempts": []}
        report["cases"][case_id] = item
        contexts = [mode, PORT_MODE] if command == BINDING else [mode]
        for context in contexts:
            outcome = _run_one(cli, command, context)
            item["attempts"].append({"context": context, **outcome})
            obs = _observe(cli)
            item["after_change"] = obs
            if outcome["status"] == "accepted":
                row = {"line": command, "context": context}
                if command == BINDING:
                    matches = [r for r in obs["immediate"]["selected"] if r["line"] == command]
                    if len(matches) != 1:
                        raise CampaignError("Expected one binding entry")
                    row = matches[0]
                if command == BRIDGING:
                    plain = {"line": SNOOP, "context": GLOBAL}
                    if plain not in expected:
                        raise CampaignError("Missing plain snooping prerequisite")
                    expected.remove(plain)
                expected.append(row)
                pending.append((item, row))
            obs["matches_expected"] = _same_selected(obs["immediate"]["selected"], expected)
            if not obs["stable"] or not obs["matches_expected"]:
                raise CampaignError("Unexpected source-guard state after command")
            if outcome["status"] == "accepted":
                break
            if context == GLOBAL and command == BINDING:
                item["after_global_rejection"] = obs

    # Keep all prerequisites in place until dependent commands have been
    # tested. Never issue a negation for a rejected command.
    for item, row in reversed(pending):
        withdrawal = _run_one(cli, WITHDRAW[row["line"]], row["context"])
        item["withdrawal"] = {"command": WITHDRAW[row["line"]], **withdrawal}
        obs = _observe(cli)
        item["after_withdrawal"] = obs
        expected.remove(row)
        if row["line"] == BRIDGING:
            expected.append({"line": SNOOP, "context": GLOBAL})
        obs["matches_expected"] = _same_selected(obs["immediate"]["selected"], expected)
        if withdrawal["status"] != "accepted" or not obs["stable"] or not obs["matches_expected"]:
            raise CampaignError("Unexpected source-guard state after withdrawal")
    report["complete"] = True
    return report


def run(cid: str, out: Path) -> None:
    if not re.fullmatch(r"[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("A new output and a full container ID are required")
    verify_owned_container(cid)
    cli = CampaignCli(cid, time.monotonic() + 540)
    report = {"plan_sha256": signature(), "cases": {}, "complete": False}
    try:
        experiment(cli, report)
    finally:
        cli.close()
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("x", encoding="ascii") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    path = Path(sys.argv[2])
    run(sys.argv[1], path)
    result = json.loads(path.read_text())
    if not result["complete"]:
        raise SystemExit(1)
