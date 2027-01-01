"""Verify both route tables and the actual RIPv2 offers over the isolated Ethernet link."""

import json
from datetime import datetime
from hashlib import sha256

from lab.eos.campaign.validate_report import validate_report
from lab.extranet import run
from lab.sonic.rip.probe import IMAGE, require
from opennv_rosetta.frr_rip import parse_frr_rip

EOS_CONNECTED = {
    prefix: {"interface": port, "routeType": "connected"}
    for prefix, port in (
        ("192.0.2.100/30", "Ethernet1"),
        ("198.51.100.1/32", "Loopback101"),
        ("198.51.100.2/32", "Loopback102"),
    )
}
EOS_RIP = {
    "203.0.113.0/25": {"interface": "Ethernet1", "routeType": "RIP", "nexthopAddr": "192.0.2.102"}
}
FRR_CONNECTED = {
    prefix: {"dev": port, "protocol": "kernel"}
    for prefix, port in (
        ("192.0.2.100/30", "Ethernet0"),
        ("203.0.113.0/25", "Ethernet4"),
        ("203.0.113.128/25", "Ethernet4"),
    )
}
FRR_RIP = {"198.51.100.1": {"dev": "Ethernet0", "protocol": "rip", "gateway": "192.0.2.101"}}


def tables(row, up):
    require(row["eos"] == (EOS_CONNECTED | EOS_RIP if up else EOS_CONNECTED))
    require(row["sonic"] == (FRR_CONNECTED | FRR_RIP if up else FRR_CONNECTED))


def count(value, minimum=0):
    require(type(value) is int and minimum <= value < 512)


def measurements(record):
    require(record["eos_image"] == run.GUEST and record["sonic_image"] == IMAGE)
    require(record["network"] == "none" and record["config_db_applied"] is False)
    require(record["plan_sha256"] == run.PLAN_SHA)
    require(datetime.fromisoformat(record["finished_utc"]).tzinfo is not None)
    for phase in ("before", "connected", "silent", "recovered"):
        row = record[phase]
        up = phase in ("connected", "recovered")
        tables(row, up)
        elapsed = row["elapsed_seconds"]
        require(type(elapsed) in (int, float) and 0 <= elapsed <= 100)
        if not up:
            continue
        tables(row["second"], True)
        count(row["echo_replies"], 3)
        require(row["echo_replies"] == 3)
        for key in ("frames", "live_prefixes", "udp_offload"):
            require(row[key].keys() == {"eos", "sonic"})
        for side, expected, echo in (
            ("eos", "198.51.100.1/32", "echo-reply"),
            ("sonic", "203.0.113.0/25", "echo-request"),
        ):
            frames = row["frames"][side]
            require(frames.keys() <= {"arp", "rip", echo})
            count(frames.get("arp", 0))
            count(frames["rip"], 1)
            count(row["udp_offload"][side])
            require(row["udp_offload"][side] <= frames["rip"])
            require(frames[echo] == 3)
            offers = row["live_prefixes"][side]
            require(offers.keys() == {expected})
            count(offers[expected], 1)
            require(offers[expected] <= frames["rip"])


def readbacks(root, original):
    report = root / "eos.json"
    require(json.loads(report.read_bytes())["case_set_id"] == run.PLAN)
    require(
        all(
            s == "passed" and not missing and not rejected
            for _, s, missing, rejected, _ in validate_report(report)
        )
    )
    require((root / "eos.cfg").read_text() == run.plan())
    require(parse_frr_rip((root / "frr.cfg").read_text()) == parse_frr_rip(original))


def verify(root, original):
    readbacks(root, original)
    record = json.loads((root / "observations.json").read_bytes())
    require(
        record["sha256"]
        == {
            f: sha256((root / f).read_bytes()).hexdigest()
            for f in ("eos.json", "eos.cfg", "frr.cfg")
        }
    )
    measurements(record)
    return record
