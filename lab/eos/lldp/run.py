#!/usr/bin/env python3
"""Bounded cEOS LLDP configuration and wire behavior trial."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, CampaignError, verify_owned_container

WORKER = Path(__file__).with_name("frames.py")
GLOBAL = ("lldp run", "lldp timer 5", "lldp hold-time 37", "lldp timer reinitialization 3")
INTERFACE = "interface Ethernet1"
NEG_TX = "no lldp transmit"
NEG_RX = "no lldp receive"
SELECTED = set(GLOBAL) | {INTERFACE, NEG_TX, NEG_RX, "no lldp run"}


def project_config(text: str) -> list[str]:
    """Keep only fixed LLDP commands and the Ethernet1 stanza header."""
    found = []
    context = None
    for row in text.splitlines():
        stripped = row.strip()
        if stripped == INTERFACE:
            context = INTERFACE
            found.append(stripped)
        elif row and not row[0].isspace():
            context = None
            if stripped in GLOBAL or stripped == "no lldp run":
                found.append(stripped)
        elif context == INTERFACE and stripped in {NEG_TX, NEG_RX}:
            found.append(stripped)
    return found


def state_matches(lines: list[str], *, tx_off=False, rx_off=False) -> bool:
    values = set(lines)
    return (
        # This image omits the enabled default. The live frame windows
        # establish transmission independently of the printed configuration.
        "no lldp run" not in values
        and set(GLOBAL[1:]) <= values
        and INTERFACE in values
        and (NEG_TX in values) == tx_off
        and (NEG_RX in values) == rx_off
    )


def validate_window(value) -> dict:
    if (
        not isinstance(value, dict)
        or set(value) != {"frames", "ttls"}
        or type(value["frames"]) is not int
        or not 0 <= value["frames"] <= 100
        or not isinstance(value["ttls"], list)
        or any(type(x) is not int or not 0 <= x <= 65535 for x in value["ttls"])
    ):
        raise CampaignError("invalid LLDP frame observation")
    return {"frames": value["frames"], "ttls": sorted(set(value["ttls"]))}


def configure(cli: CampaignCli, commands: list[str]) -> None:
    cli.command("configure", "global")
    mode = "global"
    for command in commands:
        if command == INTERFACE:
            mode = "interface"
        cli.command(command, mode)
    cli.command("end", "exec")


def read_config(cli, *, tx_off=False, rx_off=False) -> list[str]:
    lines = project_config(cli.command("show running-config", "exec"))
    if not state_matches(lines, tx_off=tx_off, rx_off=rx_off):
        raise CampaignError("selected LLDP readback mismatch. Present commands " + repr(lines))
    return lines


def frame_window(cid: str, phase: int) -> dict:
    verify_owned_container(cid)
    result = subprocess.run(
        ["docker", "exec", "-i", cid, "python3", "-", str(phase)],
        input=WORKER.read_bytes(),
        capture_output=True,
        timeout=20,
        check=False,
    )
    if result.returncode:
        raise CampaignError("LLDP frame observer failed")
    try:
        return validate_window(json.loads(result.stdout))
    except (ValueError, json.JSONDecodeError) as exc:
        raise CampaignError("invalid LLDP frame observer output") from exc


def counts(report: dict) -> tuple[int, int]:
    """Recheck each state against the time window from the same phase."""
    phases = {"configured", "transmit_disabled", "receive_disabled", "restored"}
    if (
        report.get("complete") is not True
        or report["failure"] is not None
        or report["worker_sha256"] != hashlib.sha256(WORKER.read_bytes()).hexdigest()
        or set(report["states"]) != phases
        or set(report["neighbors"]) != phases
        or set(report["windows"]) != phases
    ):
        raise CampaignError("Incomplete LLDP observations")
    passed = 0
    for phase in phases:
        tx_off = phase == "transmit_disabled"
        lines = report["states"][phase]
        window = validate_window(report["windows"][phase])
        if len(lines) != len(set(lines)) or not set(lines) <= SELECTED:
            raise CampaignError("Unexpected LLDP readback")
        sent = window["frames"] >= 2 and window["ttls"] == [37]
        silent = window == {"frames": 0, "ttls": []}
        if report["neighbors"][phase] is not (phase != "receive_disabled"):
            continue
        if state_matches(lines, tx_off=tx_off, rx_off=phase == "receive_disabled") and (
            silent if tx_off else sent
        ):
            passed += 1
    return passed, len(phases)


def run(cid: str, output_dir: Path) -> None:
    output = output_dir / "observations.json"
    if output.exists():
        raise ValueError("output must be a new file")
    verify_owned_container(cid)
    report = {
        "complete": False,
        "worker_sha256": hashlib.sha256(WORKER.read_bytes()).hexdigest(),
        "states": {},
        "windows": {},
        "neighbors": {},
        "failure": None,
    }
    cli = CampaignCli(cid, time.monotonic() + 290)
    try:
        cli.command("terminal length 0", "exec")
        for number, (phase, commands) in enumerate(
            (
                (
                    "configured",
                    [*GLOBAL, INTERFACE, "no shutdown", "lldp transmit", "lldp receive"],
                ),
                ("transmit_disabled", [INTERFACE, NEG_TX]),
                ("receive_disabled", [INTERFACE, "lldp transmit", NEG_RX]),
                ("restored", [INTERFACE, "lldp transmit", "lldp receive"]),
            ),
            1,
        ):
            configure(cli, commands)
            report["states"][phase] = read_config(
                cli, tx_off=phase == "transmit_disabled", rx_off=phase == "receive_disabled"
            )
            # Let the configured reinitialization delay and a transmit period elapse.
            time.sleep(8)
            report["windows"][phase] = frame_window(cid, number)
            neighbors = cli.command("show lldp neighbors", "exec")
            report["neighbors"][phase] = f"labpeer{number}" in neighbors.split()
        report["complete"] = True
        if counts(report) != (4, 4):
            raise CampaignError("LLDP port behavior differed from the requested state")
    except Exception as exc:
        report["failure"] = str(exc) if isinstance(exc, CampaignError) else "trial_error"
    finally:
        cli.close()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if report["failure"] or not report["complete"]:
        raise CampaignError(report["failure"] or "LLDP trial failed")


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: run.py CONTAINER_ID OUTPUT_DIR", file=sys.stderr)
        return 2
    try:
        run(argv[1], Path(argv[2]))
    except (CampaignError, OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
