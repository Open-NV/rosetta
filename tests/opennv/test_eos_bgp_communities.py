"""EOS community transmission and peer group activation retain their native scopes."""

import itertools
import json
from pathlib import Path

import pytest

from lab.eos.campaign.run import filter_readback, get_case_set, initial_config_conflict
from opennv_rosetta import (
    PLATFORMS,
    ROOT,
    ConfigError,
    check_device,
    merge,
    parse,
    translate,
    validate,
)

BASE = Path(__file__).parents[2]
TYPES = ("standard", "extended", "large")
SELECTORS = [choice for n in range(4) for choice in itertools.permutations(TYPES, n)]
DIRECT = "router bgp 64512\n   neighbor 192.0.2.71 remote-as 64513\n"
STEM = "   neighbor 192.0.2.71 send-community"
ARCHIVED_RUNNER_SHA256 = {
    "lab/eos/run.sh": "0c7aeee619a7535a5733e80d5df59e9ea6606ec95741810001105e30c856454c",
    "lab/eos/campaign/run.py": "3e06c84f3b4409bb73a53b29eb316df55972dc98ff7bd60255eb2364879bfbee",
}
GROUP = """router bgp 64512
   neighbor LAB-PEERS peer group
   neighbor LAB-PEERS remote-as 64513
   neighbor LAB-PEERS send-community
   neighbor 198.51.100.1 peer group LAB-PEERS
   address-family ipv4
      neighbor LAB-PEERS activate
"""


def bgp(model):
    return model[ROOT]["routing"]["bgp"]


def direct(selector):
    return DIRECT + STEM + (" " + selector if selector else "") + "\n"


@pytest.mark.parametrize("choice", SELECTORS)
@pytest.mark.parametrize("grouped", [False, True])
def test_community_selector_is_lossless_and_bound_to_its_owner(choice, grouped):
    names = " ".join(choice)
    text = (
        GROUP.replace("send-community", ("send-community " + names).rstrip())
        if grouped
        else direct(names)
    )
    data = parse("eos", text)
    tree = bgp(data)
    (peer,) = tree["neighbor"]
    if grouped:
        (definition,) = tree["peer-templates"]["definition"]
        assert definition["config"]["remote-as"] == 64513
        assert peer["config"] == {"inherit-session": {"kind": "peer-group", "name": "LAB-PEERS"}}
        assert tree["afi-safi"] == [
            {"name": "ipv4-unicast", "eos-activate-peer-group": ["LAB-PEERS"]}
        ]
        opts = definition["config"]
    else:
        assert "peer-templates" not in tree
        opts = peer["config"]["peer-controls"]
    assert opts["eos-send-community"] == (list(choice) or ["bare"])
    rendered = translate("eos", data)
    assert parse("eos", rendered) == data == merge(data, data)
    report = check_device("eos", text, readback=rendered)
    assert report.comparison in {"identical", "equivalent-model"}
    assert "eos-bgp-community-advertisement-review-required" in report.candidate.issues
    assert (
        "eos-bgp-family-and-group-inheritance-review-required" in report.candidate.issues
    ) == grouped
    for target in set(PLATFORMS) - {"eos"}:
        with pytest.raises(ConfigError):
            translate(target, data)


def test_explicit_forms_and_unconfigured_neighbor_are_not_interchangeable():
    values = [
        parse("eos", s)
        for s in (DIRECT, direct(""), direct("standard extended large"), direct("large"))
    ]
    assert all(a != b for a, b in itertools.combinations(values, 2))
    assert merge(values[3], values[2]) == values[3]
    assert merge(values[1], values[3]) == values[1]
    controls = direct("standard") + "   neighbor 192.0.2.71 maximum-routes 40 warning-only\n"
    assert merge(values[3], parse("eos", controls)) == parse(
        "eos", controls.replace("standard", "large")
    )


@pytest.mark.parametrize(
    "suffix",
    [
        "bare",
        "all",
        "both",
        "standard standard",
        "large extended large",
        "no",
        "remove extended",
        "add standard",
        "link-bandwidth",
        "large 0",
        "standard extended large standard",
    ],
)
def test_invalid_or_context_dependent_community_commands_rejected(suffix):
    for text in (direct(suffix), GROUP.replace("send-community", "send-community " + suffix)):
        with pytest.raises(ConfigError):
            parse("eos", text)


