"""Check the manager through a local database and a single isolated Ethernet pair."""

import hashlib
import json
from pathlib import Path

from lab.sonic.cdp import run as cdp

GUEST = Path(__file__).with_name("guest.py")
DECODER = cdp.ROOT / "lab/discovery/lldp.py"
GUEST_SHA = "5248d3845bb5077da3e94f553d2a42a51dcac7e03ecb02465be3ab40724dd191"
DECODER_SHA = "574b39781b4bf112d3df7ae123aa0f957c4fcbdb12d925358c56f9af765b3f8d"


def manager_arguments(args):
    """Reuse the pinned discovery preflight, fixtures and container boundary."""
    scripts = []
    for path, expected in ((GUEST, GUEST_SHA), (DECODER, DECODER_SHA)):
        data = path.read_bytes()
        cdp.require(hashlib.sha256(data).hexdigest() == expected)
        scripts.append(data.decode("ascii"))
    return ["-I", "-c", scripts[0], args[2], scripts[1], args[-1]]


if __name__ == "__main__":
    report = cdp.run(manager=True)
    print(json.dumps(report, indent=2))
    if report.get("phase") != "complete":
        raise SystemExit(2)
