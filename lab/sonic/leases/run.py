"""Run a fixed SONiC DHCP campaign with a temporary, isolated Kea process."""

import argparse
import hashlib
import io
import json
import subprocess
import tarfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from lab.sonic import dhcp_schema
from lab.sonic.feature_schema import IMAGE_PIN
from lab.sonic.rip.probe import require
from opennv_rosetta import parse, translate

HERE = Path(__file__).parent
SOURCE = {
    **dhcp_schema.FILES,
    "kea-dhcp4.conf.j2": "95cb4da06fa28333276daea5f7be1495227adde06fa0409b46791bad8ab863cb",
    "dhcp_option.csv": "057f9dde35900424879674164638b354c5616cebc2000241f15280803bbf3fd3",
}
PACKAGES = json.loads((HERE / "packages.json").read_bytes())
NAME = "opennv-rosetta-lab-sonic-leases"
OWNER = "opennv.rosetta.sonic.leases"
START = """set -eu
mkdir -p /tmp/lease /tmp/unpack /run/kea /var/log/kea /var/lib/kea
cd /tmp/lease
tar xf -
for p in *.deb; do dpkg-deb -x "$p" /tmp/unpack; done
cp -R /tmp/unpack/usr/lib/x86_64-linux-gnu/* /usr/lib/x86_64-linux-gnu/
cp /tmp/unpack/usr/sbin/kea-dhcp4 /tmp/unpack/usr/sbin/kea-lfc /usr/sbin/
exec python3 probe.py
"""


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def candidates():
    sources = dhcp_schema.cases()
    inputs = {}
    for key in json.loads(dhcp_schema.PLAN.read_bytes())["source_fixture_ids"]:
        raw = json.dumps(sources[key])
        rendered = json.loads(translate("sonic", parse("sonic", raw)))
        require(rendered == sources[key])
        inputs[key.removeprefix("sonic-dhcp4-yang-")] = rendered
    rows = json.loads((dhcp_schema.ROOT / "fixtures/research/sonic.json").read_bytes())
    for row in rows:
        if row["id"].startswith("sonic-dhcp4-lease-"):
            rendered = json.loads(translate("sonic", parse("sonic", row["native"])))
            require(rendered == json.loads(row["native"]))
            inputs[row["id"].removeprefix("sonic-dhcp4-lease-")] = rendered
    return inputs


def payload():
    return json.dumps(candidates(), separators=(",", ":")).encode()


def verify_catalog(raw):
    # Verify the compact offline map against the exact CSV the generator reads.
    from opennv_rosetta.sonic_dhcp_options import _CUSTOM_CODES, _CUSTOM_TYPES, _STANDARD_TYPES

    rows = [line.split(",") for line in raw.decode().splitlines()[1:]]
    types = {
        int(r[0]): r[1] for r in rows if r[-1] == "defined_supported" and r[1] in _CUSTOM_TYPES
    }
    require(_STANDARD_TYPES == types)
    require(_CUSTOM_CODES == {int(r[0]) for r in rows if r[-1] == "unassigned"})


def files(cache):
    for filename, expected in SOURCE.items():
        raw = (cache / filename).read_bytes()
        require(digest(raw) == expected)
        if filename == "dhcp_option.csv":
            verify_catalog(raw)
        name = "dhcp_utilities/common/utils.py" if filename == "utils.py" else filename
        yield name, raw
    pending = dict(PACKAGES)
    with tarfile.open(cache / "pkgs.tar", "r:") as debs:
        for member in debs:
            require(member.name in pending and member.isfile() and 0 < member.size < 8_000_000)
            data = debs.extractfile(member).read()
            require(digest(data) == pending.pop(member.name))
            yield member.name, data
    require(not pending)


def archive(cache, data):
    stream = io.BytesIO()
    with tarfile.open(mode="w", fileobj=stream) as out:
        for name, raw in [
            *files(cache),
            ("probe.py", (HERE / "probe.py").read_bytes()),
            ("inputs.json", data),
        ]:
            info = tarfile.TarInfo(name)
            info.size = len(raw)
            out.addfile(info, io.BytesIO(raw))
    return stream.getvalue()


