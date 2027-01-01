"""Replay the scoped configurations and the two independent routing tables."""

import json
from hashlib import sha256

from lab.eos.campaign.validate_report import validate_report
from lab.eos.isis.invoke import NAME
from lab.extranet.isis.run import EOS, FRR, GUEST, IMAGE, STEPS, TRANSIT, arguments, migrate
from lab.sonic.rip.probe import require
from opennv_rosetta import parse, translate
from opennv_rosetta.frr_split import parse_frr_split


def readbacks(root):
    campaign = root / "eos.json"
    require(json.loads(campaign.read_bytes())["case_set_id"] == NAME)
    require(
        all(
            status == "passed" and not missing and not rejected
            for _, status, missing, rejected, _ in validate_report(campaign)
        )
    )
    require(parse_frr_split((root / "frr.cfg").read_text()) == parse_frr_split(arguments()[-1]))
    migration = migrate()
    require(json.loads((root / "translation.json").read_bytes()) == migration)
    for phase in STEPS:
        config = (root / (phase + ".cfg")).read_text()
        expected = migration["target"]
        if phase in {"cost", "withdrawn", "restored"}:
            expected = expected.replace("isis metric 45", "isis metric 65")
        if phase == "withdrawn":
            expected = expected.replace(
                " isis enable EOS-ISIS-LAB\n isis passive\n", " isis passive\n"
            )
        model = parse("eos", config)
        require(model == parse("eos", expected))
        require(parse("eos", translate("eos", model)) == model)


def measurements(record):
    require(record["network"] == "none" and record["config_db_applied"] is False)
    require(record["eos_image"] == GUEST and record["sonic_image"] == IMAGE)
    require(
        record["started_utc"] < record["finished_utc"] and list(record["phases"]) == list(STEPS)
    )
    replies = 0
    for phase, row in record["phases"].items():
        up = phase != "before"
        exported = up and phase != "withdrawn"
        require(row["neighbor_up"] is up and row["frr_neighbor_up"] is up)
        routes = {
            TRANSIT: {"routeType": "connected", "interface": "Ethernet1"},
            EOS: {"routeType": "connected", "interface": "Loopback0"},
        }
        if up:
            routes[FRR] = {
                "routeType": "ISISLevel2",
                "metric": 55 if phase in {"learned", "original"} else 75,
                "preference": 115,
                "interface": "Ethernet1",
                "nexthopAddr": "192.0.2.102",
            }
            replies += 3 if exported else 0
            for side, packet in (("eos", "echo-reply"), ("sonic", "echo-request")):
                counts = row["frames"][side]
                require(all(type(count) is int and count > 0 for count in counts.values()))
                require(all(name in counts for name in ("hello", "lsp", "arp")))
                require(counts[packet] == replies)
        require(row["eos"] == routes)
        kernel = [{"dst": TRANSIT, "protocol": "kernel", "dev": "Ethernet0"}]
        if exported:
            kernel.append(
                {"dst": EOS[:-3], "protocol": "isis", "dev": "Ethernet0", "gateway": "192.0.2.101"}
            )
            require(row["echo_replies"] == 3 and "unreachable" not in row)
            require(
                row["frr"]
                == {
                    "protocol": "isis",
                    "selected": True,
                    "installed": True,
                    "distance": 115,
                    "metric": 40,
                    "ip": "192.0.2.101",
                    "interfaceName": "Ethernet0",
                    "active": True,
                    "fib": True,
                }
            )
        else:
            require(row["frr"] == {} and "echo_replies" not in row and row["unreachable"] is True)
        require(
            sorted(kernel, key=lambda r: r["dst"]) == sorted(row["kernel"], key=lambda r: r["dst"])
        )


def verify(root):
    record = json.loads((root / "observations.json").read_bytes())
    files = ["eos.json", "translation.json", "frr.cfg", *[phase + ".cfg" for phase in STEPS]]
    require(record["sha256"] == {f: sha256((root / f).read_bytes()).hexdigest() for f in files})
    readbacks(root)
    measurements(record)
    return record
