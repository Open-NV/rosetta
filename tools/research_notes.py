"""Load supplemental, non-qualifying platform research notes."""

from __future__ import annotations

import csv
from pathlib import Path
from urllib.parse import urlsplit

if __package__:
    from .inventory import INV, PLATFORMS, read_features
else:
    from inventory import INV, PLATFORMS, read_features

FIELDS = ("platform", "feature", "finding", "remaining", "source")
ALLOWED_HOSTS = {
    "www.cisco.com",
    "developer.cisco.com",
    "www.arista.com",
    "docs.vyos.io",
    "vyos.dev",
    "docs.frrouting.org",
    "docs.kernel.org",
    "docs.asternos.com",
    "github.com",
}


def load(path: Path | None = None) -> dict[tuple[str, str], dict[str, str]]:
    """Read notes keyed by supported platform and inventory feature.

    Missing notes are allowed while the supplemental register is being assembled.
    Any present file must be structurally sound and use an approved HTTPS host.
    """

    source = path or INV / "research-notes.psv"
    if not source.exists():
        return {}
    feature_names = {row["feature"] for row in read_features()}
    valid_pairs = {(platform, feature) for platform in PLATFORMS for feature in feature_names}
    notes: dict[tuple[str, str], dict[str, str]] = {}
    with source.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="|")
        if reader.fieldnames != list(FIELDS):
            raise ValueError(f"Research note header must be {'|'.join(FIELDS)}")
        for line, raw in enumerate(reader, start=2):
            if None in raw or set(raw) != set(FIELDS):
                raise ValueError(f"Malformed research note row {line}")
            row = {field: (value or "").strip() for field, value in raw.items()}
            if any(not row[field] for field in FIELDS[:-1]):
                raise ValueError(f"Research note row {line} has an empty required field")
            pair = row["platform"], row["feature"]
            if pair not in valid_pairs:
                raise ValueError(f"Unknown research note pair on row {line}")
            if pair in notes:
                raise ValueError(f"Duplicate research note pair on row {line}")
            if row["source"]:
                parsed = urlsplit(row["source"])
                if (
                    parsed.scheme != "https"
                    or parsed.hostname not in ALLOWED_HOSTS
                    or parsed.username is not None
                    or parsed.password is not None
                    or parsed.port is not None
                    or not parsed.netloc
                ):
                    raise ValueError(f"Invalid research note source on row {line}")
            notes[pair] = row
    return notes
