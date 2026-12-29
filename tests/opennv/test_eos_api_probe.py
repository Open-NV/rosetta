"""Exercise the offline allowlist and prompt boundaries of the cEOS API experiment."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lab.eos.apis import probe


def test_fixed_cli_steps_and_separate_phases():
    assert probe.SIGNATURE == "4f876096d1eec00c3203d2910a2effba1df0e3b136b641cad34a8366c9a333d1"
    assert len(probe.PLAN) == 24
    for phase, paths in probe.PHASES.items():
        assert (probe.ROOT / (phase + ".txt")).read_text() == probe.commands(paths)
    assert probe.RESTORED == tuple(p for p in probe.NAMED if p[-1].startswith("port "))
    assert not {p[-1] for p in probe.CHANGED} & {p[-1] for p in probe.RESTORED}
    with pytest.raises(ValueError):
        probe.apply(None, (probe.GNMI, "transport grpc OTHER"))


def test_scoped_readback_ignores_banner_text_and_never_preserves_unknown_data():
    config = """banner motd
management api gnmi
   transport grpc LABRPC
      port 16030
EOF
!
management api netconf
   transport ssh LABSSH
      port 16030
      private not-allowed
!
management api gnmi
   transport grpc LABRPC
      port 16031
"""
    data = probe.project(config)
    assert data == {"indices": [10, 11, 4, 5, 18], "unexpected": 2, "duplicates": 0}
    assert probe.selected(data) == (
        "management api netconf\n   transport ssh LABSSH\n"
        "management api gnmi\n   transport grpc LABRPC\n      port 16031\n"
    )
    assert "private" not in json.dumps(data)
    with pytest.raises(ValueError):
        probe.project("banner login\nprivate\n")


@pytest.mark.parametrize("indices", [[3], [11, 12], [4, 11, 12], [4, 5, 7, 7], [-1], [True], [24]])
def test_reconstruction_refuses_unknown_or_wrong_parent(indices):
    with pytest.raises(ValueError):
        probe.selected({"indices": indices})


def test_status_has_independent_enabled_and_listener_observations():
    assert probe.status("Enabled: Yes\nServer: running on port 16030, in LAB-API VRF\n") == {
        "enabled": "yes",
        "servers": [[16030, "LAB-API"]],
    }
    assert probe.status(
        "Enabled: unknown\nServer: running on port 16030, in private VRF\nServer: running on port 1, in default VRF"
    ) == {"enabled": "unknown", "servers": []}


def test_probe_runs_under_owned_isolated_guest():
    text = (Path(__file__).parents[2] / "lab/eos/run.sh").read_text()
    for token in (
        "apis) start_container apis ;;",
        "--network none",
        "--cpus 1",
        "--memory 3g",
        "trap cleanup_on_exit EXIT",
    ):
        assert token in text


def test_binding_trial_is_a_distinct_fixed_plan():
    assert (
        probe.signature(probe.BINDINGS)
        == "a0cb0e652962c876a6265331debb141e959d9fa6135ca50c02e4ccc932ecdad2"
    )
    assert {p[0] for p in probe.BINDING_PLAN} == probe.HEADERS
    for phase, paths in probe.BINDINGS.items():
        assert (probe.ROOT / (phase + ".txt")).read_text() == probe.commands(paths)
    with pytest.raises(ValueError):
        probe.apply(None, probe.BINDINGS["resumed"][0])
    with pytest.raises(ValueError):
        probe.apply(None, probe.NAMED[0], dict(probe.PHASES))
    for path in probe.BINDING_PLAN:
        cfg = "".join("   " * i + line + "\n" for i, line in enumerate(path))
        result = probe.project(cfg, probe.BINDING_PLAN)
        assert not result["unexpected"]
        assert probe.selected(result, probe.BINDING_PLAN) == cfg
    assert (
        "bindings) start_container bindings ;;"
        in (Path(__file__).parents[2] / "lab/eos/run.sh").read_text()
    )
