"""Review two IOS XE network NAT readings without retaining the console."""

import hashlib
import json
import sys
from pathlib import Path

from opennv_rosetta import parse, translate

from .replay_routing import replay_rows

PLAN = Path(__file__).with_name("nat-subnets.psv")
SHA256 = "3c65c7c1ae095c67f602bebb0f24ac77b8fb373bb239572247bf647baf561ac6"


EXPECTED = {
    "network": "input",
    "compact": "rejected",
    "extendable": "input",
    "stateless": "input",
}


def plan():
    data = PLAN.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Network NAT plan changed")
    return [line.split("|") for line in data.decode("ascii").splitlines()]


def replay(data):
    """Verify retained commands individually, then check their combined meaning."""
    steps = plan()
    rows = replay_rows(data, steps)
    selected = []
    intended = []
    for key, _, _, command, _ in steps:
        if observed := rows[key]["observed"]:
            if key == "compact":
                raise ValueError(
                    "Compact syntax returned on this release. Review before modeling it."
                )
            selected.append(observed)
            intended.append(command)
    if selected:
        model = parse("iosxe", "\n".join(selected) + "\n")
        if model != parse("iosxe", "\n".join(intended) + "\n"):
            raise ValueError("Network NAT changed on readback")
        if parse("iosxe", translate("iosxe", model)) != model:
            raise ValueError("Regenerated network NAT differs")
    return {key: row["grade"] for key, row in rows.items()}


if __name__ == "__main__":
    result = replay(Path(sys.argv[1]).read_bytes())
    print(json.dumps(result, indent=2))
    if result != EXPECTED:
        sys.exit(1)
