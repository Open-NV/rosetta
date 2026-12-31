"""Replay cEOS address changes, including reordered secondary addresses."""

import hashlib
import json
from datetime import datetime
from ipaddress import ip_interface
from pathlib import Path

import pytest

from lab.eos.secondary import probe
from opennv_rosetta import check_device, parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2]
OUT = BASE / "fixtures/captures/eos/secondary"
TRIAL = json.loads((OUT / "observations.json").read_bytes())
# Independent of probe.STAGES. The first index is the primary on both ports.
PLAN = {
    "primary": (0,),
    "two-secondary": (0, 2, 1),
    "one-removed": (0, 1),
    "swapped": (1, 0, 2),
    "restored": (0, 2, 1),
    "cleared": (),
}


def config(port, rows):
    header = "interface " + port + "\n"
    header += " encapsulation dot1q vlan 410\n" if "." in port else " no switchport\n"
    return header + "".join(f" {line}\n" for line in rows) + "!\n"


def test_saved_trial_and_cleanup():
    meta = json.loads((OUT / "provenance.json").read_bytes())
    assert TRIAL["complete"] and meta["removed"]
    assert meta["container"]["network"] == "none"
    assert meta["version"] == "cEOSarm-lab 4.35.8M"
    assert meta["archive_sha512"] in (BASE / "lab/eos/run.sh").read_text()
    assert (
        meta["artifact_sha256"]["observations.json"]
        == hashlib.sha256((OUT / "observations.json").read_bytes()).hexdigest()
    )
    assert datetime.fromisoformat(TRIAL["started"]) < datetime.fromisoformat(TRIAL["finished"])
    assert [row["stage"] for row in TRIAL["stages"]] == list(PLAN)
    assert probe.STAGES == PLAN
    before = ()
    for row in TRIAL["stages"]:
        after = PLAN[row["stage"]]
        setup = list(probe.SETUP) if row["stage"] == "primary" else []
        assert row["accepted"] == setup + list(probe.commands(before, after))
        before = after


@pytest.mark.parametrize("row", TRIAL["stages"], ids=PLAN)
def test_every_address_and_connected_path(row):
    active = PLAN[row["stage"]]
    assert row["readback"] == row["repeat"]
    assert set(row["readback"]) == set(probe.ADDRESSES)
    networks = {}
    for port, addresses in probe.ADDRESSES.items():
        for index in active:
            networks[str(ip_interface(addresses[index]).network)] = port
        wanted = [
            "ip address " + addresses[index] + (" secondary" if n else "")
            for n, index in enumerate(active)
        ]
        observed = row["readback"][port]
        assert observed[:1] == wanted[:1]
        assert sorted(observed[1:]) == sorted(wanted[1:])
        if active:
            intended, actual = config(port, wanted), config(port, observed)
            result = check_device("eos", intended, readback=actual)
            assert result.passed_offline_checks and not result.changed_fields
            assert result.comparison == ("identical" if intended == actual else "equivalent-model")
            assert translate("eos", parse("eos", intended)) == intended
            if "." in port:
                oc = to_openconfig(parse("eos", actual), platform="eos")
                assert translate("eos", from_openconfig(oc, platform="eos")) == actual
                if row["stage"] == "two-secondary":
                    assert intended == (BASE / "examples/eos-secondary.cfg").read_text()
                    assert intended != actual
    assert row["connected"] == row["connected_repeat"] == networks


def test_primary_and_prefix_changes_still_report_drift():
    port = "Ethernet2.17"
    before = TRIAL["stages"][1]["readback"][port]
    original = config(port, before)
    for changed in (
        config(port, TRIAL["stages"][2]["readback"][port]),
        config(port, TRIAL["stages"][3]["readback"][port]),
        original.replace("198.51.100.65/27", "198.51.100.65/28"),
    ):
        result = check_device("eos", original, readback=changed)
        assert not result.passed_offline_checks
        assert result.changed_fields == ("interfaces/interface/config/address",)


def test_overlapping_networks_and_other_platforms_still_require_order():
    rows = TRIAL["stages"][1]["readback"]["Ethernet3"]
    for profile, port, source in (
        ("nxos", "Ethernet1/1", rows),
        ("eos", "Ethernet3", [*rows[:2], "ip address 192.0.2.162/27 secondary"]),
    ):
        result = check_device(
            profile, config(port, source), readback=config(port, [source[0], source[2], source[1]])
        )
        assert result.comparison == "different"


def test_only_selected_address_lines_leave_the_guest():
    assert probe.project("interface Ethernet4\n ip address 192.0.2.5/24\n") == {
        "Ethernet2.17": [],
        "Ethernet3": [],
    }
    with pytest.raises(probe.CampaignError):
        probe.project("interface Ethernet3\n ip address 192.0.2.5/24\n")
