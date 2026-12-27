"""Check every modeled fixture for idempotent merge and rejection of unknown input."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, ConfigError, merge, parse, parse_xr_session, translate

FIXTURES = Path(__file__).parents[2] / "fixtures"


def modeled_cases():
    for platform in PLATFORMS:
        for collection in ("typed", "baseline", "hardware-baseline"):
            rows = json.loads((FIXTURES / collection / f"{platform}.json").read_text())
            if collection == "typed":
                rows = {row["id"]: {"typed": row["expected"]} for row in rows}
            for key, case in rows.items():
                session = case.get("xr_session")
                model = session["candidate"] if session else case["typed"]
                if model is not None:
                    yield pytest.param(
                        platform, model, session, id=f"{platform}-{collection}-{key}"
                    )


@pytest.mark.parametrize("platform,expected,session", list(modeled_cases()))
def test_self_merge_and_unknown_trailing_statement(platform, expected, session):
    candidate = deepcopy(expected)
    running = deepcopy(expected)
    assert merge(candidate, running) == expected
    assert running == candidate == expected
    text = translate(platform, expected)
    if platform == "sonic":
        rows = json.loads(text)
        rows["UNMODELED_TEST_TABLE"] = {"row": {"field": "value"}}
        damaged = json.dumps(rows)
    else:
        prefix = "set " if platform == "vyos" else ""
        damaged = text.rstrip() + "\n" + prefix + "unmodeled-test-statement\n"
    if session:
        with pytest.raises(ConfigError):
            parse_xr_session(damaged + session["boundary"])
        with pytest.raises(ConfigError):
            parse_xr_session(text + session["boundary"] + "\nunmodeled-test-statement\n")
    else:
        with pytest.raises(ConfigError):
            parse(platform, damaged)
