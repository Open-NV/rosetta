"""Check the fixed MTU campaign against the packaged SONiC YANG models."""

import hashlib
import json
import re
import uuid
from copy import deepcopy
from pathlib import Path

from lab.sonic import feature_schema as lab
from lab.sonic.rip.probe import NAME, ROOT, docker, require

PLAN = Path(__file__).with_name("campaign-mtu-12.json")
CASES_SHA = "e3ab8fdc9be540c4d417753a750cb1e8f05fa29c659475eb0ac8d135f502cf4e"

# Keep all fixed examples and generated controls inside the guest. The helper
# applies the same quiet load, validation and readback checks as other probes.
GUEST = r"""
import hashlib, json, runpy, sys, tempfile
from pathlib import Path
if not Path('/.dockerenv').is_file():
    raise SystemExit(2)
with tempfile.TemporaryDirectory() as tmp:
    worker = Path(tmp) / 'loader.py'
    worker.write_text(sys.argv[1])
    loader = runpy.run_path(str(worker))
folder = Path('/usr/local/yang-models')
cases = json.loads(sys.argv[2])
with loader['suppress_library_output']():
    import sonic_yang
    results = {key: loader['_one_case'](row, sonic_yang.SonicYang, folder)
               for key, row in cases.items()}
print(json.dumps({'model_sha256': {
    name: hashlib.sha256((folder / name).read_bytes()).hexdigest()
    for name in ('sonic-port.yang', 'sonic-portchannel.yang', 'sonic-vlan.yang')
}, 'results': results}, sort_keys=True))
"""

TABLES = {
    "PORT": ("Ethernet0", 68),
    "PORTCHANNEL": ("PortChannel10", 1),
    "VLAN": ("Vlan200", 1),
}


def cases():
    plan = json.loads(PLAN.read_bytes())
    require(plan["campaign_id"] == "sonic-mtu-12")
    require(plan["artifact_sha256"] == lab.ARCHIVE and plan["image_config_id"] == lab.IMAGE_PIN)
    rows = json.loads((ROOT / "fixtures/research/sonic.json").read_bytes())
    ids = plan["source_fixture_ids"]
    data = {row["id"]: json.loads(row["native"]) for row in rows if row["id"] in ids}
    require(list(data) == ids and len(data) == 12)
    require(hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest() == CASES_SHA)

    # Mutate only the MTU in an otherwise complete, valid base row.
    for table, (key, minimum) in TABLES.items():
        for label, mtu in (("below-min", minimum - 1), ("above-max", 9217)):
            sample = deepcopy(data[f"sonic-mtu-{table.lower()}-min"])
            sample[table][key]["mtu"] = str(mtu)
            data[f"control-{table.lower()}-{label}"] = sample
    return data


def payload():
    return json.dumps(cases(), sort_keys=True, separators=(",", ":"))


def check(report):
    require(isinstance(report, dict) and set(report) == {"results", "model_sha256"})
    models = report["model_sha256"]
    require(isinstance(models, dict) and set(models) == {f"sonic-{t.lower()}.yang" for t in TABLES})
    require(all(type(v) is str and re.fullmatch("[a-f0-9]{64}", v) for v in models.values()))
    results = report["results"]
    require(isinstance(results, dict) and results.keys() == cases().keys())
    require(all(type(v) is str and v in lab.vxlan_schema.STATUSES for v in results.values()))
    return report


def run():
    worker = lab.WORKER.read_bytes()
    require(hashlib.sha256(worker).hexdigest() == lab.WORKER_SHA)
    require(re.fullmatch(r"sha256:[a-f0-9]{64}", lab.IMAGE_PIN))
    args = ["-I", "-B", "-c", GUEST, worker.decode("utf-8"), payload()]
    require(not docker("ps", "--all", "--filter", "name=^/" + NAME + "$", "--format", "{{.ID}}"))
    token = uuid.uuid4().hex
    cid = docker(
        "create",
        "--name",
        NAME,
        "--label",
        lab.LABEL + "=" + token,
        "--pull",
        "never",
        "--platform",
        "linux/amd64",
        "--network",
        "none",
        "--cpus",
        "0.5",
        "--memory",
        "768m",
        "--memory-swap",
        "768m",
        "--pids-limit",
        "32",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,nodev,size=16m",
        "--user",
        "frr",
        "--entrypoint",
        "/usr/bin/python3",
        lab.IMAGE_PIN,
        *args,
    )
    require(re.fullmatch("[a-f0-9]{64}", cid))
    try:
        row = lab.owned(cid, token)
        lab.verify(row, args)
        raw = docker("start", "--attach", cid, timeout=300)
        state = lab.owned(cid, token)["State"]
        require(state["Status"] == "exited" and state["ExitCode"] == 0 and not state["OOMKilled"])
        return check(json.loads(raw))
    finally:
        lab.owned(cid, token)
        docker("rm", "--force", cid)


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
