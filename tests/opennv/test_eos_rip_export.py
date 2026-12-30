"""Offline regression checks for the active cEOS RIPv2 export trial."""

from pathlib import Path

import pytest

from lab.eos.rip.export import run


def test_fixed_export_candidate_is_digest_bound_and_has_complementary_exact_permits():
    raw, expected = run.checked_config()
    assert expected == [line for line in raw if line != " no shutdown"]
    assert "ip prefix-list RIP-EXPORT-24 seq 10 permit 203.0.113.0/24" in expected
    assert "ip prefix-list RIP-EXPORT-25 seq 10 permit 198.51.100.128/25" in expected
    assert "route-map RIP-EXPORT permit 10" in expected
    assert " match ip address prefix-list RIP-EXPORT-24" in raw
    assert "route-map RIP-EXPORT permit 20" in expected
    assert " match ip address prefix-list RIP-EXPORT-25" in raw
    assert "ip route 198.18.5.0/24 Null0" in expected
    assert sum(line.strip() == "redistribute static route-map RIP-EXPORT" for line in expected) == 1
    assert sum(line.strip() == "shutdown" for line in expected) == 1


def test_candidate_digest_mismatch_fails_closed(monkeypatch, tmp_path):
    source = tmp_path / "candidate.cfg"
    source.write_text("ip routing\n", encoding="utf-8")
    monkeypatch.setattr(run, "CONFIG_PATH", source)
    with pytest.raises(run.ExportError, match="fixed_input_digest_mismatch"):
        run.checked_config()


@pytest.mark.parametrize(
    "shutdown,active,withdrawn,poisons,passed",
    [
        ("00", "11", "00", {"203.0.113.0/24", "198.51.100.128/25"}, True),
        ("01", "11", "00", {"203.0.113.0/24", "198.51.100.128/25"}, False),
        ("00", "10", "00", {"203.0.113.0/24", "198.51.100.128/25"}, False),
        ("00", "11", "01", {"203.0.113.0/24", "198.51.100.128/25"}, False),
        ("00", "11", "00", {"203.0.113.0/24"}, False),
    ],
)
def test_simulated_peer_observation_requires_shutdown_active_and_withdrawal_proof(
    shutdown, active, withdrawn, poisons, passed
):
    assert run.passed_observations(shutdown, active, withdrawn, poisons) is passed


def test_peer_worker_has_fixed_window_bounds_and_prefix_allowlist():
    source = Path(run.__file__).with_name("peer_worker.py").read_text(encoding="utf-8")
    assert 'PREFIXES = ("203.0.113.0/24", "198.51.100.128/25")' in source
    assert "MAX_WINDOW = 85" in source
    assert "unexpected_live_prefix" in source


def test_static_route_projection_requires_both_permitted_routes_and_the_denied_route():
    expected = ("203.0.113.0/24", "198.51.100.128/25", "198.18.5.0/24")
    table = {prefix: {"routeType": "static"} for prefix in expected}

    table["192.0.2.100/30"] = {"routeType": "connected", "vias": [{"interface": "Ethernet1"}]}
    filtered = {prefix: row.copy() for prefix, row in table.items()}
    assert run.verify_static_routes(table, filtered) == list(expected)
    with pytest.raises(run.ExportError, match="static_route_not_installed"):
        run.verify_static_routes(table, {})
    for prefix in expected:
        filtered[prefix]["routeType"] = table[prefix]["routeType"] = "staticDrop"
    assert run.verify_static_routes(table, filtered) == list(expected)
    table[expected[-1]]["routeType"] = "connected"
    with pytest.raises(run.ExportError, match="static_route_not_installed"):
        run.verify_static_routes(table, filtered)


def test_readback_requires_exact_route_map_parent_scope():
    expected = ["route-map RIP-EXPORT permit 10", " match ip address prefix-list RIP-EXPORT-24"]

    class FakeCli:
        def command(self, command, mode):
            assert command == "show running-config"
            assert mode == "exec"
            return "route-map RIP-OTHER permit 10\n match ip address prefix-list RIP-EXPORT-24\n"

    with pytest.raises(run.ExportError, match="fixed_config_readback_mismatch"):
        run.readback(FakeCli(), expected)
