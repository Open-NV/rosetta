"""Recheck the saved SONiC split-mode startup trials against the native inputs."""

import argparse
import json
from pathlib import Path

from lab.sonic.rip.probe import IMAGE, PIN
from opennv_rosetta import sonic_split

from .guest import FILES
from .run import PHASES, fingerprint, inputs

CONTROL = ["bgpd", "mgmtd", "staticd", "zebra"]


def _require(ok):
    if not ok:
        raise ValueError("Unexpected split-mode restart evidence")


def _readback(sample, plan):
    """The observer retained the exact matching DB rows as booleans and selected BGP lines."""
    _require(sample["saved_database_matches"] is True)
    _require(sample["active_tables"] == {"PORT": True, "DEVICE_METADATA": True, "INTERFACE": True})
    _require(sample["saved_files"] == dict.fromkeys(FILES, "matched"))
    _require(sample["other_bgp_lines"] == 0)
    bgp = "\n".join(sample["selected_bgp"]) + "\n"
    expected = {name: plan[name] for name in ("config_db.json", "bgpd.conf")}
    running = {**expected, "bgpd.conf": bgp}
    result = sonic_split.check(
        expected, startup=expected, running=running, daemons=" ".join(sample["responding"])
    )
    _require(result["passed_known_checks"])
    return bgp


def _detail(sample, plan, phase):
    """Check that an FRR configuration section alone never counts as a live RIP service."""
    _require(sample["processes"] == CONTROL)
    _require(sample["udp_bound"] == {"ripd": False, "ripngd": False})
    _require(set(sample["rip"]) == {"ripd", "ripngd"})
    if phase == "baseline":
        _require(not sample["bgp"])
        _require(all(v == {"selected": [], "other": 0} for v in sample["rip"].values()))
        return
    remote = 64513 if phase == "installed" else 64514
    _require(
        sample["bgp"]
        == {
            family: {
                "configured": True,
                "established": False,
                "remote_as": remote,
                "in_bgp_table": True,
            }
            for family in ("ipv4", "ipv6")
        }
    )
    # DB fields and saved file equality were checked separately in _readback.
    expected = {name: plan[name] for name in ("config_db.json", "ripd.conf", "ripngd.conf")}
    running = {"config_db.json": plan["config_db.json"]}
    for daemon, info in sample["rip"].items():
        _require(info["other"] == 0)
        name = daemon + ".conf"
        lines = expected[name].splitlines()
        if phase == "installed":
            lines.remove(" timers basic 30 180 120")
        _require(sorted(info["selected"]) == sorted(lines))
        running[name] = "\n".join(info["selected"]) + "\n"
    result = sonic_split.check(
        expected, startup=expected, running=running, daemons=" ".join(sample["responding"])
    )
    issues = ["ripd-not-responding", "ripngd-not-responding"]
    if phase == "installed":
        issues.extend(["running-ripd.conf-different", "running-ripngd.conf-different"])
    _require(result["issues"] == issues and not result["passed_known_checks"])


def verify(report):
    """Accept the expected activation gaps only when both post-boot samples agree."""
    plans = inputs()
    _require(report["image_config_id"] == IMAGE and report["build"] == PIN["build_label"])
    _require(report["source_revision"] == PIN["source_revision"])
    _require(report["archive_sha256"] == PIN["artifact_sha256"])
    _require(report["input_sha256"] == {k: fingerprint(v) for k, v in plans.items()})
    _require(report["network"] == "none" and report["removed"] is True)
    collector = report["runner_sha256"]["lab/sonic/split/startup/guest.py"]
    first = "3439eae2ccab57babb97c0ff32d4be55ac8395eaca8cc32011ea94efc1c6139d"
    second = "7b70c7b8c8465e72a05e44e2d676e40acc8fa3f8b7e6c3f86b7c46b343dc416d"
    _require(collector in {first, second})
    stages = report["stages"]
    _require(set(stages) == set(PHASES))
    observed = {}
    for phase in PHASES:
        entry = stages[phase]
        _require(entry["step"] == "observed" and "error" not in entry)
        _require(entry["registered"] == CONTROL and len(entry["samples"]) == 2)
        if phase != "baseline":
            _require(
                entry["syntax"]
                == {d: {"exit": 0, "diagnostics": False, "executable": True} for d in FILES}
            )
        for sample in entry["samples"]:
            _require(sample["responding"] == CONTROL)
            if phase == "baseline":
                _require(sample["router_sections"] == [] and sample["selected_bgp"] == [])
                _require(sample["saved_files"] == dict.fromkeys(FILES, "absent"))
                _require(
                    sample["saved_database_matches"] is False
                    and not any(sample["active_tables"].values())
                )
            else:
                _require(sample["router_sections"] == ["bgpd", "ripd", "ripngd"])
                observed[phase] = _readback(sample, plans[phase])
            if collector == second:
                _detail(sample, plans.get(phase), phase)
            else:
                _require(not {"processes", "bgp", "rip", "udp_bound"}.intersection(sample))
    _require(observed["installed"] != observed["changed"])
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    report = json.loads(parser.parse_args().trial.read_text())
    verify(report)
    print(
        "Both BGP configurations matched. Only bgpd responded among the seven tested routing services."
    )


if __name__ == "__main__":
    main()
