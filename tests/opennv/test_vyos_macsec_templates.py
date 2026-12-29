"""Fixed public fixture markers are data-free slots with mandatory deployment blockers."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.macsec_pair import check_macsec_pair

CASES = {
    row["id"]: row["native"]
    for row in json.loads(Path("fixtures/research/vyos.json").read_bytes())
    if row["id"].startswith("vyos-macsec-")
}
MKA = CASES["vyos-macsec-mka"]
STATIC = CASES["vyos-macsec-static-sak"]


@pytest.mark.parametrize(
    "name", ["vyos-macsec-mka", "vyos-macsec-mka-replay-window", "vyos-macsec-static-sak"]
)
def test_fixed_lab_slots_survive_without_exporting_supplied_text(name, monkeypatch):
    text = CASES[name]
    monkeypatch.setenv("LAB_CAK_128_HEX", "PRIVATE-CANARY")
    model = parse("vyos", text)
    encoded = json.dumps(model)
    assert "LAB_CAK" not in encoded and "LAB_CKN" not in encoded and "LAB_PEER" not in encoded
    result = translate("vyos", model)
    assert parse("vyos", result) == model
    assert "PRIVATE-CANARY" not in result and result.count("'$" + "{LAB_") == 2
    report = check_device("vyos", text, readback=result)
    assert report.candidate.round_trip
    assert "vyos-macsec-placeholder-provisioning-required" in report.candidate.issues
    assert not report.passed_offline_checks


def test_pair_cannot_claim_unprovisioned_mka():
    result = check_macsec_pair("vyos", MKA, "vyos", MKA)
    assert "left-macsec-template-only" in result.issues
    assert "right-macsec-template-only" in result.issues


@pytest.mark.parametrize("src", [MKA, STATIC])
@pytest.mark.parametrize(
    "replacement",
    [
        "PRIVATE-CANARY",
        "${ANOTHER_VARIABLE}",
        "${LAB_CAK_256_HEX}",
        "${LAB_CAK_128_HEX}tail",
        "0" * 32,
    ],
)
def test_unsupported_markers_reject_without_echo(src, replacement):
    with pytest.raises(ConfigError) as err:
        parse("vyos", src.replace("${LAB_CAK_128_HEX}", replacement))
    assert replacement not in str(err.value)


@pytest.mark.parametrize("src", [MKA, STATIC])
def test_reject_partial_duplicate_and_cross_mode(src):
    for line in src.splitlines():
        if "${LAB_" in line:
            with pytest.raises(ConfigError):
                parse("vyos", src.replace(line, ""))
            with pytest.raises(ConfigError):
                parse("vyos", src + line + "\n")
    with pytest.raises(ConfigError):
        parse("vyos", src.replace("gcm-aes-128", "gcm-aes-256"))
    with pytest.raises(ConfigError):
        parse(
            "vyos",
            src
            + "set interfaces macsec "
            + src.split()[3]
            + " security static peer EXTRA mac 02:00:00:00:00:04\n",
        )
    model = parse("vyos", src)
    data = model["opennv-rosetta:device"]["interfaces"]["interface"][0]["config"]["vyos-macsec"]
    data["static-tx-template" if src == STATIC else "mka-cak-template"] = False
    with pytest.raises(ConfigError):
        translate("vyos", model)
