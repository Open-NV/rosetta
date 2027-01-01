"""Check fixed FEATURE policies with SonicYang in a disposable VS process."""

import hashlib
import json
import re
import uuid
from pathlib import Path

from lab.sonic import vxlan_schema
from lab.sonic.rip.probe import IMAGE, NAME, ROOT, docker, require

LABEL = "opennv.rosetta.sonic.feature-schema"
PLAN = Path(__file__).with_name("campaign-feature-24.json")
WORKER = Path(__file__).with_name("vxlan_schema.py")
WORKER_SHA = "9f1cccfabc419a230d166af8f4fb4d46c379232da8dffe105282f12c5344a319"
CASES_SHA = "945d9889a884553cb019cfb2f71ceedb8b378c544c7b86982762e657dbda2b21"
ARCHIVE = "70edc08645b119c226d217b0be2265e79af7dd9c52c23e5317e5d214f29b7f15"
IMAGE_PIN = "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934"
CONTROLS = {
    "bad-owner": {"set_owner": "other"},
    "bad-ready": {"check_up_status": "yes"},
    "bad-state": {"state": "other"},
    "unknown-leaf": {"no_fallback_to_local": "true"},
    "overlong": {"state": "enabled"},
    "string-true": {"has_global_scope": "True", "has_per_asic_scope": "False"},
    "string-false": {"has_global_scope": "False", "has_per_asic_scope": "True"},
}

# Reuse the hash-pinned, quiet model loader. Only preselected, non-secret
# fixtures enter the guest. No call to the database or a service manager.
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
model = folder / 'sonic-feature.yang'
cases = json.loads(sys.argv[2])
with loader['suppress_library_output']():
    import sonic_yang
    results = {key: loader['_one_case'](row, sonic_yang.SonicYang, folder)
               for key, row in cases.items()}
print(json.dumps({'model_sha256': hashlib.sha256(model.read_bytes()).hexdigest(),
                  'results': results}, sort_keys=True))
"""


def cases():
    plan = json.loads(PLAN.read_bytes())
    require(plan["artifact_sha256"] == ARCHIVE and plan["image_config_id"] == IMAGE == IMAGE_PIN)
    rows = json.loads((ROOT / "fixtures/research/sonic.json").read_bytes())
    ids = plan["source_fixture_ids"]
    data = {row["id"]: json.loads(row["native"]) for row in rows if row["id"] in ids}
    require(list(data) == ids and len(data) == 24)
    require(hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest() == CASES_SHA)
    for label, fields in CONTROLS.items():
        name = "x" * 33 if label == "overlong" else "labext"
        data["control-" + label] = {"FEATURE": {name: fields}}
    return data


def payload():
    return json.dumps(cases(), sort_keys=True, separators=(",", ":"))


def check(report):
    require(isinstance(report, dict) and set(report) == {"results", "model_sha256"})
    require(isinstance(report["model_sha256"], str))
    require(re.fullmatch("[a-f0-9]{64}", report["model_sha256"]))
    results = report["results"]
    require(isinstance(results, dict) and results.keys() == cases().keys())
    require(all(type(v) is str and v in vxlan_schema.STATUSES for v in results.values()))
    return report


def owned(cid, token, label=LABEL, name=NAME):
    (row,) = json.loads(docker("inspect", cid))
    require(row["Name"] == "/" + name and row["Id"] == cid)
    require(row["Config"]["Labels"].get(label) == token)
    return row


def verify(row, args):
    host, config = row["HostConfig"], row["Config"]
    require(row["State"]["Status"] == "created" and row["Image"] == IMAGE_PIN)
    require(config["User"] == "frr" and config["Entrypoint"] == ["/usr/bin/python3"])
    require(config["Cmd"] == args and not row["Mounts"] and not host["Binds"])
    require(host["NetworkMode"] == "none" and not host["Privileged"] and not host["Devices"])
    require(host["ReadonlyRootfs"] and not host["CapAdd"] and host["CapDrop"] == ["ALL"])
    require(not host["PidMode"] and host["IpcMode"] in {"none", "private"})
    require(not host["PortBindings"] and host["SecurityOpt"] == ["no-new-privileges"])
    require(host["NanoCpus"] == 500000000 and host["PidsLimit"] == 32)
    require(host["Memory"] == host["MemorySwap"] == 768 * 1024**2)
    require(host["Tmpfs"] == {"/tmp": "rw,noexec,nosuid,nodev,size=16m"})


def run_isolated(guest, case_payload, label, *, name=NAME):
    """Run a fixed in-tree schema worker against the pinned image."""
    require(IMAGE == IMAGE_PIN)
    require(name in {NAME, NAME + "-sonic"})
    worker = WORKER.read_bytes()
    require(hashlib.sha256(worker).hexdigest() == WORKER_SHA)
    args = ["-I", "-B", "-c", guest, worker.decode("utf-8"), case_payload]
    require(not docker("ps", "--all", "--filter", "name=^/" + name + "$", "--format", "{{.ID}}"))
    token = uuid.uuid4().hex
    cid = docker(
        "create",
        "--name",
        name,
        "--label",
        label + "=" + token,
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
        IMAGE_PIN,
        *args,
    )
    require(re.fullmatch("[a-f0-9]{64}", cid))
    try:
        verify(owned(cid, token, label, name), args)
        raw = docker("start", "--attach", cid, timeout=300)
        state = owned(cid, token, label, name)["State"]
        require(state["Status"] == "exited" and state["ExitCode"] == 0 and not state["OOMKilled"])
        return json.loads(raw)
    finally:
        owned(cid, token, label, name)
        docker("rm", "--force", cid)


def run():
    return check(run_isolated(GUEST, payload(), LABEL))


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
