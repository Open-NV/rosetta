"""Controller-only OMP path limit stays outside the managed cEdge model."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate

EDGE = "iosxe_sdwan"
CASE_ID = "iosxe-sdwan-controller-omp-send-path-limit"
CASES = json.loads((Path(__file__).parents[2] / "fixtures/research/iosxe_sdwan.json").read_text())
CONTROLLER_CASE = next(case for case in CASES if case["id"] == CASE_ID)


def test_saved_controller_omp_send_path_limit_is_not_a_managed_edge_command():
    native = CONTROLLER_CASE["native"]
    assert native.splitlines() == ["omp", " controller-send-path-limit 128"]
    with pytest.raises(ConfigError):
        parse(EDGE, native)

    wrapped = "sdwan\n " + native.replace("\n", "\n ")
    for value in ("128", "16"):
        with pytest.raises(ConfigError):
            parse(EDGE, wrapped.replace("128", value))


@pytest.mark.parametrize("limit", [1, 32])
def test_edge_omp_send_path_limit_roundtrips_and_wrong_readback_is_detected(limit):
    native = f"sdwan\n omp\n  send-path-limit {limit}\n"
    candidate = parse(EDGE, native)
    rendered = translate(EDGE, candidate)
    assert parse(EDGE, rendered) == candidate

    wrong = 32 if limit == 1 else 1
    result = check_device(EDGE, native, readback=native.replace(str(limit), str(wrong)))
    assert result.comparison == "different"
