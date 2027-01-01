"""Re-evaluate the public projections without loading a guest or any console logs."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.c8000v import replay_pd
from opennv_rosetta import ROOT, ConfigError, parse, translate

BASE = Path(__file__).resolve().parents[2] / "fixtures/captures/iosxe/c8000v-dhcpv6-pd"


def trial(number):
    folder = BASE / f"trial-{number}"
    projection = (folder / "projection.txt").read_bytes()
    info = json.loads((folder / "provenance.json").read_bytes())
    assert hashlib.sha256(projection).hexdigest() == info["projection_sha256"]
    assert info["platform"] == "iosxe" and info["release"] == "17.18.5"
    assert info["selected_lines"]["baseline"] == 3
    assert info["runner_sha256"]["lab/c8000v/dhcpv6-pd.psv"] == replay_pd.PLAN
    if number > 1:
        assert info["runner_sha256"]["lab/c8000v/dhcpv6-iaid.psv"] == replay_pd.EXTRA
    results = replay_pd.replay(projection, initial=number == 1)
    assert results == info["command_results"]
    assert info["matched"] == results["counts"]["matched"]
    assert info["other"] == len(results["by_id"]) - info["matched"]
    return results, projection.decode("ascii").splitlines()


def test_original_attempt_is_preserved_including_rejections_and_mismatches():
    results, _ = trial(1)
    assert results["counts"] == {"matched": 8, "missing": 5, "rejected": 2, "changed": 1}
    assert results["by_id"]["automatic"] == "changed"
    assert results["by_id"]["manual"] == "matched"
    assert results["by_id"]["explicit"] == "missing"
    for key, parent, command in replay_pd.rows(initial=True):
        if key in {"single-infinite", "maximum"}:
            assert results["by_id"][key] == "rejected"
            with pytest.raises(ConfigError):
                parse("iosxe", f"{parent}\n {command}\n")


def confirmed_config(number):
    """Only reconstruct lines matched identically in two samples of this trial."""
    _, capture = trial(number)
    lines = []
    current = ""
    for (_, parent, command), line in zip(
        replay_pd.rows(initial=number == 1), capture, strict=True
    ):
        _, status, first, second = line.split("|")
        if status != "accepted" or first != second or first == "0":
            continue
        if first != "1":
            command = replay_pd.variants(command)[first]
        if parent != current:
            lines.append(parent)
            current = parent
        lines.append((" " if parent else "") + command)
    return "\n".join(lines) + "\n"


def test_trial_one_matched_subset_is_reversible_without_inventing_bindings():
    native = confirmed_config(1)
    # Only one of the two global dynamic sources has a twice-confirmed
    # association. Exclude the unused source from this isolated replay.
    native = native.replace("ipv6 local pool LAB-V6PD 2001:DB8:5100::/48 56\n", "")
    tree = parse("iosxe", native)
    assert parse("iosxe", translate("iosxe", tree)) == tree
    manual, timed = tree[ROOT]["dhcpv6"]["server-pool"]
    assert len(manual["static-delegation"]) == 4
    assert all("iaid" not in entry for entry in manual["static-delegation"])
    assert "prefix-delegation" not in manual
    assert timed["prefix-delegation"]["local-pool"] == "LAB-V6TIME"


def test_second_trial_pins_the_exact_results_including_every_rewrite():
    results, capture = trial(2)
    assert results["counts"] == {"matched": 12, "rewritten": 8, "rejected": 3, "changed": 1}
    assert "ethernet|accepted|0|1" in capture
    expected = {
        "explicit": "00000007",
        "same-association": "00000007",
        "second-association": "00000008",
        "zero": "00000000",
        "timed-association": "00000009",
        "decimal-looking": "00000010",
        "hex-letter": "0000001A",
        "padded-mixed": "0012AB34",
    }
    for key, value in expected.items():
        assert f"{key}|accepted|id-{value}|id-{value}" in capture
    for key, parent, command in replay_pd.rows():
        if key in {"single-infinite", "maximum", "prefixed"}:
            assert results["by_id"][key] == "rejected"
            with pytest.raises(ConfigError):
                parse("iosxe", f"{parent}\n {command}\n")


def test_second_trial_converts_the_same_twenty_settings_in_both_directions():
    _, capture = trial(2)
    saved = confirmed_config(2)
    submitted = saved
    for (_, _, command), line in zip(replay_pd.rows(), capture, strict=True):
        _, _, first, second = line.split("|")
        if first == second and first.startswith("id-"):
            stored = replay_pd.variants(command)[first]
            assert saved.count(stored + "\n") == 1
            submitted = submitted.replace(stored + "\n", command + "\n")
    tree = parse("iosxe", submitted)
    assert tree == parse("iosxe", saved)
    pools = tree[ROOT]["dhcpv6"]["server-pool"]
    assert [row["name"] for row in pools] == ["LAB-MANUAL", "LAB-TIMED", "LAB-IAID"]
    assert not any("interfaces" in row for row in pools)
    assert [item["iaid"] for item in pools[2]["static-delegation"]] == [
        16,
        26,
        16,
        0x12AB34,
        0x80000000,
        0xFFFFFFFF,
        7,
    ]
    rendered = translate("iosxe", tree)
    assert parse("iosxe", rendered) == tree
    assert " iaid 00000000" in rendered
    assert " iaid 0012AB34" in rendered
    assert " iaid FFFFFFFF" in rendered
