"""Run the fixed CoPP examples through the isolated SONiC image's own schema."""

import hashlib
import json
import re
import uuid
from copy import deepcopy
from pathlib import Path

from lab.sonic import feature_schema as lab
from lab.sonic.rip.probe import NAME, ROOT, docker, require

PLAN = Path(__file__).with_name("campaign-copp-traps-16.json")
CASES_SHA = "2a87461ff2c5cab0d08232d635599325684794ed9ae2906993c0a8d0af3ee5ff"

# Use the same quiet validator as the service policy trial. Hash the CoPP
# schema installed in this image, independently of any local source checkout.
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
print(json.dumps({'model_sha256': hashlib.sha256((folder / 'sonic-copp.yang').read_bytes()).hexdigest(),
                  'results': results}, sort_keys=True))
"""


def cases():
    plan = json.loads(PLAN.read_bytes())
    require(plan["artifact_sha256"] == lab.ARCHIVE and plan["image_config_id"] == lab.IMAGE_PIN)
    rows = json.loads((ROOT / "fixtures/research/sonic.json").read_bytes())
    ids = plan["source_fixture_ids"]
    data = {row["id"]: json.loads(row["native"]) for row in rows if row["id"] in ids}
    require(list(data) == ids and len(data) == 16)
    require(hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest() == CASES_SHA)
    for label, change in (
        ("unknown-id", {"trap_ids": "unknown_trap"}),
        ("bad-activation", {"always_enabled": "yes"}),
        ("orphan", {"trap_group": "MISSING"}),
        ("missing-id", {}),
    ):
        sample = deepcopy(data["sonic-copp-trap-mtu"])
        trap = sample["COPP_TRAP"]["mtu"]
        if change:
            trap.update(change)
        else:
            del trap["trap_ids"]
        data["control-" + label] = sample
    for label, field, value in (
        ("peak-rate", "pir", "239"),
        ("peak-burst", "pbs", "299"),
        ("color", "color", "other"),
    ):
        sample = deepcopy(data["sonic-copp-trap-path-shared"])
        sample["COPP_GROUP"]["LAB_CPU"][field] = value
        data["control-" + label] = sample
    # The database kept the short ip2me example. Isolate queue and rate
    # omissions from the trap identity when checking the installed model.
    base = data["sonic-copp-trap-host"]
    for label, change in (
        ("queue", {"queue": "4"}),
        ("rate", {"cir": "600"}),
        ("burst", {"cbs": "600"}),
        ("both", {"cir": "600", "cbs": "600"}),
        ("with-queue", {"cir": "600", "cbs": "600", "queue": "4"}),
        ("single-zero", {"cir": "0", "cbs": "0"}),
        ("storm", {"mode": "storm"}),
        ("dual", {"mode": "tr_tcm"}),
    ):
        sample = deepcopy(base)
        sample["COPP_GROUP"]["LAB_CPU"].update(change)
        data["rates-" + label] = sample
    data["rates-no-trap"] = {"COPP_GROUP": deepcopy(base["COPP_GROUP"])}
    return data


def payload():
    return json.dumps(cases(), sort_keys=True, separators=(",", ":"))


def check(report):
    require(isinstance(report, dict) and set(report) == {"results", "model_sha256"})
    require(
        isinstance(report["model_sha256"], str)
        and re.fullmatch("[a-f0-9]{64}", report["model_sha256"])
    )
    results = report["results"]
    require(isinstance(results, dict) and results.keys() == cases().keys())
    require(all(type(v) is str and v in lab.vxlan_schema.STATUSES for v in results.values()))
    return report


def run():
    worker = lab.WORKER.read_bytes()
    require(hashlib.sha256(worker).hexdigest() == lab.WORKER_SHA)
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
        lab.verify(lab.owned(cid, token), args)
        raw = docker("start", "--attach", cid, timeout=300)
        state = lab.owned(cid, token)["State"]
        require(state["Status"] == "exited" and state["ExitCode"] == 0 and not state["OOMKilled"])
        return check(json.loads(raw))
    finally:
        lab.owned(cid, token)
        docker("rm", "--force", cid)


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
