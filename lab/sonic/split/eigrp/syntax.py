"""Check saved EIGRP command syntax without activating any routing process."""

import hashlib
import json
from pathlib import Path

from lab.sonic import frr_lab
from lab.sonic.split.eigrp.run import arguments as pair_arguments
from opennv_rosetta import sonic_frr_eigrp

SOURCE = Path(__file__).resolve().parents[4] / "fixtures/supplements/sonic-frr-eigrp.json"
DIGEST = "3ff5619e8ea208313dcda9b648bff25f40f29122074ce1489505038b580b3192"
NEGATIVE = {
    "reject-interface-selector": "router eigrp 100\n network Ethernet0\n!\n",
    "reject-ios-timer": "interface Ethernet0\n ip hello-interval eigrp 100 2\n!\n",
}
PROGRAM = r"""
import json,subprocess,sys,hashlib
from pathlib import Path
folder=Path('/tmp/cases')
folder.mkdir()
(folder/'vtysh.conf').touch()
config=folder/'frr.conf'
result={}
for key,raw in json.loads(sys.argv[1]).items():
    config.write_text(raw)
    p=subprocess.run(['vtysh','--config_dir',str(folder),'-C','-f',str(config)],
                     text=True,capture_output=True,timeout=6)
    message=p.stdout+p.stderr
    result[key]=dict(sha256=hashlib.sha256(raw.encode()).hexdigest(),
                     exit=p.returncode,clean=not message.strip(),
                     unknown='% Unknown command' in message)
print(json.dumps(result))
"""


def inputs():
    raw = SOURCE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Unreviewed input file")
    cases = json.loads(raw)
    result = {}
    for row in cases:
        if row["id"] in result or sonic_frr_eigrp.render(row["expected"]) != row["native"]:
            raise ValueError("EIGRP case mismatch")
        result[row["id"]] = row["native"]
    return {**result, **NEGATIVE}


def check(report):
    cases = inputs()
    if set(cases) != set(report):
        raise ValueError("Unexpected EIGRP case list")
    mismatches = []
    for key, raw in cases.items():
        entry = report[key]
        accepted = entry["exit"] == 0 and entry["clean"] is True and entry["unknown"] is False
        rejected = entry["exit"] != 0 and entry["clean"] is False and entry["unknown"] is True
        if entry["sha256"] != hashlib.sha256(raw.encode()).hexdigest() or not (
            rejected if key in NEGATIVE else accepted
        ):
            mismatches.append(key)
    return mismatches


if __name__ == "__main__":
    pair_arguments()  # Verify the shared image pin before running.
    args = ["-I", "-c", PROGRAM, json.dumps(inputs(), separators=(",", ":"))]
    report = frr_lab.execute(args, "opennv.rosetta.sonic.eigrp.syntax")
    print(json.dumps(report, indent=2))
    raise SystemExit(int(bool(check(report))))
