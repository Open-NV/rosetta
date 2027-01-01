"""Compare planned changes and rollbacks to both sets of measured FRR transitions."""

import json
import sys
from pathlib import Path

import pytest

from lab.sonic.split.dell_ospfv3 import run
from lab.sonic.split.link import run as timers
from opennv_rosetta import ConfigError, cli, sonic_dell_ospfv3
from opennv_rosetta import sonic_frr_routing as frr
from opennv_rosetta.sonic_frr_link import plan_ospf6_link

ROOT = Path(__file__).parents[2] / "fixtures/captures/sonic/split"
TRIAL = ROOT / "dell-ospfv3"
PORT = "Ethernet0"


def test_evidence_and_image_boundaries():
    meta = json.loads((TRIAL / "provenance.json").read_bytes())
    for name, digest in meta["artifact_sha256"].items():
        assert run.sha((TRIAL / name).read_bytes()) == digest
    first, second = [json.loads((TRIAL / f"trial-{i}.json").read_bytes()) for i in (1, 2)]
    assert first["image"] == second["image"] == run.IMAGE
    assert meta["image_config_id"] == run.IMAGE
    assert second["phase"] == "complete"
    args = run.arguments()
    assert second["sha256"] == run.sha(json.dumps(args).encode())
    run.verify(second["result"])
    # The first run attempted direct replacement. Recreate its exact input
    # from the original guest and peer files independently of the host wrapper.
    payload = json.loads(args[-1])
    baseline, passive, active, area, restored = payload[2]
    area[1] = "ipv6 ospf6 area 0.0.0.1"
    restored[1] = "ipv6 ospf6 area 0.0.0.0"
    payload[2] = [baseline, area, restored, passive, active]
    args[-1] = json.dumps(payload, separators=(",", ":"))
    assert first["sha256"] == run.sha(json.dumps(args).encode())
    assert first["phase"] == first["result"]["phase"] == "area-mismatch-configure"
    assert first["result"]["results"] == [second["result"]["results"][0]]
    with pytest.raises(ValueError):
        run.verify(first["result"])


def test_translated_and_observed_views_return_to_the_same_dell_settings():
    stages = run.inputs()[-1]
    red = run.inputs()[1][0]
    reverse = {b: a for a, b in run.INTERFACE_MAP.items()}
    measured = json.loads((TRIAL / "trial-2.json").read_bytes())["result"]["results"]
    for record, (_, _, blue, _) in zip(measured, stages, strict=True):
        for side, expected in (("red", red), ("blue", blue)):
            original = record["scoped"][side]
            dell = sonic_dell_ospfv3.from_frr(original, interface_map=reverse)
            assert frr.parse(
                sonic_dell_ospfv3.to_frr(dell, interface_map=run.INTERFACE_MAP)
            ) == frr.parse(expected)


@pytest.mark.parametrize("trial", ["passive-and-area", "timers"])
def test_plans_match_exact_commands_measured_in_both_directions(trial):
    if trial == "timers":
        stages = timers.inputs("ospf6")[2]
        results = json.loads((ROOT / "link/ospf6.json").read_bytes())["results"]
    else:
        stages = run.inputs()[2]
        results = json.loads((TRIAL / "trial-2.json").read_bytes())["result"]["results"]
    for i in (1, 3):
        baseline, changed, restored = [r["scoped"]["blue"] for r in results[i - 1 : i + 2]]
        plan = plan_ospf6_link(baseline, changed, PORT)
        assert plan_ospf6_link(changed, restored, PORT)["forward"] == plan["rollback"]
        for direction, command in (("forward", stages[i][1]), ("rollback", stages[i + 1][1])):
            assert "\n".join(plan[direction]) == f"interface Ethernet0\n {command}\n!"
        assert plan_ospf6_link(baseline, restored, PORT) == {
            "interface": PORT,
            "change": None,
            "forward": [],
            "rollback": [],
        }


@pytest.mark.parametrize(
    "old,new",
    [
        ("cost 30", "cost 50"),
        ("192.0.2.2", "192.0.2.77"),
        ("ipv6 ospf6 passive", "ipv6 ospf6 cost 10"),
        (" ipv6 ospf6 hello-interval 2\n", ""),
        ("dead-interval 8", "dead-interval 9\n ipv6 ospf6 passive"),
        ("network point-to-point", "network broadcast"),
    ],
)
def test_planner_will_not_drop_changes_or_guess_implicit_values(old, new):
    baseline = run.inputs()[1][1]
    assert old in baseline
    with pytest.raises(ConfigError):
        plan_ospf6_link(baseline, baseline.replace(old, new), PORT)


def test_preview_and_rollback_cli(tmp_path, monkeypatch, capsys):
    stages = run.inputs()[2]
    paths = [tmp_path / n for n in ("old.cfg", "new.cfg")]
    for path, index in zip(paths, (0, 3), strict=True):
        path.write_text(stages[index][2])
    monkeypatch.setattr(
        sys, "argv", ["rosetta", "plan-sonic-ospf6-link", *map(str, paths), "--interface", PORT]
    )
    cli.main()
    output = json.loads(capsys.readouterr().out)
    assert output["change"] == "area"
    assert output["forward"][1:3] == [" no ipv6 ospf6 area 0.0.0.0", " ipv6 ospf6 area 0.0.0.1"]
    assert output["rollback"][1:3] == [" no ipv6 ospf6 area 0.0.0.1", " ipv6 ospf6 area 0.0.0.0"]
