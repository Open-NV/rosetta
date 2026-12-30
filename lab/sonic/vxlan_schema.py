#!/usr/bin/env python3
"""Quiet, isolated CONFIG_DB checks against the SONiC guest YANG models."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import re
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any, Callable

YANG_DIR = Path("/usr/local/yang-models")
MODEL_PATH = YANG_DIR / "sonic-vxlan.yang"
DOCKER_ENV_FILE = Path("/.dockerenv")
CASE_ID = re.compile(r"sonic-vxlan-[a-z0-9-]{1,52}\Z")
STATUSES = {
    "accepted",
    "accepted-unmodeled-preserved",
    "guard-rejected",
    "invalid-input",
    "model-missing",
    "model-load-rejected",
    "validator-missing",
    "rejected-during-load",
    "rejected-during-validation",
    "unmodeled-field",
    "readback-mismatch",
    "unmodeled-table-dropped",
    "readback-unavailable",
}


def _projection_status(expected: Any, actual: Any) -> str | None:
    """Return a bounded difference class for supplied fields."""
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return "readback-mismatch"
        for key, value in expected.items():
            if key not in actual:
                return "unmodeled-field"
            issue = _projection_status(value, actual[key])
            if issue is not None:
                return issue
        return None
    if isinstance(expected, list):
        return None if isinstance(actual, list) and expected == actual else "readback-mismatch"
    return None if type(expected) is type(actual) and expected == actual else "readback-mismatch"


def _sha256(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _unknown_tables(config: dict[str, Any], table_map: Any) -> dict[str, Any]:
    if not isinstance(table_map, dict):
        return {}
    return {name: value for name, value in config.items() if name not in table_map}


def _one_case(
    config: Any,
    sonic_class: Callable[..., Any] | None,
    yang_dir: Path,
) -> str:
    if not isinstance(config, dict) or any(not isinstance(k, str) for k in config):
        return "invalid-input"
    if sonic_class is None:
        return "validator-missing"
    sink = io.StringIO()
    try:
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            validator = sonic_class(str(yang_dir), print_log_enabled=False)
    except TypeError:
        try:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                validator = sonic_class(str(yang_dir), print_log_enabled=False, debug=False)
        except Exception:
            return "model-load-rejected"
    except Exception:
        return "model-load-rejected"

    if not all(
        callable(getattr(validator, name, None))
        for name in ("loadYangModel", "loadData", "validate_data_tree", "getData")
    ):
        return "validator-missing"

    # The guest API writes diagnostics to stdout/stderr even in some quiet paths.
    # Discard both streams; statuses never include exception text.
    try:
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            if validator.loadYangModel() is False:
                return "model-load-rejected"
    except Exception:
        return "model-load-rejected"

    try:
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            if validator.loadData(deepcopy(config), quiet=True) is False:
                return "rejected-during-load"
    except Exception:
        return "rejected-during-load"

    try:
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            if validator.validate_data_tree() is False:
                return "rejected-during-validation"
    except Exception:
        return "rejected-during-validation"

    try:
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            translated = validator.getData()
    except Exception:
        return "readback-unavailable"

    table_map = getattr(validator, "confDbYangMap", None)
    if not isinstance(table_map, dict):
        return "validator-missing"
    unknown = _unknown_tables(config, table_map)
    modeled = {table: rows for table, rows in config.items() if table not in unknown}
    issue = _projection_status(modeled, translated)
    if issue is not None:
        return issue

    if unknown:
        preserved = getattr(validator, "tablesWithOutYang", None)
        if not isinstance(preserved, dict) or any(
            preserved.get(k) != v for k, v in unknown.items()
        ):
            return "unmodeled-table-dropped"
        return "accepted-unmodeled-preserved"
    return "accepted"


def validate_cases(
    cases: Any,
    *,
    sonic_class: Callable[..., Any] | None,
    model_path: Path = MODEL_PATH,
    yang_dir: Path = YANG_DIR,
    isolated: bool = True,
) -> dict[str, Any]:
    model_digest = _sha256(model_path)
    results: dict[str, str] = {}
    if not isolated:
        if isinstance(cases, dict):
            for case_id in cases:
                if isinstance(case_id, str) and CASE_ID.fullmatch(case_id):
                    results[case_id] = "guard-rejected"
        return {"model_sha256": model_digest, "results": results}
    if model_digest is None:
        if isinstance(cases, dict):
            for case_id in cases:
                if isinstance(case_id, str) and CASE_ID.fullmatch(case_id):
                    results[case_id] = "model-missing"
        return {"model_sha256": None, "results": results}
    if not isinstance(cases, dict):
        return {"model_sha256": model_digest, "results": {}}

    for case_id, config in cases.items():
        if not isinstance(case_id, str) or CASE_ID.fullmatch(case_id) is None:
            continue
        status = _one_case(config, sonic_class, yang_dir)
        results[case_id] = status if status in STATUSES else "validator-missing"
    return {"model_sha256": model_digest, "results": results}


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    input_path = Path(args[0]) if len(args) == 1 else None
    try:
        cases = json.loads(input_path.read_text(encoding="utf-8")) if input_path else None
    except (OSError, UnicodeError, json.JSONDecodeError):
        cases = None
    isolated = (
        os.environ.get("OPENNV_SONIC_DISPOSABLE") == "isolated-config-db"
        and DOCKER_ENV_FILE.is_file()
    )
    with suppress_library_output():
        result = _execute(isolated, cases)
    sys.stdout.write(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n")
    return 0


@contextlib.contextmanager
def suppress_library_output():
    """Also discard C-level validator diagnostics before returning the result."""
    saved = [os.dup(1), os.dup(2)]
    try:
        with open(os.devnull, "wb") as sink:
            for fd in (1, 2):
                os.dup2(sink.fileno(), fd)
            yield
    finally:
        for fd, original in enumerate(saved, 1):
            os.dup2(original, fd)
            os.close(original)


def _execute(isolated, cases):
    sonic_class = None
    if isolated:
        try:
            sink = io.StringIO()
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                import sonic_yang

            sonic_class = sonic_yang.SonicYang
        except Exception:
            sonic_class = None
    result = validate_cases(
        cases,
        sonic_class=sonic_class,
        model_path=MODEL_PATH,
        yang_dir=YANG_DIR,
        isolated=isolated,
    )
    return result


if __name__ == "__main__":
    raise SystemExit(main())
