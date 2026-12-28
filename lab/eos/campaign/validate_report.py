#!/usr/bin/env python3
"""Validate and summarize a fixed sanitized cEOS campaign report."""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))


from lab.eos.campaign import run as campaign  # noqa: E402
from opennv_rosetta import parse, translate  # noqa: E402

MAX_REPORT_BYTES = 2_000_000
TOP_LEVEL_FIELDS = {
    "container_name",
    "network_mode",
    "campaign_deadline_seconds",
    "cases",
    "raw_cli_output_retained",
    "overall_status",
    "captured_utc",
}
CASE_SET_FIELD = "case_set_id"
CASE_FIELDS = {
    "id",
    "expected_readback",
    "commands",
    "cli_status",
    "readback",
    "missing",
    "status",
}
NAT_PROMPT_FIELDS = {"prompt_family", "prompt_has_target"}
NAT_PROMPT_FAMILIES = {
    "target_nat_profile",
    "global_config",
    "other_config",
    "privileged_exec",
    "other",
}
COMMAND_FIELDS = {"index", "command", "mode", "status", "attempts"}
CLI_REASONS = set(campaign.CLI_REASONS.values())
COMMAND_STATUSES = {
    "accepted",
    "not_run",
    "static_guard",
    "deadline_expired",
    "prompt_timeout",
    "unexpected_prompt",
    "cli_rejected",
    "retry_limit",
}
CASE_STATUSES = {
    "passed",
    "readback_mismatch",
    "cli_rejected",
    "prompt_mismatch",
    "prompt_timeout",
    "command_failure",
}


class InvalidReport(Exception):
    pass


def _require(condition: bool) -> None:
    if not condition:
        raise InvalidReport


