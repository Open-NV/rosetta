"""Offline regression checks for the three-router IS-IS trial."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.sonic import frr_lab
from lab.sonic.split.eigrp import paths
from lab.sonic.split.lfa import run
from tools.replay_snippets import replay, select

ROOT = Path(__file__).resolve().parents[2]
CAPTURE = ROOT / "fixtures/captures/sonic/split/lfa"


def read(n=1):
    return json.loads((CAPTURE / f"run-{n}.json").read_bytes())


def test_correct_guest_is_isolated_from_other_trials():
    args = run.arguments()
    assert len(args) == 7 and args[:2] == ["-I", "-c"]
    assert frr_lab.container_name(run.OWNER) != frr_lab.container_name(paths.OWNER)
    sysctls, tmpfs = frr_lab.settings(transit=True)
    assert sysctls == {"net.ipv4.ip_forward": "1", "net.ipv6.conf.all.forwarding": "1"}
    assert tmpfs == frr_lab.TMPFS and "/etc/frr" not in tmpfs
    assert frr_lab.settings() == ({}, tmpfs)
    with pytest.raises(ValueError):
        frr_lab.settings(transit=True, bgp_replay=True)
    with pytest.raises(ValueError):
        frr_lab.settings(transit=True, pbr=True)


def test_digest_and_evidence_are_checked_offline():
    meta = json.loads((CAPTURE / "provenance.json").read_bytes())
    assert meta["image_config_id"] == frr_lab.IMAGE
    assert len(meta["attempts"]) == 2
    for name, digest in meta["artifact_sha256"].items():
        assert hashlib.sha256((CAPTURE / name).read_bytes()).hexdigest() == digest
    for n, attempt in enumerate(meta["attempts"], 1):
        assert attempt["exit_status"] == 1 and attempt["removed"]
        trial = read(n)
        assert run.issues(trial) == attempt["findings"]
        assert all(
            finding.endswith(("-command-note", "-interruption")) for finding in attempt["findings"]
        )
        for stage in ("excluded", "reinstated"):
            assert trial["observations"][stage]["commands"] == dict.fromkeys(
                ("red", "blue"), "no-change-note"
            )
    during = read()["observations"]["cut"]["during"]
    assert during["4"]["replies"] == 60
    assert during["6"]["missing_sequences"] == [13]


def test_checked_models_include_real_inputs_both_address_families_and_exclusions():
    cases = select(ROOT, ["IGP fast reroute"], [], ["sonic"])
    rows = {
        r["id"].removeprefix("sonic-frr-isis-lfa-"): r for r in cases if r["collection"] == "FRR"
    }
    assert len(rows) == 14
    for row in rows.values():
        assert row["source"].startswith("https://docs.frrouting.org/") and row["assumption"]
        assert not replay(row)
    for side in run.guest.ALL:
        assert rows[side]["native"] == run.expected_config(side, False)
        if side != "green":
            assert rows[side + "-exclude"]["native"] == run.expected_config(side, True)
    row = rows["red"]
    row["expected"][run.routing.ROOT]["isis-interface"][0]["lfa-level2"] = False
    assert replay(row) == ["typed-model"]


@pytest.mark.parametrize(
    "stage,field,value,issue",
    [
        ("protected", "backup", [], "wrong-backup"),
        ("excluded", "backup", [["Ethernet4", "fe80::6"]], "wrong-backup"),
        ("cut", "metric", 40, "wrong-route"),
        ("cut", "installed", ["Ethernet0", "fe80::2"], "wrong-route"),
        ("recovered", "replies", 2, "unstable"),
        ("reinstated", "repeated", False, "unstable"),
    ],
)
def test_compare_installed_path_and_alternate_independently(stage, field, value, issue):
    trial = read()
    trial["observations"][stage]["red"]["6"][field] = value
    assert f"{stage}-red-ipv6-{issue}" in run.issues(trial)


def test_changed_config_incomplete_runs_and_inconsistent_packet_counts():
    trial = read()
    rows = trial["observations"]
    rows["excluded"]["red"]["config"] = rows["protected"]["red"]["config"]
    assert "excluded-red-readback-differs" in run.issues(trial)
    rows["cut"]["during"]["6"]["missing_sequences"] = []
    with pytest.raises(ValueError):
        run.issues(trial)
    trial = read()
    del trial["observations"]["recovered"]
    with pytest.raises(ValueError):
        run.issues(trial)
