"""Check one translated IOS XE to EOS configuration against SONiC's packaged FRR."""

import datetime as dt
import json
import os
import re
import signal
import subprocess
import sys
import time
from hashlib import sha256
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign import run as campaign
from lab.eos.campaign.validate_report import validate_report
from lab.eos.isis import invoke as adjacency
from lab.eos.isis.passive.invoke import cli
from lab.eos.isis.portable import EXAMPLES, RENAME, plan
from lab.eos.rip.invoke import read_table
from lab.extranet import link, sonic
from lab.extranet.run import GUEST, echo, interrupted, prepare_link
from lab.sonic.rip.probe import IMAGE, docker, require
from opennv_rosetta import parse, translate
from opennv_rosetta.frr_split import parse_frr_split, render_frr_split
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

EOS = "198.51.100.1/32"
FRR = "203.0.113.1/32"
TRANSIT = "192.0.2.100/30"
ENABLE = "isis enable EOS-ISIS-LAB"
STEPS = {
    "before": ("Loopback0", "ip address " + EOS, ENABLE, "isis passive"),
    "learned": (),
    "cost": ("Ethernet1", "isis metric 65"),
    "withdrawn": ("Loopback0", "no isis enable"),
    "restored": ("Loopback0", ENABLE, "isis passive"),
    "original": ("Ethernet1", "isis metric 45"),
}


def migrate():
    """The only device commands come from the reviewed plan and fixed steps."""
    source = (EXAMPLES / "iosxe-loopback.cfg").read_text()
    oc = to_openconfig(parse("iosxe", source), platform="iosxe")
    target = from_openconfig(oc, platform="eos", interface_map=RENAME)
    interface, *lines = STEPS["before"]
    applied = plan()["target"] + "interface " + interface + "\n " + "\n ".join(lines) + "\n"
    require(parse("eos", applied) == target)
    return {"source": source, "openconfig": oc, "target": translate("eos", target)}


def arguments():
    config = sonic.source("isis/frr.cfg")
    model = parse_frr_split(config)
    require(parse_frr_split(render_frr_split(model)) == model)
    return ["-I", "-c", sonic.source("isis/sonic_guest.py"), config]


def configure(cid, step):
    if STEPS[step]:
        interface, *lines = STEPS[step]
        commands = [("configure", "global"), ("interface " + interface, "interface")]
        commands.extend((line, "interface") for line in lines)
        cli(cid, (*commands, ("end", "exec")), step)
    output = docker("exec", cid, "Cli", "-p", "15", "-c", "show running-config")
    allowed = {
        "interface Ethernet1",
        "interface Loopback0",
        "router isis EOS-ISIS-LAB",
        "no switchport",
        "ip address 192.0.2.101/30",
        "ip address " + EOS,
        ENABLE,
        "isis passive",
        "isis network point-to-point",
        "isis metric 45",
        "isis metric 65",
        "net 49.0001.0000.0000.0101.00",
        "is-type level-2",
        "address-family ipv4 unicast",
    }
    rows = []
    selected = False
    for line in output.splitlines():
        if not line.startswith(" "):
            selected = line in allowed
        if selected and line.strip() not in {"", "!"}:
            if line.strip() not in allowed:
                raise ValueError("Unexpected setting in " + rows[0] + " at line " + str(len(rows)))
            rows.append(line)
    require("ip routing" in output.splitlines())
    return "\n".join(rows) + "\n"


def sample(cid, fr):
    table = read_table(cid)
    require({EOS, TRANSIT} <= table.keys() and not table.keys() - {EOS, TRANSIT, FRR})
    routes = {}
    for prefix, row in table.items():
        (via,) = row["vias"]
        routes[prefix] = {k: row[k] for k in ("routeType", "metric", "preference") if k in row}
        routes[prefix].update({k: via[k] for k in ("interface", "nexthopAddr") if k in via})
    kernel = json.loads(docker("exec", fr, "ip", "-4", "-j", "route", "show"))
    require(all(r["dst"] in {TRANSIT, EOS[:-3]} for r in kernel))
    frr = json.loads(docker("exec", fr, "vtysh", "-c", "show ip route " + EOS + " json"))
    selected = {}
    if frr:
        require(set(frr) == {EOS})
        (row,) = frr[EOS]
        (hop,) = row["nexthops"]
        selected = {k: row[k] for k in ("protocol", "selected", "installed", "distance", "metric")}
        selected.update({k: hop[k] for k in ("ip", "interfaceName", "active", "fib")})
    return {
        "eos": routes,
        "frr": selected,
        "kernel": [
            {k: r[k] for k in ("dst", "gateway", "protocol", "dev") if k in r} for r in kernel
        ],
    }


