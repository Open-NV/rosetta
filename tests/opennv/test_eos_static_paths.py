"""Replay the saved EOS static routing observations, including the original VRF failure and recovery."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from lab.eos.static_paths import probe
from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2]
OUT = BASE / "fixtures/captures/eos/static-paths"
TRIALS = [json.loads((OUT / f"trial-{n}/observations.json").read_bytes()) for n in (1, 2, 3)]
# Independent expectations from the trial plan. Tuple positions are global and named paths.
PHASES = {
    "empty": ((), False),
    "both": ((1, 2), True),
    "one-default": ((2,), True),
    "red-only": ((), True),
    "restored": ((1, 2), True),
    "default-only": ((1, 2), False),
    "cleared": ((), False),
}
PREFIXES = ("203.0.113.0/24", "2001:db8:99::/64")
GATEWAYS = {
    1: ("192.0.2.102", "2001:db8:1::2"),
    2: ("198.51.100.2", "2001:db8:2::2"),
    3: ("198.51.100.10", "2001:db8:3::2"),
}


def test_trials_ran_sequentially_and_no_trial_passed_the_named_vrf_check():
    last = None
    for n, obs in enumerate(TRIALS, 1):
        directory = OUT / f"trial-{n}"
        meta = json.loads((directory / "provenance.json").read_bytes())
        assert meta["container"] == {
            "network": "none",
            "cpu_limit": 1,
            "memory_limit_bytes": 3221225472,
            "mounts": 0,
        }
        assert meta["removed"] is True and meta["exit_status"] == 1 and obs["complete"] is False
        start, end = (datetime.fromisoformat(meta[k]) for k in ("started_utc", "finished_utc"))
        assert last is None or last < start
        assert (
            start
            <= datetime.fromisoformat(obs["started"])
            < datetime.fromisoformat(obs["finished"])
            <= end
        )
        last = end
        assert set(meta["example_sha256"]) == {
            "examples/sonic-static.json",
            "examples/eos-static.cfg",
        }
        assert set(meta["artifact_sha256"]) == (
            {"observations.json", "membership.json"} if n == 3 else {"observations.json"}
        )
        for key, folder in (("artifact_sha256", directory), ("example_sha256", BASE)):
            for path, digest in meta[key].items():
                assert hashlib.sha256((folder / path).read_bytes()).hexdigest() == digest
        assert [s["stage"] for s in obs["stages"]] == list(PHASES)[: 7 if n == 3 else 2]
        assert all(s["readback"] == s["repeat"] for s in obs["stages"])
        assert obs["stages"][1]["accepted"] == probe.example()
        assert obs["stages"][1]["readback"]["config"] == sorted(probe.example())
        assert all(not x["VrfRED"] for x in obs["stages"][1]["readback"]["tables"].values())
    for index, profiles in enumerate(((1, 0), (2, 2), (2, 2))):
        tables = TRIALS[index]["stages"][1]["readback"]["tables"]
        assert tuple(len(tables[p]["default"]) for p in PREFIXES) == profiles


@pytest.mark.parametrize("phase", PHASES)
def test_default_table_follows_changes_while_the_named_table_lacks_paths(phase):
    row = next(x for x in TRIALS[2]["stages"] if x["stage"] == phase)
    observed = row["readback"]
    global_paths, named = PHASES[phase]
    assert row["matched"] is (not named)
    assert (observed == probe.expected(probe.STAGES[phase])) is (not named)
    for i, prefix in enumerate(PREFIXES):
        commands = [c for c in observed["config"] if prefix in c.split()]
        assert {c.split()[-1] for c in commands if " vrf " not in c} == {
            GATEWAYS[n][i] for n in global_paths
        }
        assert {c.split()[-1] for c in commands if " vrf VrfRED " in c} == (
            {GATEWAYS[3][i]} if named else set()
        )
        assert observed["tables"][prefix] == {
            "default": [
                {"interface": f"Ethernet{n}", "address": GATEWAYS[n][i]} for n in global_paths
            ],
            "VrfRED": [],
        }
    if observed["config"]:
        # Include the separately provisioned declaration alongside the selected route lines.
        fragment = "vrf instance VrfRED\n!\n" + "\n".join(observed["config"]) + "\n"
        tree = to_openconfig(parse("eos", fragment), platform="eos")
        nxos = translate("nxos", from_openconfig(tree, platform="nxos"))
        assert to_openconfig(parse("nxos", nxos), platform="nxos") == tree


def test_port_configuration_and_membership_disagree_for_both_families():
    sample = json.loads((OUT / "trial-3/membership.json").read_bytes())
    obs = TRIALS[2]
    assert obs["started"] < sample["sampled"] < sample["finished"] < obs["finished"]
    assert sample["connected"] is True
    assert sample["settings"] == [
        "interface Ethernet3",
        "no switchport",
        "vrf VrfRED",
        "ip address 198.51.100.9/29",
        "ipv6 address 2001:db8:3::1/64",
    ]
    assert sample["VrfRED"] == {"vrfState": "up", "interfacesV4": [], "interfacesV6": []}
    assert obs["peers"]["labaccess3"] == list(GATEWAYS[3])
    for family in ("ip", "ipv6"):
        for row in obs["stages"]:
            if "red_status" in row:
                assert row["red_status"][family] == {
                    "connected": False,
                    "neighbor": False,
                    "destination": False,
                }


def test_probe_rejects_other_paths_and_unknown_variations():
    via = {"interface": "Ethernet2", "nexthopAddr": "198.51.100.2"}
    route = {"routeType": "static", "vias": [via]}
    body = {"routes": {PREFIXES[0]: route}}
    sample = {"vrfs": {"default": body, "VrfRED": {"routes": {}}}}
    assert probe.project(sample, "ip") == {
        "default": [{"interface": "Ethernet2", "address": "198.51.100.2"}],
        "VrfRED": [],
    }
    via["interface"] = "Ethernet3"
    with pytest.raises(probe.CampaignError):
        probe.project(sample, "ip")
    with pytest.raises(probe.CampaignError):
        probe.selected("ip route 203.0.113.0/24 192.0.2.102 200")


def test_fixed_lab_installs_overlapping_routes_and_withdraws_them_independently():
    directory = OUT / "trial-6"
    obs = json.loads((directory / "observations.json").read_text())
    previous = json.loads((OUT / "trial-4/observations.json").read_text())
    assert obs["complete"] and obs["peers"] == previous["peers"]
    assert obs["echo_responses"] == dict.fromkeys(GATEWAYS[3], 2)
    assert [row["stage"] for row in obs["stages"]] == list(PHASES)
    assert obs["stages"][1]["accepted"] == probe.example()
    for row, old in zip(obs["stages"], previous["stages"], strict=True):
        phase = row["stage"]
        assert row["accepted"] == old["accepted"]
        assert row["readback"]["config"] == old["readback"]["config"]
        assert row["matched"] and row["readback"] == row["repeat"] == probe.expected(
            probe.STAGES[phase]
        )
        ports, red = PHASES[phase]
        for i, prefix in enumerate(PREFIXES):
            assert row["readback"]["tables"][prefix] == {
                "default": [
                    {"interface": f"Ethernet{n}", "address": GATEWAYS[n][i]} for n in ports
                ],
                "VrfRED": [{"interface": "Ethernet3", "address": GATEWAYS[3][i]}] if red else [],
            }
        if phase in {"both", "red-only", "default-only"}:
            for family in ("ip", "ipv6"):
                assert row["red_status"][family] == {
                    "connected": True,
                    "neighbor": True,
                    "destination": red,
                }
            for key in ("interfacesV4", "interfacesV6"):
                assert row["members"]["default"][key] == ["Ethernet1", "Ethernet2"]
                assert row["members"]["VrfRED"][key] == ["Ethernet3"]
