"""Measure a calculated IS-IS backup separately from forwarding after failure."""

import hashlib
import json
import sys
from pathlib import Path

from lab.sonic import frr_lab
from lab.sonic.rip.probe import require
from lab.sonic.split.interior import run as interior
from lab.sonic.split.lfa import guest
from opennv_rosetta import sonic_frr_routing as routing

BASE = Path(__file__).resolve().parent
OWNER = "opennv.rosetta.sonic.isis.lfa"
DIGESTS = {
    "guest.py": "d6614d97dd0bfacbc7136d6f62f21591246bd525d0b272c6fe19ad8c1b08992e",
    "red.cfg": "cdbe22ef9efab357fb031e065c52575edd52ac00f0d066fb446dbce9cd0b2318",
    "blue.cfg": "4a1dccffa8d72754f43a0d8e579efb4378278f8694f4189a4adba6fbd05ba77e",
    "green.cfg": "37c4fb7b6029f42109f9ca80772d5317779b2133bb817cb4af65c0de54182264",
}


def arguments():
    args = interior.inputs("isis")
    files = {}
    for file, digest in DIGESTS.items():
        data = (BASE / file).read_bytes()
        require(hashlib.sha256(data).hexdigest() == digest)
        files[file] = data.decode("ascii")
        if file.endswith(".cfg"):
            require(routing.render(routing.parse(files[file])) == files[file])
    return ["-I", "-c", files["guest.py"], args[2], *[files[s + ".cfg"] for s in guest.ALL]]


def expected_config(side, excluded):
    config = (BASE / (side + ".cfg")).read_text()
    if side in guest.ENDS and excluded:
        cmd = " isis fast-reroute lfa level-2\n"
        config = config.replace(cmd, cmd + " " + guest.EXCLUDE + "\n")
    return config


def issues(report):
    require(report["phase"] == "complete" and set(report["observations"]) == set(guest.STAGES))
    findings = []
    for name in guest.STAGES:
        stage = report["observations"][name]
        cut = name == "cut"
        for side in guest.ALL:
            row = stage[side]
            key = f"{name}-{side}"
            if routing.parse(row["config"]) != routing.parse(
                expected_config(side, name == "excluded")
            ):
                findings.append(f"{key}-readback-differs")
            if side == "green":
                continue
            if name in ("excluded", "reinstated") and stage["commands"][side] != "accepted":
                findings.append(f"{key}-command-note")
            primary, backup = (2, 6) if side == "red" else (1, 10)
            for af in ("4", "6"):
                address = "203.0.113." if af == "4" else "fe80::"
                direct = ["Ethernet0", address + str(primary)]
                alternate = ["Ethernet4", address + str(backup)]
                path = row[af]
                tag = f"{key}-ipv{af}"
                if path["installed"] != (alternate if cut else direct) or path["metric"] != (
                    50 if cut else 40
                ):
                    findings.append(f"{tag}-wrong-route")
                if path["backup"] != ([] if cut or name == "excluded" else [alternate]):
                    findings.append(f"{tag}-wrong-backup")
                if path["repeated"] is not True or path["replies"] != 3:
                    findings.append(f"{tag}-unstable")
        if cut:
            for af in ("4", "6"):
                stream = stage["during"][af]
                missing = stream["missing_sequences"]
                require(stream["sent"] == 60 and stream["replies"] == 60 - len(missing))
                require(set(missing) <= set(range(1, 61)) and missing == sorted(set(missing)))
                require(stream["last_reply_before_ms"] <= 0 <= stream["first_reply_after_ms"])
                if missing or stream["diagnostics_present"]:
                    findings.append(f"cut-ipv{af}-interruption")
    return findings


if __name__ == "__main__":
    result = frr_lab.execute(arguments(), OWNER, timeout=170, transit=True)
    print(json.dumps(result, indent=2))
    if result.get("phase") != "complete":
        raise SystemExit(2)
    failures = issues(result)
    if failures:
        print(", ".join(failures), file=sys.stderr)
        raise SystemExit(1)
