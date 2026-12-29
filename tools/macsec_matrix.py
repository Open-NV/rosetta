"""Reproduce the offline MACsec peer comparison table from the source fixtures."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

from opennv_rosetta.macsec_pair import check_macsec_pair

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "inventory/macsec-pairs.csv"


@dataclass(frozen=True)
class Endpoint:
    profile: str
    path: str
    case: str
    native: str

    def fields(self, side):
        return {
            f"{side}_profile": self.profile,
            f"{side}_fixture": self.path,
            f"{side}_id": self.case,
            f"{side}_sha256": hashlib.sha256(self.native.encode("utf-8")).hexdigest(),
        }


def endpoints():
    # These are *specific* attachment examples. Transit, policy-only,
    # multi-port and unprovisioned default cases are not link endpoints.
    for profile, group, variants in (
        ("ios", "linksec", ("must-secure", "should-secure")),
        ("iosxe", "link", ("a", "b")),
        ("iosxe", "fallback", ("a", "b")),
        ("iosxe_sdwan", "link", ("a", "b")),
        ("nxos", "link", ("a", "b")),
        ("iosxr", "link", ("a", "b")),
        ("eos", "endpoint", ("a", "b")),
    ):
        path = f"fixtures/hardware/{profile}.json"
        cases = json.loads((ROOT / path).read_bytes())
        for variant in variants:
            case = f"{profile.replace('_', '-')}-macsec-{group}-{variant}"
            (row,) = [
                item
                for item in cases
                if item["id"] == case and item["feature"] == "MACsec forwarding"
            ]
            yield Endpoint(profile, path, case, row["native"])
    for profile, extension in (("sonic", "json"), ("vyos", "set")):
        for variant in ("a", "b"):
            path = f"fixtures/devices/macsec/{profile}-{variant}.{extension}"
            yield Endpoint(
                profile, path, Path(path).stem, (ROOT / path).read_text(encoding="utf-8")
            )


def _reverse(codes):
    def flip(code):
        for side, other in (("left-", "right-"), ("right-", "left-")):
            if code.startswith(side):
                return other + code[len(side) :]
        return code

    return tuple(sorted(flip(code) for code in codes))


def compare(a, b):
    forward = check_macsec_pair(a.profile, a.native, b.profile, b.native)
    back = check_macsec_pair(b.profile, b.native, a.profile, a.native)
    if (
        forward.passed_pair_checks != back.passed_pair_checks
        or forward.issues != _reverse(back.issues)
        or forward.reviews != _reverse(back.reviews)
    ):
        raise ValueError(f"Asymmetric MACsec comparison for {a.case} and {b.case}")
    if "ios" in (a.profile, b.profile):
        result = "outside-pair-profile"
    elif forward.passed_pair_checks:
        result = "metadata-aligned"
    elif forward.issues:
        result = "conflict"
    else:
        result = "incomplete"
    return {
        **a.fields("left"),
        **b.fields("right"),
        "offline_result": result,
        "issues": " ".join(forward.issues),
        "reviews": " ".join(forward.reviews),
    }


def render():
    rows = [compare(a, b) for a, b in combinations(endpoints(), 2)]
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode("utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Compare against the checked-in CSV without updating it",
    )
    args = parser.parse_args()
    report = render()
    if args.check:
        if REPORT.read_bytes() != report:
            raise SystemExit(
                "Stale MACsec peer comparisons. Review python -m tools.macsec_matrix output."
            )
    else:
        REPORT.write_bytes(report)
    print(REPORT.relative_to(ROOT))