@pytest.mark.parametrize(
    "text",
    [
        GROUP.replace("LAB-PEERS activate", "OTHER activate"),
        GROUP.replace("LAB-PEERS activate", "all activate"),
        GROUP.replace(
            "send-community", "send-community\n   neighbor LAB-PEERS send-community large"
        ),
        GROUP + "      neighbor LAB-PEERS activate\n",
        GROUP + "      neighbor LAB-PEERS send-community\n",
        GROUP.replace("peer group LAB-PEERS", "peer group MISSING"),
        GROUP.replace(
            "   address-family ipv4",
            "   neighbor 198.51.100.1 send-community\n   address-family ipv4",
        ),
        direct("extended") + STEM + "\n",
        "router bgp 64512\n" + STEM + "\n",
    ],
)
def test_invalid_scope_missing_parent_and_duplicate_settings(text):
    with pytest.raises(ConfigError):
        parse("eos", text)


@pytest.mark.parametrize(
    "values", [[], ["extended", "extended"], ["bare", "large"], ["all"], [True]]
)
def test_model_rejects_invented_transmission_selectors(values):
    for text in (GROUP, direct("standard")):
        data = parse("eos", text)
        tree = bgp(data)
        cfg = (
            tree["peer-templates"]["definition"][0]["config"]
            if text == GROUP
            else tree["neighbor"][0]["config"]["peer-controls"]
        )
        cfg["eos-send-community"] = values
        with pytest.raises(ConfigError):
            validate(data)


def test_community_list_cannot_be_rebranded_as_ios():
    data = parse("eos", direct("extended"))
    bgp(data)["neighbor"][0]["config"]["peer-controls"]["profile"] = "ios"
    with pytest.raises(ConfigError):
        translate("ios", data)
    group = parse("eos", GROUP)
    bgp(group)["peer-templates"]["profile"] = "ios"
    with pytest.raises(ConfigError):
        translate("ios", group)


def test_campaign_independent_peers_and_group_families():
    _, cases, markers = get_case_set("eos-communities-v1")
    assert len(cases) == 12 and initial_config_conflict("router bgp 64513\n", markers)
    corpus = json.loads((BASE / "fixtures/research/eos.json").read_text())
    peers = set()
    for case in cases:
        inputs = [step["command"] for step in case["steps"]]
        expected = case["expected"]
        assert inputs == ["configure", *(s.strip() for s in expected)]
        text = "\n".join(expected) + "\n"
        assert sum(row["native"] == text for row in corpus) == 1
        assert filter_readback(text, expected) == (expected, [])
        (neighbor,) = bgp(parse("eos", text))["neighbor"]
        assert neighbor["address"] not in peers
        peers.add(neighbor["address"])
        if " activate" in text:
            swapped = (
                text.replace("address-family ipv4", "address-family ipv6")
                if "address-family ipv4" in text
                else text.replace("address-family ipv6", "address-family ipv4")
            )
            assert filter_readback(swapped, expected)[1] == expected[-2:]


def test_twelve_scopes_match_the_isolated_readback():
    import hashlib
    from datetime import datetime

    from lab.eos.campaign.validate_report import validate_report

    root = BASE / "fixtures/captures/eos/community-selection"
    path = root / "trial-1.json"
    record = json.loads((root / "provenance.json").read_text())
    assert hashlib.sha256(path.read_bytes()).hexdigest() == record["artifact_sha256"]
    assert record["runner_revision"] == "8775467d47045f5a55e0a147dac751559d3ec48b"
    assert record["release"] == "4.35.8M" and record["configuration_only"]
    assert record["archive_sha512"] in (BASE / "lab/eos/run.sh").read_text()
    assert len(record["runner_sha256"]) == 5
    for name, sha in record["runner_sha256"].items():
        if name in ARCHIVED_RUNNER_SHA256:
            assert sha == ARCHIVED_RUNNER_SHA256[name]
        else:
            assert hashlib.sha256((BASE / name).read_bytes()).hexdigest() == sha
    report = json.loads(path.read_text())
    assert report["case_set_id"] == "eos-communities-v1"
    assert (
        datetime.fromisoformat(record["started_utc"])
        < datetime.fromisoformat(report["captured_utc"]).replace(microsecond=0)
        <= datetime.fromisoformat(record["finished_utc"])
    )
    assert report["network_mode"] == "none" and report["raw_cli_output_retained"] is False
    assert len(report["cases"]) == len(validate_report(path)) == 12
    for row in report["cases"]:
        assert row["cli_status"] == "accepted" and row["status"] == "passed"
        assert row["readback"] == row["expected_readback"]
        observed = "\n".join(row["readback"]) + "\n"
        submitted = [entry["command"] for entry in row["commands"]]
        assert submitted == ["configure", *(s.strip() for s in row["readback"]), "end"]
        data = parse("eos", observed)
        assert parse("eos", translate("eos", data)) == data
