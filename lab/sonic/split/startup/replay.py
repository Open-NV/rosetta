"""Recheck the saved SONiC split-mode startup trials against the native inputs."""

import argparse
import json
from pathlib import Path

from lab.sonic.rip.probe import IMAGE, PIN
from opennv_rosetta import sonic_split

from .guest import FILES
from .peer import LOCAL, REMOTE, STAGES
from .run import PHASES, exchange_inputs, fingerprint, inputs

CONTROL = ["bgpd", "mgmtd", "staticd", "zebra"]


def _require(ok):
    if not ok:
        raise ValueError("Unexpected split-mode restart evidence")


def _readback(sample, plan, definitions):
    """The observer retained the exact matching DB rows as booleans and selected BGP lines."""
    _require(sample["saved_database_matches"] is True)
    _require(sample["active_tables"] == {"PORT": True, "DEVICE_METADATA": True, "INTERFACE": True})
    _require(sample["saved_files"] == dict.fromkeys(FILES, "matched"))
    _require(sample["other_bgp_lines"] == 0)
    bgp = "\n".join([*definitions, *sample["selected_bgp"]]) + "\n"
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
        prefix = "ip prefix-list " if daemon == "ripd" else "ipv6 prefix-list "
        # The RIP collector counts global BGP lists as outside its scope.
        _require(info["other"] == sum(s.startswith(prefix) for s in plan["bgpd.conf"].splitlines()))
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


def _exchange(capture, filtered, observer):
    """Require the session, routes and actual packet counts at each transition."""
    _require(capture["step"] == "observed" and "error" not in capture)
    # Four global definitions belong to the two RIP files. _detail verifies
    # the actual text for each one in both samples from the same boot.
    _require(capture["tx_offload_disabled"] is True and capture["other_definitions"] == 4)
    original = "dd48f12dfd5c0d21f1c1504341bde2138f4694c7756b2f3c2f7b354e2939cc0e"
    counters = "368e72c58eccd8ba1272257f2fc4fc524c4f7577fec40392553e446d92996616"
    _require(observer in (original, counters))
    rounds = capture["rounds"]
    _require(tuple(rounds) == STAGES)
    for stage, row in rounds.items():
        sent = filtered and stage in {"advertised", "restored"}
        for key in ("start", "end", "exported", "received"):
            _require(set(row[key]) == {"4", "6"})
        for version in (4, 6):
            key = str(version)
            prefix = [REMOTE[version][0]] if sent else []
            target = {
                "established": True,
                "local": sorted(LOCAL[version]),
                "learned": prefix,
                "kernel": prefix,
                "app_db": prefix,
            }
            if observer == counters:
                info = {"acceptedPrefixCounter": int(sent), "sentPrefixCounter": int(filtered)}
                if not filtered:
                    info.update(inboundEbgpRequiresPolicy=True, outboundEbgpRequiresPolicy=True)
                target["neighbor"] = info
            _require(row["start"][key] == target == row["end"][key])
            _require(row["exported"][key] == ([LOCAL[version][0]] if filtered else []))
            packets = {
                "control": [0, 1, 2, 3],
                "allowed": [0, 1, 2, 3] if sent else [],
                "denied": [],
            }
            _require(row["received"][key] == packets)
    return capture["definitions"]


def verify(report, *, exchange=False):
    """Accept the expected activation gaps only when both post-boot samples agree."""
    plans = exchange_inputs() if exchange else inputs()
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
        definitions = []
        if phase != "baseline":
            if exchange:
                _require(collector == second)
                observer = report["runner_sha256"]["lab/sonic/split/startup/exchange.py"]
                definitions = _exchange(entry["exchange"], phase == "changed", observer)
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
                observed[phase] = _readback(sample, plans[phase], definitions)
            if collector == second:
                _detail(
                    sample,
                    plans.get(phase),
                    "installed" if exchange and phase != "baseline" else phase,
                )
            else:
                _require(not {"processes", "bgp", "rip", "udp_bound"}.intersection(sample))
    _require(observed["installed"] != observed["changed"])
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    parser.add_argument(
        "--exchange", action="store_true", help="Require routes, peer exports and traffic evidence"
    )
    args = parser.parse_args()
    report = json.loads(args.trial.read_text())
    verify(report, exchange=args.exchange)
    if args.exchange:
        print("Both peers, route filters and packet checks matched across all four stages.")
        return
    print(
        "Both BGP configurations matched. Only bgpd responded among the seven tested routing services."
    )


if __name__ == "__main__":
    main()
