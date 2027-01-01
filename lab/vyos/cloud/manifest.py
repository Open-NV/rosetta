"""Inspect the pinned VyOS live image without booting it or installing any package."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

EXPECTED_SHA256 = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
PACKAGES = ("cloud-init", "systemd", "vyos-1x")
ENTRY = "live/filesystem.packages"


def summarize(data: bytes) -> dict:
    versions = {}
    rows = data.decode("utf-8").splitlines()
    for line in rows:
        name, version = line.split("\t")
        if not name or not version:
            raise ValueError("Incomplete package record")
        if name in PACKAGES:
            if name in versions:
                raise ValueError("Duplicate package record")
            versions[name] = version
    if not {"systemd", "vyos-1x"} <= versions.keys():
        raise ValueError("Missing VyOS base packages")
    return {
        "manifest_sha256": hashlib.sha256(data).hexdigest(),
        "package_count": len(rows),
        "versions": versions,
        "cloud_init_present": "cloud-init" in versions,
    }


def inspect_image(path: Path) -> dict:
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != EXPECTED_SHA256:
        raise ValueError("Unexpected VyOS image digest")
    data = subprocess.check_output(["bsdtar", "-xOf", str(path), ENTRY], timeout=60)
    return {"iso_sha256": digest, **summarize(data)}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(f"usage: {sys.argv[0]} IMAGE.iso")
    print(json.dumps(inspect_image(Path(sys.argv[1])), indent=2, sort_keys=True))
