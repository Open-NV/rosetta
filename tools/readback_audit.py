"""Recompare archived CLI settings and projected CONFIG_DB fields without device access."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

from opennv_rosetta import check_device

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Comparison:
    record: str
    platform: str
    comparison: str
    input_sha256: str
    observed_sha256: str
    candidate_round_trip: bool
    observed_round_trip: bool
    offline_pass: bool
    issues: tuple[str, ...]
    unresolved: tuple[str, ...]


def _compare(root, path, platform, left, right):
    result = check_device(platform, left, readback=right)
    two = (result.candidate, result.readback)
    return Comparison(
        str(path.relative_to(root).as_posix()),
        platform,
        result.comparison,
        hashlib.sha256(left.encode()).hexdigest(),
        hashlib.sha256(right.encode()).hexdigest(),
        result.candidate.round_trip,
        result.readback.round_trip,
        result.passed_offline_checks,
        tuple(sorted({issue for side in two for issue in side.issues})),
        tuple(sorted({ref.code for side in two for ref in side.unresolved})),
    )


def _canonical(db):
    # SONiC database maps are unordered. Preserve JSON scalar types and list order.
    return json.dumps(db, sort_keys=True, separators=(",", ":"))


def compare_records(root=ROOT):
    """Only the paired formats below qualify. Never read arbitrary guest logs."""
    archive = root / "fixtures/captures"
    for observed in sorted(archive.rglob("running-readback.*")):
        platform = observed.relative_to(archive).parts[0]
        if platform == "iosxe" and observed.suffix == ".cfg":
            candidate = observed.with_name("input.cfg")
            if not candidate.exists() and observed.with_name("planned-input.cfg").is_file():
                # A planned command file cannot certify which commands reached the device.
                continue
        elif (platform, observed.suffix) in (("vyos", ".set"), ("eos", ".cfg")):
            candidate = observed.with_name("candidate" + observed.suffix)
            if platform == "vyos" and not candidate.is_file():
                phase = observed.relative_to(archive).parts[1].replace("-", "_")
                candidate = root / "lab/vyos" / phase / "candidate.set"
        else:
            continue
        if not candidate.is_file():
            raise ValueError("Missing archived candidate for " + str(observed.relative_to(root)))
        yield _compare(
            root,
            observed,
            platform,
            candidate.read_text(encoding="utf-8"),
            observed.read_text(encoding="utf-8"),
        )
    # Both scoped reads bracket the same commit, including a real peer interruption.
    bfd = archive / "vyos/bfd-static/trial-1"
    if bfd.is_dir():
        candidate = (root / "lab/vyos/bfd_static/candidate.set").read_text(encoding="ascii")
        for name in ("readback-1.set", "readback-2.set"):
            observed = bfd / name
            yield _compare(root, observed, "vyos", candidate, observed.read_text(encoding="ascii"))
    # Each commit in the signed ISO trials has its own complete input.
    for phase, modes in (
        ("urpf", ("strict", "loose", "disable", "strict")),
        ("rpfpolicy", ("global", "override", "swapped", "off")),
    ):
        transit = archive / "vyos" / phase
        if transit.is_dir():
            for index, mode in enumerate(modes, 1):
                observed = transit / f"{index}-{mode}.set"
                candidate = root / "lab/vyos" / phase / f"{mode}.set"
                yield _compare(
                    root,
                    observed,
                    "vyos",
                    candidate.read_text("ascii"),
                    observed.read_text("ascii"),
                )
    for path in sorted((archive / "sonic").rglob("*.json")):
        record = json.loads(path.read_bytes())
        if (
            not isinstance(record, dict)
            or not {"expected_config", "sanitized_readback_config"} <= record.keys()
        ):
            continue
        yield _compare(
            root,
            path,
            "sonic",
            _canonical(record["expected_config"]),
            _canonical(record["sanitized_readback_config"]),
        )


def summary(rows):
    result = {}
    for profile in sorted({r.platform for r in rows}):
        subset = [r for r in rows if r.platform == profile]
        result[profile] = {
            "total": len(subset),
            "comparison": dict(Counter(r.comparison for r in subset)),
            "roundtrip_both": sum(r.candidate_round_trip and r.observed_round_trip for r in subset),
            "offline_pass": sum(r.offline_pass for r in subset),
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--details",
        action="store_true",
        help="Include paths, digests and diagnostic codes of public records.",
    )
    args = parser.parse_args()
    rows = list(compare_records())
    result = {"totals": summary(rows)}
    if args.details:
        result["records"] = [asdict(r) for r in rows]
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