def _is_string_list(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _typed_parse_status(expected: list[str]) -> str:
    if any(line.startswith(" ") for line in expected):
        native = "\n".join(expected) + "\n"
    else:
        native = "".join(
            ("   " if parent else "") + line + "\n"
            for parent, line in campaign.expected_scopes(expected)
        )
    try:
        original = parse("eos", native)
    except Exception:
        return "unsupported"
    try:
        restored = parse("eos", translate("eos", original))
    except Exception:
        return "parse-only"
    return "roundtrip" if restored == original else "parse-only"


def _check_case(record: Any, plan: dict[str, Any]) -> tuple[list[str], list[str]]:
    _require(isinstance(record, dict))
    failure_fields = {"failed_command_index", "failed_command", "failure_category"}
    _require(
        set(record)
        in (
            CASE_FIELDS,
            CASE_FIELDS | failure_fields,
            CASE_FIELDS | failure_fields | NAT_PROMPT_FIELDS,
        )
    )
    _require(record.get("id") == plan["id"])
    expected = plan["expected"]
    _require(record.get("expected_readback") == expected)
    _require(record.get("status") in CASE_STATUSES)
    _require(record.get("cli_status") in COMMAND_STATUSES)
    _require(_is_string_list(record.get("readback")))
    _require(_is_string_list(record.get("missing")))
    if "prompt_family" in record or "prompt_has_target" in record:
        _require("prompt_family" in record and "prompt_has_target" in record)
        _require(record["id"] == "nat44-profile-definition")
        _require(record["cli_status"] in {"cli_rejected", "unexpected_prompt"})
        _require(record["prompt_family"] in NAT_PROMPT_FAMILIES)
        _require(type(record["prompt_has_target"]) is bool)
    readback = record["readback"]
    missing = record["missing"]
    _require(len(readback) == len(set(readback)))
    _require(all(line in expected for line in readback))
    if any(line.startswith(" ") for line in expected):
        _require(campaign.filter_readback("\n".join(readback), expected) == (readback, missing))
    _require(missing == [line for line in expected if line not in set(readback)])

    planned = [*plan["steps"], {"command": "end", "mode": "exec"}]
    commands = record.get("commands")
    _require(isinstance(commands, list) and len(commands) == len(planned))
    missing_commands: list[str] = []
    failed_statuses: list[str] = []
    for index, (entry, step) in enumerate(zip(commands, planned, strict=True)):
        _require(
            isinstance(entry, dict)
            and set(entry) in (COMMAND_FIELDS, COMMAND_FIELDS | {"cli_reason"})
        )
        _require(type(entry["index"]) is int and entry["index"] == index)
        _require(entry["command"] == step["command"])
        _require(entry["mode"] == step["mode"])
        status = entry["status"]
        _require(status in COMMAND_STATUSES)
        if "cli_reason" in entry:
            _require(status == "cli_rejected" and entry["cli_reason"] in CLI_REASONS)
        if status == "cli_rejected":
            _require(entry.get("cli_reason") in CLI_REASONS)
        attempts = entry["attempts"]
        _require(type(attempts) is int)
        max_attempts = step.get("retries", campaign.MAX_UNAVAILABLE_RETRIES) + 1
        if status == "not_run":
            _require(attempts == 0)
            if index < len(plan["steps"]):
                missing_commands.append(step["command"])
        elif status == "accepted":
            _require(1 <= attempts <= max_attempts)
        else:
            _require(1 <= attempts <= max_attempts)
            failed_statuses.append(status)
            if index < len(plan["steps"]):
                missing_commands.append(step["command"])

    cli_status = record["cli_status"]
    status = record["status"]
    _require(commands[-1]["status"] == "accepted")
    if cli_status == "accepted":
        _require(not failed_statuses and not missing_commands)
        _require("failed_command_index" not in record)
    else:
        _require(failed_statuses == [cli_status])
        failed = record.get("failed_command_index")
        _require(type(failed) is int and 0 <= failed < len(plan["steps"]))
        _require(commands[failed]["status"] == cli_status)
        if "prompt_family" in record:
            _require(commands[failed]["mode"] == "nat")
            family = record["prompt_family"]
            _require(family != "target_nat_profile")
            if family in {"global_config", "privileged_exec"}:
                _require(not record["prompt_has_target"])
            if cli_status == "cli_rejected":
                _require(family == "global_config")
        _require(all(c["status"] == "accepted" for c in commands[:failed]))
        _require(all(c["status"] == "not_run" for c in commands[failed + 1 : -1]))
    _require((status == "passed") == (cli_status == "accepted" and not missing))
    _require((status == "readback_mismatch") == (cli_status == "accepted" and bool(missing)))
    _require((status == "cli_rejected") == (cli_status == "cli_rejected"))
    _require((status == "prompt_mismatch") == (cli_status == "unexpected_prompt"))
    _require((status == "prompt_timeout") == (cli_status == "prompt_timeout"))
    if "failed_command_index" in record:
        idx = record["failed_command_index"]
        _require(type(idx) is int and 0 <= idx < len(plan["steps"]))
        _require(record["failed_command"] == plan["steps"][idx]["command"])
        _require(record["failure_category"] == cli_status)
    else:
        _require(not ({"failed_command_index", "failed_command", "failure_category"} & set(record)))
    return missing, missing_commands


def validate_report(path: Path) -> list[tuple[str, str, list[str], list[str], str]]:
    _require(path.is_file())
    _require(path.stat().st_size <= MAX_REPORT_BYTES)
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise InvalidReport from None
    _require(
        isinstance(report, dict)
        and set(report) in (TOP_LEVEL_FIELDS, TOP_LEVEL_FIELDS | {CASE_SET_FIELD})
    )
    case_set_id = report.get(CASE_SET_FIELD, campaign.DEFAULT_CASE_SET_ID)
    try:
        _, plans, _ = campaign.get_case_set(case_set_id)
    except (ValueError, OSError):
        raise InvalidReport from None
    _require(report["container_name"] == campaign.LAB_NAME)
    _require(report["network_mode"] == "none")
    _require(type(report["campaign_deadline_seconds"]) is int)
    _require(report["campaign_deadline_seconds"] == campaign.RUN_DEADLINE_SECONDS)
    _require(report["raw_cli_output_retained"] is False)
    _require(report["overall_status"] in {"passed", "mismatches"})
    _require(isinstance(report["captured_utc"], str))
    try:
        captured = dt.datetime.fromisoformat(report["captured_utc"])
    except ValueError:
        raise InvalidReport from None
    _require(captured.tzinfo is not None)
    _require(captured.isoformat() == report["captured_utc"])

    cases = report["cases"]
    _require(isinstance(cases, list) and len(cases) == len(plans))
    summary = []
    for record, plan in zip(cases, plans, strict=True):
        missing_readback, missing_commands = _check_case(record, plan)
        summary.append(
            (
                plan["id"],
                record["status"],
                missing_readback,
                missing_commands,
                _typed_parse_status(plan["expected"]),
            )
        )
    observed_overall = "passed" if all(row[1] == "passed" for row in summary) else "mismatches"
    _require(report["overall_status"] == observed_overall)
    return summary


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: validate_report.py LOCAL_REPORT_PATH", file=sys.stderr)
        return 2
    try:
        summary = validate_report(Path(sys.argv[1]))
    except (InvalidReport, OSError, ValueError):
        print("report rejected: schema or allowlist mismatch", file=sys.stderr)
        return 1
    for case_id, status, missing_readback, missing_commands, parse_status in summary:
        print(f"{case_id}\t{status}\ttyped-parse={parse_status}")
        for command in dict.fromkeys([*missing_commands, *missing_readback]):
            print(f"missing\t{case_id}\t{command}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
