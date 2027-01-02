"""Compare direct neighbor prefix filters with two scoped C8000V readbacks."""

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from opennv_rosetta import parse, translate
from opennv_rosetta.bgp_filter_check import check_filters
from opennv_rosetta.references import check_references

from .replay_routing import replay_rows

PLAN = Path(__file__).with_name("bgp-direct-filters.psv")
SHA256 = "ffa18766793515ca6fa46d330ed4c8c4d5a90316a85823b2dcb2c61bc450d0ec"
SOURCE = PLAN.with_suffix(".cfg")
CASES = PLAN.parents[2] / "examples/iosxe-bgp-direct-routes.json"


def plan():
    data = PLAN.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Direct filter command list changed")
    return [line.split("|") for line in data.decode("ascii").splitlines()]


def assemble(observations):
    """Insert structural exits only. Each command must come from the fixed plan."""
    steps = plan()

    def scoped(parent, depth):
        for key, owner, kind, command, _ in steps:
            if owner != parent:
                continue
            text = observations[key]["observed"] if observations is not None else command
            if text is None:
                raise ValueError("Two matching observations required for " + key)
            yield " " * depth + text
            if kind == "mode":
                yield from scoped(key, depth + 1)
                yield " exit-address-family" if depth else "!"

    return "\n".join(scoped("-", 0)) + "\n"


def verify(path):
    observations = replay_rows(path.read_bytes(), plan())
    original = SOURCE.read_text("ascii")
    if assemble(None) != original:
        raise ValueError("IOS XE example differs from the command list")
    selected = assemble(observations)
    model = parse("iosxe", selected)
    if model != parse("iosxe", original) or check_references(model):
        raise ValueError("Readback changed a peer or prefix filter")
    if parse("iosxe", translate("iosxe", model)) != model:
        raise ValueError("IOS XE regenerated configuration changed")
    routes = check_filters("iosxe", model, json.loads(CASES.read_text("ascii")))
    if not routes["passed"]:
        raise ValueError("Unexpected prefix decision")
    return selected, Counter(row["grade"] for row in observations.values()), len(routes["routes"])


if __name__ == "__main__":
    _, grades, cases = verify(Path(sys.argv[1]))
    print(f"{sum(grades.values())} stable settings, {cases} offline route checks passed")