def invoke(args, **kwargs):
    return subprocess.run(["docker", *args], check=True, capture_output=True, **kwargs).stdout


def execute(blob):
    token = uuid.uuid4().hex
    flags = [
        "create",
        "-i",
        "--name",
        NAME,
        "--label",
        f"{OWNER}={token}",
        "--pull",
        "never",
        "--platform",
        "linux/amd64",
        "--network",
        "none",
        "--memory",
        "1g",
        "--memory-swap",
        "1g",
        "--cpus",
        "1",
        "--pids-limit",
        "128",
        "--security-opt",
        "no-new-privileges",
        "--cap-drop",
        "ALL",
        "--cap-add",
        "NET_ADMIN",
        "--cap-add",
        "NET_RAW",
        "--cap-add",
        "NET_BIND_SERVICE",
        "--entrypoint",
        "/bin/sh",
        IMAGE_PIN,
        "-c",
        START,
    ]
    cid = invoke(flags, timeout=30).decode().strip()
    require(len(cid) == 64 and all(x in "0123456789abcdef" for x in cid))
    try:
        (row,) = json.loads(invoke(["inspect", cid], timeout=15))
        host = row["HostConfig"]
        require(row["Image"] == IMAGE_PIN and row["Config"]["Labels"][OWNER] == token)
        require(host["NetworkMode"] == "none" and not host["Privileged"])
        require(not row["Mounts"] and not host["PortBindings"] and not host["Binds"])
        require(
            host["CapDrop"] == ["ALL"]
            and {item.removeprefix("CAP_") for item in host["CapAdd"]}
            == {"NET_ADMIN", "NET_RAW", "NET_BIND_SERVICE"}
        )
        output = invoke(["start", "-ai", cid], input=blob, timeout=180)
        return json.loads(output)
    finally:
        invoke(["rm", "-f", cid], timeout=30)


def identity(data):
    return {
        "schema": "opennv.sonic.dhcp-lease.v1",
        "image_config_id": IMAGE_PIN,
        "network": "none",
        "source_sha256": SOURCE,
        "package_sha256": PACKAGES,
        "cases_sha256": digest(data),
        "probe_sha256": digest((HERE / "probe.py").read_bytes()),
        "launch_sha256": digest(START.encode()),
        "database": "rendered fixture tables",
        "lease_update_script": "/bin/true",
    }


def schema(data):
    """Run the pinned SonicYang worker in a separate unmodified VS guest."""
    from lab.sonic import feature_schema

    check = feature_schema.run_isolated(
        dhcp_schema.GUEST,
        json.dumps({"cases": json.loads(data)}, separators=(",", ":")),
        dhcp_schema.LABEL,
    )
    require(check["hashes"] == dhcp_schema.MODELS)
    return {
        "results": check["results"],
        "models_sha256": check["hashes"],
        "guest_sha256": dhcp_schema.digest(dhcp_schema.GUEST),
        "worker_sha256": feature_schema.WORKER_SHA,
        "cases_sha256": digest(data),
        "image_config_id": IMAGE_PIN,
        "captured_utc": datetime.now(timezone.utc).isoformat(),
    }


def main():
    from .expectations import HOSTS, mismatches

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="Directory with pinned source and package files")
    parser.add_argument("output", type=Path, help="New private results directory")
    args = parser.parse_args()
    data = payload()
    require(set(json.loads(data)) == set(HOSTS))
    bundle = archive(args.cache, data)
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    checked = schema(data)
    (args.output / "lease-schema.json").write_text(json.dumps(checked, indent=2) + "\n")
    require(checked["results"] == dict.fromkeys(HOSTS, "accepted"))
    capture = {
        **identity(data),
        **execute(bundle),
        "captured_utc": datetime.now(timezone.utc).isoformat(),
    }
    (args.output / "leases.json").write_text(json.dumps(capture, indent=2) + "\n")
    failed = mismatches(capture)
    print(f"Kea {capture['version']} checked {len(HOSTS)} configurations. Differences {failed}")
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
