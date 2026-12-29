"""Secret-free offline variants for eight documented MACsec families."""

import csv
import json
import re
from pathlib import Path

from opennv_rosetta import parse, translate
from opennv_rosetta.eos_macsec_template import parse_template, render_template

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures/macsec-variants/variants.json"
ALLOWED_PROFILES = {"ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "eos", "sonic", "vyos"}
MARKER = re.compile(r"\$\{LAB_(?:CAK|CKN|FALLBACK_CAK|FALLBACK_CKN)_[A-Z0-9_]+\}")


def variants():
    return json.loads(FIXTURES.read_text(encoding="utf-8"))


def test_variant_inventory_is_secret_free_and_covers_eight_profiles():
    rows = variants()
    assert len({row["id"] for row in rows}) == len(rows)
    assert {row["profile"] for row in rows} == ALLOWED_PROFILES
    assert all(sum(row["profile"] == profile for row in rows) >= 2 for profile in ALLOWED_PROFILES)
    for row in rows:
        assert row["source"].startswith("https://")
        native = row["native"]
        assert "LAB_PRIVATE_VALUE" not in native
        assert "<LAB-PSK" not in native
        # Any inline key values are restricted to the fixture's synthetic marker syntax.
        for token in re.findall(r"\$\{[^}]+\}", native):
            assert MARKER.fullmatch(token), row["id"]


def test_documented_native_variants_round_trip_with_existing_parser_paths():
    for row in variants():
        if row["profile"] == "eos":
            model = parse_template(row["template-id"], row["native"])
            assert model.deployment_blocked is True
            assert parse_template(row["template-id"], render_template(model)) == model
            continue
        model = parse(row["profile"], row["native"])
        rendered = translate(row["profile"], model)
        assert parse(row["profile"], rendered) == model, row["id"]


def test_variant_ids_in_qualification_matrix():
    with (FIXTURES.parents[2] / "inventory/gaps.csv").open() as handle:
        rows = [row for row in csv.DictReader(handle) if row["macsec_variant_ids"]]
    assert len(rows) == 8
    assert all(row["feature"] == "MACsec policy" for row in rows)
    assert {
        (row["platform"], name) for row in rows for name in row["macsec_variant_ids"].split()
    } == {(v["profile"], v["id"]) for v in variants()}
