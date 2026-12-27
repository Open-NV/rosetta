"""Operational samples are static negative tests. Never execute them."""

import csv
import re
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, ConfigError, parse
from tools.operations import index

ROOT = Path(__file__).resolve().parents[2]
OPS = index()
CASES = [(platform, case) for (platform, _), rows in OPS.items() for case in rows]


@pytest.mark.parametrize("platform,case", CASES, ids=[case["id"] for _, case in CASES])
def test_diagnostic_examples_fail_strict_configuration_parse(platform, case):
    assert set(case) == {"id", "feature", "source", "assumption", "native"}
    assert case["source"].startswith("https://") and len(case["assumption"]) > 45
    assert re.fullmatch(platform.replace("_", "-") + r"-[a-z0-9-]+", case["id"])
    command = case["native"]
    if command.startswith("GET "):
        assert platform == "iosxe_sdwan" and case["feature"] == "Vendor APIs"
        assert case["source"].startswith("https://developer.cisco.com/docs/sdwan/")
        assert command in {
            "GET /dataservice/device",
            "GET /dataservice/device/interface?deviceId=192.0.2.10",
        }
    else:
        assert re.fullmatch(
            r"(?:show|ethanalyzer|monitor traffic|tcpdump|traceroute|ping) [A-Za-z0-9. /:_-]+",
            command,
        )
    with pytest.raises(ConfigError):
        parse(platform, command + "\n")


def test_ops_index_is_complete_and_does_not_close_a_gap():
    assert {p for p, _ in OPS} == set(PLATFORMS)
    assert len({case["id"] for _, case in CASES}) == len(CASES)
    with (ROOT / "inventory/gaps.csv").open() as f:
        rows = {(r["platform"], r["feature"]): r for r in csv.DictReader(f)}
    assert set(OPS) == {k for k, r in rows.items() if r["operational_examples"]}
    for key, cases in OPS.items():
        row = rows[key]
        assert row["operational_examples"].split() == [c["id"] for c in cases]
        if row["primary_case"] == "missing" and row["lab_plan"] not in {"N", "-"}:
            assert "example" in row["open_checks"]