def unreachable(fr):
    """Accept only a kernel route lookup reporting an unreachable destination."""
    result = subprocess.run(
        ["docker", "exec", fr, "ip", "-4", "route", "get", EOS[:-3], "from", FRR[:-3]],
        stdin=subprocess.DEVNULL,
        text=True,
        capture_output=True,
        timeout=5,
    )
    require(result.returncode == 2 and not result.stdout.strip())
    require(result.stderr.strip() == "RTNETLINK answers: Network is unreachable")
    return True


def neighbor(fr):
    data = json.loads(docker("exec", fr, "vtysh", "-c", "show isis neighbor json"))
    (area,) = data["areas"]
    require(area["area"] == "LAB")
    peers = [row for row in area["circuits"] if set(row) != {"circuit"}]
    if not peers:
        return False
    (row,) = peers
    require(row["level"] == 2 and row["interface"] == "Ethernet0" and row["adj"])
    return row["state"] == "Up"


def converged(row, phase):
    """Wait for actual costs, including the final rollback, before testing traffic."""
    metric = {
        "before": None,
        "learned": 55,
        "cost": 75,
        "withdrawn": 75,
        "restored": 75,
        "original": 55,
    }[phase]
    exported = phase not in {"before", "withdrawn"}
    return (
        (FRR in row["eos"]) == (metric is not None)
        and row["eos"].get(FRR, {}).get("metric") == metric
        and bool(row["frr"]) == exported
        and row["frr"].get("metric") == (40 if exported else None)
        and any(r["dst"] == EOS[:-3] for r in row["kernel"]) == exported
    )


def wait(cid, fr, phase, cable=None):
    start = time.monotonic()
    while True:
        if cable:
            cable.check()
        row = sample(cid, fr)
        elapsed = round(time.monotonic() - start, 2)
        up = phase != "before"
        if converged(row, phase):
            row["neighbor_up"] = adjacency.query(cid)
            row["frr_neighbor_up"] = neighbor(fr)
            require(row["neighbor_up"] == row["frr_neighbor_up"] == up)
            row["seconds"] = elapsed
            return row
        if elapsed >= 55:
            print(phase, row, cable.report() if cable else {}, flush=True)
            raise TimeoutError("IS-IS did not converge")
        time.sleep(1)


def trial(cid, root):
    require(re.fullmatch("[0-9a-f]{64}", cid) and root.is_dir())
    require(docker("inspect", "--format", "{{.Image}}", cid) == GUEST)
    record = {
        "started_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "eos_image": GUEST,
        "sonic_image": IMAGE,
        "network": "none",
        "config_db_applied": False,
        "phases": {},
    }
    args = arguments()
    migration = migrate()
    (root / "translation.json").write_text(json.dumps(migration, indent=2) + "\n")
    code, report = campaign.run_campaign(cid, adjacency.NAME)
    require(code == 0 and report and validate_report(report))
    (root / "eos.json").write_bytes(report.read_bytes())
    endpoint = prepare_link(cid)
    print("Translated Ethernet port ready", flush=True)
    with sonic.supervised(args, parse_frr_split) as (fr, ready):
        (root / "frr.cfg").write_text(ready)

        def check(phase, cable=None):
            print(phase, flush=True)
            config = configure(cid, phase)
            (root / (phase + ".cfg")).write_text(config)
            row = wait(cid, fr, phase, cable)
            if cable and phase != "withdrawn":
                row["echo_replies"] = echo(fr)
            else:
                row["unreachable"] = unreachable(fr)
            if cable:
                row["frames"] = {k: dict(v) for k, v in cable.counts.items()}
            record["phases"][phase] = row
            print(json.dumps(row), flush=True)

        check("before")
        with link.connect(endpoint, fr, protocol="isis") as cable:
            for phase in list(STEPS)[1:]:
                check(phase, cable)
    record["finished_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
    files = ["eos.json", "translation.json", "frr.cfg", *[phase + ".cfg" for phase in STEPS]]
    record["sha256"] = {f: sha256((root / f).read_bytes()).hexdigest() for f in files}
    with (root / "observations.json").open("x") as out:
        json.dump(record, out, indent=2)
        out.write("\n")
    from lab.extranet.isis.review import verify

    verify(root)


if __name__ == "__main__":
    os.umask(0o077)
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(500)
    trial(sys.argv[1], Path(sys.argv[2]))
