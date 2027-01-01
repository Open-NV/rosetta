"""Run or replay two isolated, independently owned SONiC routing pairs."""

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from lab.sonic import frr_lab
from lab.sonic.rip.probe import IMAGE, require
from lab.sonic.split import probe as syntax_probe
from lab.sonic.split.interior import guest
from lab.sonic.split.interior import run as interior
from opennv_rosetta import sonic_frr_routing
from opennv_rosetta.sonic_frr_link import check_link

BASE = Path(__file__).parent
SOURCE = BASE.parent / "interior"
SYNTAX_SHA = "a9f798d6ef09d072598005f1c41e71bd08358b2702bf5f77e187a6b619580e25"
DIGESTS = {
    "ospf6": "1e51ffbf5dfc80e23aae9a12ef25b41aefe3066c9bdd96127569ff9ad914d91a",
    "isis": "182981d4fd1b7d3d2c708fd79db416a01369ac3f0a6f043a5dc0a30112ef3208",
}
PLANS = {
    "ospf6": (
        ("baseline", "", "blue", True),
        ("hello", "ipv6 ospf6 hello-interval 3", "hello", False),
        ("hello-restored", "ipv6 ospf6 hello-interval 2", "blue", True),
        ("dead", "ipv6 ospf6 dead-interval 9", "dead", False),
        ("dead-restored", "ipv6 ospf6 dead-interval 8", "blue", True),
    ),
    "isis": (
        ("different-area", "", "different-area", True),
        ("shorter-hello", "isis hello-interval 1", "shorter-hello", True),
        ("passive", "isis passive", "passive", False),
        ("active", "no isis passive", "shorter-hello", True),
    ),
}


def inputs(protocol):
    require(protocol in PLANS)
    require(IMAGE == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934")

    def config(tag):
        path = SOURCE if tag in ("red", "blue") else BASE
        raw = (path / f"{protocol}-{tag}.cfg").read_bytes().decode("ascii")
        data = sonic_frr_routing.parse(raw)
        require(sonic_frr_routing.parse(sonic_frr_routing.render(data)) == data)
        return raw

    changes = [
        (name, command, config(tag), online) for name, command, tag, online in PLANS[protocol]
    ]
    return [protocol, [config("red"), changes[0][2]], changes]


def arguments(protocol):
    module = (SOURCE / "guest.py").read_bytes().decode("ascii")
    require(interior.sha(module) == interior.HASHES["guest.py"])
    probe = (BASE / "guest.py").read_bytes().decode("ascii")
    args = ["-I", "-c", probe, module, json.dumps(inputs(protocol), separators=(",", ":"))]
    require(hashlib.sha256(json.dumps(args).encode()).hexdigest() == DIGESTS[protocol])
    return args


def run(protocol):
    args = arguments(protocol)
    data = frr_lab.execute(args, "opennv.rosetta.sonic.link." + protocol, timeout=149)
    return {
        "protocol": protocol,
        "image": IMAGE,
        "sha256": hashlib.sha256(json.dumps(args).encode()).hexdigest(),
        "captured_utc": datetime.now(timezone.utc).isoformat(),
        **data,
    }


def verify(report):
    protocol = report["protocol"]
    require(report["image"] == IMAGE and report["phase"] == "complete")
    expected_hash = hashlib.sha256(json.dumps(arguments(protocol)).encode()).hexdigest()
    require(report["sha256"] == expected_hash)
    require(datetime.fromisoformat(report["captured_utc"]).utcoffset().total_seconds() == 0)
    _, (red, _), changes = inputs(protocol)
    require(len(report["results"]) == len(changes))
    for row, (stage, command, blue, online) in zip(report["results"], changes, strict=True):
        require(set(row) == {"stage", "no_change_note", "carrier", "scoped", "measurements"})
        require(row["stage"] == stage and row["carrier"] == list(guest.SIDES))
        require(type(row["no_change_note"]) is bool and (command or not row["no_change_note"]))
        require(
            row["measurements"]
            == {
                f"{side}-ipv{af}": "3/3" if online else "unreachable"
                for side in guest.SIDES
                for af in guest.FAMILIES[protocol]
            }
        )
        observed = row["scoped"]
        require(set(observed) == set(guest.SIDES))
        for side, source in (("red", red), ("blue", blue)):
            wanted = source.replace(" isis hello-interval 3\n", "")
            require(guest.project(observed[side], wanted) == observed[side])
            model = sonic_frr_routing.parse(observed[side])
            require(sonic_frr_routing.parse(sonic_frr_routing.render(model)) == model)
        for left, right in ((red, blue), (observed["red"], observed["blue"])):
            result = check_link(protocol, left, "Ethernet0", right, "Ethernet0")
            require(result["passed_offline_checks"] is online)


def syntax():
    return syntax_probe.run_profile(
        cases_path=BASE / "interfaces.json",
        cases_sha=SYNTAX_SHA,
        expected_count=24,
        owner="opennv.rosetta.sonic.link.syntax",
        mode="frr-ethernet-attachments",
    )


def verify_syntax(data):
    raw = (BASE / "interfaces.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == data["cases_sha256"] == SYNTAX_SHA)
    require(data["image_config_id"] == IMAGE and data["matched"] is True)
    require(data["mode"] == "frr-ethernet-attachments")
    require(data["network"] == "none" and not data["routing_daemons_started"])
    require(not data["config_db_applied"] and not data["traffic_generated"])
    cases = json.loads(raw)
    require(len(cases) == len(data["results"]) == 24)
    for case in cases:
        require(syntax_probe.accepted(case, data["results"][case["id"]]))
        model = sonic_frr_routing.parse(case["native"])
        require(sonic_frr_routing.parse(sonic_frr_routing.render(model)) == model)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument(
        "--replay", action="store_true", help="Check existing reports without Docker"
    )
    args = parser.parse_args()
    if not args.replay:
        args.directory.mkdir(mode=0o700, parents=True, exist_ok=False)

    def trial(protocol):
        output = args.directory / (protocol + ".json")
        if args.replay:
            data = json.loads(output.read_bytes())
        else:
            data = syntax() if protocol == "interfaces" else run(protocol)
            with output.open("x") as f:
                json.dump(data, f, indent=2)
                f.write("\n")
        if protocol == "interfaces":
            verify_syntax(data)
        else:
            verify(data)
        print(protocol, len(data["results"]), "checks verified")

    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(trial, (*PLANS, "interfaces")))


if __name__ == "__main__":
    main()
