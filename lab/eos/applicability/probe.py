"""Probe a few routing CLI forms on one isolated cEOS 4.35.8M guest.

Only syntax and prompt acceptance are measured. No neighbors or traffic are used.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.cli_session import CLI_ERROR_RE, PROMPT_RE, CliPty

RUNNER = Path(__file__).resolve().parents[1] / "run.sh"
IMAGE = "cEOSarm-lab-4.35.8M"
CASES = (
    ("vrrp-control", "interface Vlan42", "global", "interface"),
    ("vrrp-control", "vrrp 42 ipv4 192.0.2.42", "interface", "interface"),
    ("hsrp-v1", "interface Vlan44", "global", "interface"),
    ("hsrp-v1", "standby 42 ip 192.0.2.42", "interface", "interface"),
    ("hsrp-v2", "interface Vlan43", "global", "interface"),
    ("hsrp-v2", "standby version 2", "interface", "interface"),
    ("hsrp-v2", "standby 42 ip 192.0.2.42", "interface", "interface"),
    ("ospf-control", "router ospf 42", "global", "ospf"),
    ("ospf-control", "router-id 192.0.2.42", "ospf", "ospf"),
    ("eigrp", "router eigrp 64512", "global", "other-config"),
    ("rpl", "route-policy ROSETTA-APPLICABILITY", "global", "other-config"),
    ("rpl", "if destination in (192.0.2.0/24) then", "other-config", "other-config"),
    ("rpl", "pass", "other-config", "other-config"),
    ("rpl", "endif", "other-config", "other-config"),
    ("rpl", "end-policy", "other-config", "global"),
    ("route-map-control", "route-map ROSETTA-APPLICABILITY permit 10", "global", "route-map"),
    ("route-map-control", "set local-preference 125", "route-map", "route-map"),
)


def family(host: str, prompt: str) -> str:
    prompt = prompt.strip()
    if prompt == host + "#":
        return "exec"
    if prompt == host + "(config)#":
        return "global"
    if re.fullmatch(re.escape(host) + r"\(config-if-[^)]*\)#", prompt):
        return "interface"
    if re.fullmatch(re.escape(host) + r"\(config-router-ospf[^)]*\)#", prompt):
        return "ospf"
    if re.fullmatch(re.escape(host) + r"\(config-route-map-[^)]*\)#", prompt):
        return "route-map"
    if re.fullmatch(re.escape(host) + r"\(config-[^)]*\)#", prompt):
        return "other-config"
    return "other"


def dependent(name, command):
    return (name == "hsrp-v2" and command.startswith("standby 42 ")) or (
        name == "rpl" and not command.startswith("route-policy ")
    )


def checked_report(report: dict) -> list[dict]:
    """Validate a replay report and return only named, bounded outcomes."""
    if not isinstance(report, dict) or set(report) != {"image", "complete", "checks"}:
        raise ValueError("report fields do not match the fixed probe")
    if report.get("image") != IMAGE or report.get("complete") is not True:
        raise ValueError("report image or completion marker does not match")
    rows = report.get("checks")
    if not isinstance(rows, list) or len(rows) != len(CASES):
        raise ValueError("report check count does not match the fixed probe")
    for index, (row, expected) in enumerate(zip(rows, CASES, strict=True)):
        name, command, prompt, expected_after = expected
        if not isinstance(row, dict) or set(row) != {
            "case",
            "command",
            "prompt",
            "status",
            "actual_prompt",
        }:
            raise ValueError("check fields do not match the fixed probe")
        if (row.get("case"), row.get("command"), row.get("prompt")) != (name, command, prompt):
            raise ValueError("report command sequence does not match the fixed probe")
        if row.get("status") not in {"accepted", "cli_rejected", "prompt_mismatch", "not_run"}:
            raise ValueError("report contains an unknown result")
        must_skip = dependent(name, command) and rows[index - 1]["status"] != "accepted"
        if must_skip != (row["status"] == "not_run"):
            raise ValueError("result disagrees with its prerequisite command")
        if must_skip:
            if row["actual_prompt"] != rows[index - 1]["actual_prompt"]:
                raise ValueError("unexpected prompt transition while skipping a command")
            continue
        if row["status"] == "prompt_mismatch":
            raise ValueError("unexpected mode change")
        if command.startswith("interface ") and row["status"] != "accepted":
            raise ValueError("interface context was never reached")
        if (
            name in {"vrrp-control", "ospf-control", "route-map-control"}
            and row["status"] != "accepted"
        ):
            raise ValueError("positive control did not pass")
        if row["status"] == "accepted" and row.get("actual_prompt") != expected_after:
            raise ValueError("accepted command returned an unexpected prompt")
        if row["status"] == "cli_rejected" and row.get("actual_prompt") != prompt:
            raise ValueError("rejected command left its expected mode")
    return rows


def run_probe(cid: str) -> dict:
    cli = CliPty(cid)
    report = {"image": IMAGE, "complete": False, "checks": []}
    try:
        prompt, _ = cli.wait_prompt(timeout=90)
        match = re.fullmatch(r"([A-Za-z0-9_.:-]+)#", prompt)
        if not match:
            raise RuntimeError("guest did not start at privileged EXEC")
        host = match.group(1)
        cli.command("terminal length 0", "exec", host)
        cli.command("configure terminal", "global", host)
        mode = "global"
        case = None
        for name, command, source, expected_after in CASES:
            if name != case:
                cli.command("end", "exec", host)
                cli.command("configure terminal", "global", host)
                mode = "global"
                case = name
            if dependent(name, command) and report["checks"][-1]["status"] != "accepted":
                report["checks"].append(
                    {
                        "case": name,
                        "command": command,
                        "prompt": source,
                        "status": "not_run",
                        "actual_prompt": mode,
                    }
                )
                continue
            if mode != source:
                raise RuntimeError("probe did not reach the planned source mode")
            row = {"case": name, "command": command, "prompt": source}
            try:
                # CliPty checks the prompt after each command. For commands that
                # may open a native protocol mode, inspect the returned prompt
                # directly so an accepted EIGRP/RPL command is distinguishable.
                os.write(cli.master, command.encode("ascii") + b"\n")
                prompt_text, transcript = cli.wait_prompt(timeout=25)
                current = family(host, prompt_text)
                if CLI_ERROR_RE.search(transcript):
                    row.update(status="cli_rejected", actual_prompt=current)
                else:
                    row.update(status="accepted", actual_prompt=current)
                mode = current
                if row["status"] == "accepted" and current != expected_after:
                    row["status"] = "prompt_mismatch"
            except RuntimeError:
                transcript = cli.last_transcript
                prompt_match = PROMPT_RE.search(transcript)
                current = family(host, prompt_match.group(1)) if prompt_match else "other"
                if CLI_ERROR_RE.search(transcript):
                    row.update(status="cli_rejected", actual_prompt=current)
                else:
                    row.update(status="prompt_mismatch", actual_prompt=current)
                mode = current
            report["checks"].append(row)
        report["complete"] = True
        return report
    finally:
        cli.close()


def wait_ready(cache: Path, process: subprocess.Popen, timeout: int = 420) -> str:
    ready = cache / "ready"
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("isolated lab runner exited before the guest became ready")
        if ready.is_file():
            cid = ready.read_text(encoding="ascii").strip()
            if re.fullmatch(r"[0-9a-f]{64}", cid):
                return cid
            raise RuntimeError("isolated lab runner produced an invalid guest ID")
        time.sleep(1)
    raise TimeoutError("isolated cEOS guest did not become ready")


def live() -> dict:
    root = Path(
        os.environ.get("ROSETTA_CACHE_DIR", Path.home() / "Library/Caches/opennv-rosetta/eos")
    )
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    cache = Path(tempfile.mkdtemp(prefix="applicability-", dir=root))
    cache.chmod(0o700)
    with (cache / "runner.log").open("xb") as log:
        process = subprocess.Popen(
            ["bash", str(RUNNER), "vrrp-left"],
            stdin=subprocess.PIPE,
            stdout=log,
            stderr=subprocess.STDOUT,
            env={**os.environ, "ROSETTA_CACHE_DIR": str(cache)},
        )
        try:
            cid = wait_ready(cache, process)
            info = subprocess.run(
                [
                    "docker",
                    "inspect",
                    "--format",
                    '{{.Name}}|{{.Config.Image}}|{{.HostConfig.NetworkMode}}|{{ index .Config.Labels "opennv.rosetta.owner" }}|{{.State.Running}}',
                    cid,
                ],
                capture_output=True,
                text=True,
                timeout=12,
                check=False,
            )
            if (
                info.returncode
                or info.stdout.strip()
                != "/opennv-rosetta-lab-vrrp-left|opennv-rosetta-eos:4.35.8M|none|lab-eos|true"
            ):
                raise RuntimeError("guest ownership, image, state, or network boundary mismatch")
            report = run_probe(cid)
            checked_report(report)
            output = cache / "observations.json"
            with output.open("x", encoding="ascii") as stream:
                json.dump(report, stream, indent=2)
                stream.write("\n")
            output.chmod(0o600)
            print(output)
            return report
        finally:
            if process.poll() is None and process.stdin:
                try:
                    process.communicate(input=b"stop\n", timeout=45)
                except subprocess.TimeoutExpired:
                    process.terminate()
                    process.wait(timeout=45)
            if process.poll() is None:
                process.kill()
                process.wait()


if __name__ == "__main__":
    if len(sys.argv) not in {1, 3} or (len(sys.argv) == 3 and sys.argv[1] != "--replay"):
        raise SystemExit(
            "usage: python3 lab/eos/applicability/probe.py [--replay OBSERVATIONS.json]"
        )
    try:
        if len(sys.argv) == 3:
            with Path(sys.argv[2]).open(encoding="ascii") as stream:
                rows = checked_report(json.load(stream))
        else:
            rows = checked_report(live())
        for row in rows:
            print(f"{row['case']}: {row['status']} ({row['actual_prompt']})")
    except Exception as exc:
        print(f"applicability probe failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
