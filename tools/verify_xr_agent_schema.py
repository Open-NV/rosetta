"""Offline replay of four XR agent fragments against an externally supplied vendor module."""

import argparse
import hashlib
import json
from pathlib import Path

from yangson.datamodel import DataModel
from yangson.exceptions import YangsonException

MODULE = "Cisco-IOS-XR-man-restconf-cfg"
DIGEST = "17c3de61c68777651328029cc1ce0d45e2a2e85bd3040c1515d41a0be0c2ac43"
FRAGMENTS = Path(__file__).resolve().parents[1] / "fixtures/schema/iosxr"


def verify(source: Path):
    if source.name != MODULE + ".yang" or hashlib.sha256(source.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Expected the pinned XR 24.2.1 agent module")
    library = {
        "ietf-yang-library:modules-state": {
            "module-set-id": "xr-2421-agent-only",
            "module": [{"name": MODULE, "revision": "2015-11-09", "conformance-type": "implement"}],
        }
    }
    schema = DataModel(json.dumps(library), [str(source.parent)])
    count = 0
    for path in sorted(FRAGMENTS.glob("*.json")):
        data = json.loads(path.read_text())
        root = schema.from_raw(data)
        root.validate()
        if root.raw_value() != data:
            raise ValueError("Representation changed on schema round trip")
        count += 1
    if count != 4:
        raise ValueError("Incomplete agent corpus")
    for leaf, bad in [
        ("enable", True),
        ("enable", None),
        ("open-request-limit", 0),
        ("open-request-limit", 129),
        ("per-user-request-limit", 0),
        ("per-user-request-limit", 33),
    ]:
        try:
            schema.from_raw({MODULE + ":restconf": {"agent": {leaf: bad}}}).validate()
        except YangsonException:
            continue
        raise ValueError("Invalid variant unexpectedly accepted")
    print("XR schema validated 4 examples and rejected 6 invalid variants.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("module", type=Path)
    verify(cli.parse_args().module)
