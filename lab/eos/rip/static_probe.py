#!/usr/bin/env python3
"""Serial, no-peer cEOS readbacks for the two fixed static RIP candidates."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "fixtures/research/eos.json"
EXPECTED_DIGESTS = {
    "eos-rip-static-redistribution-rfc5737-24": "5786204df6a5656e9b85c06c8839282a7eeae2f289e59c2bbec9f4302631ddd0",
    "eos-rip-static-redistribution-rfc5737-25": "f147ae23718c38f9fad9b6b9a213bd5c858c131063637ad5ed5ffb01998a6a09",
}
RUN_DEADLINE_SECONDS = 540
OWNER_LABEL = "lab-eos"
LAB_NAME = "opennv-rosetta-lab"

EOS_DIR = Path(__file__).resolve().parents[1]
for import_root in (ROOT, EOS_DIR):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))

from campaign.run import _scoped_lines, filter_readback, verify_owned_container  # noqa: E402
from cli_session import CLI_ERROR_RE, CliPty  # noqa: E402

from opennv_rosetta import parse  # noqa: E402
from opennv_rosetta.references import check_references  # noqa: E402


class ProbeError(RuntimeError):
    pass


class CliAdapter:
    """Prompt-check the RIP router submode without retaining device output."""

    def __init__(self, container_id: str):
        self.pty = CliPty(container_id)
        try:
            prompt, _ = self.pty.wait_prompt(timeout=90)
            match = re.fullmatch(r"([A-Za-z0-9_.:-]+)#", prompt)
            if not match:
                raise ProbeError("unexpected_initial_prompt")
            self.hostname = match[1]
        except Exception:
            self.pty.close()
            raise

    def close(self) -> None:
        self.pty.close()

    def command(self, command: str, mode: str) -> str:
        if mode != "rip":
            try:
                return self.pty.command(command, mode, self.hostname)
            except RuntimeError as exc:
                detail = str(exc)
                if "unavailable command" in detail.lower():
                    raise ProbeError("unavailable_command") from None
                if "rejected a synthetic command" in detail:
                    raise ProbeError("cli_rejected") from None
                if "unexpected prompt" in detail:
                    raise ProbeError("prompt_mismatch") from None
                raise ProbeError("session_error") from None
        os.write(self.pty.master, command.encode("ascii") + b"\n")
        prompt, response = self.pty.wait_prompt(timeout=60)
        if CLI_ERROR_RE.search(response):
            raise ProbeError("cli_rejected")
        if not re.fullmatch(re.escape(self.hostname) + r"\(config-router-rip\)#", prompt):
            raise ProbeError("prompt_mismatch")
        return ""


def load_cases(path: Path = SOURCE) -> list[dict[str, Any]]:
    try:
        records = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ProbeError("fixed_candidate_source_unavailable") from exc
    found = {item.get("id"): item for item in records if isinstance(item, dict)}
    if set(EXPECTED_DIGESTS) - found.keys():
        raise ProbeError("fixed_candidate_missing")
    cases = []
    for case_id, expected_digest in EXPECTED_DIGESTS.items():
        case = found[case_id]
        native = case.get("native")
        if (
            case.get("feature") != "policy-controlled-static-redistribution"
            or not isinstance(native, str)
            or hashlib.sha256(native.encode()).hexdigest() != expected_digest
        ):
            raise ProbeError("fixed_candidate_digest_mismatch")
        try:
            model = parse("eos", native)
        except Exception as exc:
            raise ProbeError("fixed_candidate_parse_failed") from exc
        if check_references(model):
            raise ProbeError("fixed_candidate_references_unresolved")
        expected = [line for line in native.splitlines() if line.strip()]
        if not expected or len([line.strip() for line in expected]) != len(
            set(line.strip() for line in expected)
        ):
            raise ProbeError("fixed_candidate_allowlist_invalid")
        cases.append(
            {
                "id": case_id,
                "native": native,
                "expected": expected,
                "candidate_sha256": expected_digest,
                "steps": candidate_steps(expected),
                "cleanup": cleanup_steps(expected),
            }
        )
    return cases


def candidate_steps(expected: list[str]) -> list[tuple[str, str]]:
    steps: list[tuple[str, str]] = []
    mode = "global"
    for raw_line in expected:
        line = raw_line.strip()
        if mode == "route-map" and not raw_line[:1].isspace():
            steps.append(("exit", "global"))
            mode = "global"
        if mode == "interface" and not raw_line[:1].isspace():
            steps.append(("exit", "global"))
            mode = "global"
        if line.startswith("route-map "):
            steps.append((line, "route-map"))
            mode = "route-map"
        elif mode == "route-map" and raw_line[:1].isspace():
            steps.append((line, "route-map"))
        elif line.startswith("interface "):
            steps.append((line, "interface"))
            mode = "interface"
        elif line.startswith("router rip"):
            steps.append((line, "rip"))
            mode = "rip"
        elif mode == "interface" and raw_line[:1].isspace():
            steps.append((line, "interface"))
        elif mode == "rip" and raw_line[:1].isspace():
            steps.append((line, "rip"))
        elif mode == "global":
            steps.append((line, "global"))
        else:
            raise ProbeError("fixed_candidate_hierarchy_invalid")
    return steps


def cleanup_steps(expected: list[str]) -> list[tuple[str, str]]:
    route_map = next(line for line in expected if line.startswith("route-map ")).split()
    interface = next(line for line in expected if line.startswith("interface ")).split()[1]
    static_route = next(line for line in expected if line.startswith("ip route "))
    prefix_list = next(line for line in expected if line.startswith("ip prefix-list ")).split()[2]
    return [
        ("no router rip", "global"),
        ("no " + static_route, "global"),
        (f"no route-map {route_map[1]} {route_map[2]} {route_map[3]}", "global"),
        (f"no ip prefix-list {prefix_list}", "global"),
        (f"default interface {interface}", "global"),
    ]


def filter_expected(config: str, expected: list[str]) -> list[str]:
    actual, _ = filter_readback(config, expected)
    return actual


def _candidate_paths(config: str):
    """Inspect only the fixed RIP, interface, policy and prefix scopes."""
    for path, _ in _scoped_lines(config.splitlines()):
        root = path[0]
        if (
            root in {"interface Ethernet1", "interface Ethernet2"}
            or root == "router rip"
            or root.startswith(
                (
                    "route-map RIP-STATIC-",
                    "ip prefix-list RIP-STATIC-",
                    "ip route 203.0.113.0/24 ",
                    "ip route 198.51.100.128/25 ",
                )
            )
        ):
            yield path


def _extras(config: str, expected: list[str]) -> list[tuple[str, ...]]:
    # The image can report an otherwise empty port as shutdown. Never
    # include unexpected CLI text in the evidence, even on failure.
    allowed = set(dict(_scoped_lines(expected)))
    for interface in ("interface Ethernet1", "interface Ethernet2"):
        allowed.add((interface,))
        allowed.add((interface, "shutdown"))
    return [path for path in _candidate_paths(config) if path not in allowed]


def collides(config: str) -> bool:
    return bool(_extras(config, []))


def explicit_ip_routing(config: str) -> str:
    values = {
        path[0]
        for path, _ in _scoped_lines(config.splitlines())
        if len(path) == 1 and path[0] in {"ip routing", "no ip routing"}
    }
    if len(values) > 1:
        raise ProbeError("ip_routing_state_ambiguous")
    return next(iter(values), "default-unspecified")


def _run_steps(cli: Any, steps: list[tuple[str, str]], deadline: float) -> list[dict[str, Any]]:
    results = []
    for index, (command, mode) in enumerate(steps):
        if time.monotonic() >= deadline:
            results.append({"index": index, "status": "deadline_expired"})
            break
        # During startup EOS can present its CLI before routing is ready.
        # Only retry this explicit readiness diagnostic on the setup command.
        retries = 0
        while True:
            try:
                cli.command(command, mode)
                status = "accepted"
            except Exception as exc:
                status = exc.args[0] if isinstance(exc, ProbeError) else "session_error"
            if (
                (command, mode, status) != ("ip routing", "global", "unavailable_command")
                or retries >= 6
                or time.monotonic() + 15 >= deadline
            ):
                break
            retries += 1
            time.sleep(15)
        results.append({"index": index, "status": status, "unavailable_retries": retries})
        if status != "accepted":
            break
    return results


def run_probe(
    container_id: str,
    evidence_path: Path,
    *,
    session_factory: Callable[[str], Any] = CliAdapter,
    ownership_check: Callable[[str], None] = verify_owned_container,
) -> tuple[int, dict[str, Any]]:
    ownership_check(container_id)
    deadline = time.monotonic() + RUN_DEADLINE_SECONDS
    report: dict[str, Any] = {
        "container_name": LAB_NAME,
        "network_mode": "none",
        "serial_cli_only": True,
        "raw_cli_output_retained": False,
        "traffic_generated": False,
        "candidate_cases": [],
    }
    cli = None
    try:
        cases = load_cases()
        cli = session_factory(container_id)
        cli.command("terminal length 0", "exec")
        cli.command("configure", "global")
        cli.command("end", "exec")
        initial_config = cli.command("show running-config", "exec")
        routing_state = explicit_ip_routing(initial_config)
        report["ip_routing_initial"] = routing_state

        for case in cases:
            item = {
                "id": case["id"],
                "candidate_sha256": case["candidate_sha256"],
                "expected_readback": case["expected"],
                "baseline": {"status": "not_run", "matched_candidate_lines": []},
                "commands": [],
                "routing_setup": [],
                "readback": {"status": "not_run", "matched_lines": [], "missing_lines": []},
                "cleanup": [],
            }
            report["candidate_cases"].append(item)
            baseline = cli.command("show running-config", "exec")
            if collides(baseline):
                item["baseline"]["status"] = "collision"
                item["baseline"]["matched_candidate_lines"] = filter_expected(
                    baseline, case["expected"]
                )
                item["status"] = "preflight_collision"
                break
            item["baseline"]["status"] = "clear"

            cli.command("configure", "global")
            if routing_state == "no ip routing":
                item["routing_setup"] = _run_steps(cli, [("ip routing", "global")], deadline)
            if all(row["status"] == "accepted" for row in item["routing_setup"]):
                item["commands"] = _run_steps(cli, case["steps"], deadline)
            cli.command("end", "exec")
            readback = cli.command("show running-config", "exec")
            matched = filter_expected(readback, case["expected"])
            missing = [line for line in case["expected"] if line not in set(matched)]
            extras = _extras(readback, case["expected"])
            # A default shutdown is a separate observation. It prevents
            # route exchange and must remain visible in a readback replay.
            shutdown = extras == [("router rip", "shutdown")]
            extra = len(extras)
            known = {
                "version 2",
                "no auto-summary",
                "no shutdown",
                "shutdown",
                "redistribute connected",
                "redistribute static",
            }
            diagnostics = [
                {
                    "scope": path[0].split()[0]
                    if path[0].split()[0] in {"interface", "router", "ip", "route-map"}
                    else "other",
                    "command": path[-1] if path[-1] in known else "other",
                }
                for path in extras
            ]
            item["readback"] = {
                "status": "matched-with-rip-shutdown"
                if not missing and shutdown
                else "matched"
                if not missing and not extra
                else "different",
                "additional_settings": diagnostics,
                "extra_count": extra,
                "matched_lines": matched,
                "missing_lines": missing,
            }

            cli.command("configure", "global")
            item["cleanup"] = _run_steps(cli, case["cleanup"], deadline)
            if routing_state == "no ip routing":
                item["cleanup"].extend(_run_steps(cli, [("no ip routing", "global")], deadline))
            cli.command("end", "exec")
            after_cleanup = cli.command("show running-config", "exec")
            item["ip_routing_after_cleanup"] = explicit_ip_routing(after_cleanup)
            item["cleanup_verified"] = (
                not collides(after_cleanup) and item["ip_routing_after_cleanup"] == routing_state
            )
            accepted = all(row["status"] == "accepted" for row in item["commands"])
            setup_ok = all(row["status"] == "accepted" for row in item["routing_setup"])
            cleaned = all(row["status"] == "accepted" for row in item["cleanup"])
            item["status"] = (
                "passed"
                if accepted
                and setup_ok
                and not missing
                and (not extra or shutdown)
                and cleaned
                and item["cleanup_verified"]
                else "mismatches"
            )
            if item["status"] != "passed":
                break

        report["overall_status"] = (
            "passed"
            if len(report["candidate_cases"]) == len(EXPECTED_DIGESTS)
            and all(item.get("status") == "passed" for item in report["candidate_cases"])
            else "mismatches"
        )
    except Exception as exc:
        report["overall_status"] = "preflight_or_session_failure"
        report["failure_category"] = (
            exc.args[0] if isinstance(exc, ProbeError) else type(exc).__name__
        )
    finally:
        if cli is not None:
            cli.close()
    report["captured_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
    evidence_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(evidence_path.parent, 0o700)
    if evidence_path.exists():
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        evidence_path = evidence_path.with_name(
            f"{evidence_path.stem}-{stamp}-{uuid.uuid4().hex[:8]}{evidence_path.suffix}"
        )
    fd = os.open(evidence_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as output:
        json.dump(report, output, indent=2)
        output.write("\n")
    print(f"rip_static_status={report['overall_status']}")
    print(f"sanitized_rip_static_evidence={evidence_path}")
    return (0 if report["overall_status"] == "passed" else 1), report


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: static_probe.py CONTAINER_ID EVIDENCE_PATH", file=sys.stderr)
        return 2
    try:
        status, _ = run_probe(sys.argv[1], Path(sys.argv[2]))
        return status
    except Exception as exc:
        print(
            "cEOS static RIP probe failed before evidence: "
            + (exc.args[0] if isinstance(exc, ProbeError) else type(exc).__name__),
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
