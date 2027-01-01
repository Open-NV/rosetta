"""Run the fixed FRR BGP checks in one pinned, isolated SONiC VS guest."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from lab.sonic import frr_lab
from lab.sonic.rip.probe import IMAGE, PIN, ROOT, require

BASE = Path(__file__).resolve().parent
LABEL = "opennv.rosetta.sonic.split.bgp"
FILES = {
    "fabric": "06851183decf436515e172a14e7040d0d51750c3819adba36e8a614cd5d7fb69",
    "flowspec": "bf89365c6d0c9b718df4473dcb2499b9a26bfa33a5a9459a9cd32b62257e34f4",
    "link-state": "6b085a6f9bef2c6eeeb11a1ede26b8c257a73d8dcf1bd5a76f0a63917df67611",
    "rpki": "a39778f7cea17b9364eeed2625aa08184912f4ebba5c1a950dffa8812e248bc1",
    "bad-family": "cdc4dd9eb84cb9b9d7778c50f9749bc83564fe2e8f29c9393873a20090582450",
}


def inputs():
    require(IMAGE == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934")
    configs = {}
    for name, expected in FILES.items():
        raw = (BASE / (name + ".cfg")).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == expected)
        configs[name] = raw.decode("ascii")
    return [
        "-I",
        "-B",
        "-c",
        (BASE / "guest.py").read_text("ascii"),
        json.dumps(configs, sort_keys=True),
        (ROOT / "lab/eos/peer/peer_worker.py").read_text("ascii"),
        (BASE / "peer.py").read_text("ascii"),
    ]


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def run(target):
    args = inputs()
    target.mkdir(mode=0o700)
    start = timestamp()
    result = frr_lab.execute(args, LABEL, timeout=150)
    output = {
        "image_config_id": IMAGE,
        "build": PIN["build_label"],
        "source_revision": PIN["source_revision"],
        "started_utc": start,
        "finished_utc": timestamp(),
        "inputs": FILES,
        "result": result,
    }
    with (target / "trial.json").open("x", encoding="ascii") as stream:
        json.dump(output, stream, indent=2)
        stream.write("\n")
    print(result["phase"], result.get("error", ""))
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("target", type=Path)
    from lab.sonic.split.bgp.report import check

    destination = cli.parse_args().target
    run(destination)
    check(json.loads((destination / "trial.json").read_bytes()))
