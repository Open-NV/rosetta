"""Site range scope checks for centralized SIG policy attachments."""

from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, controller

ROOT = Path(__file__).parents[2]
CFG = (ROOT / "fixtures/controller/regional-sig.cfg").read_text()
RANGE = {"name": "REGIONAL", "site-id": 100, "last-site-id": 199}
SINGLE = {"name": "REGIONAL", "site-id": 301}


def test_regional_sig_range_round_trip_and_audit():
    model = controller.parse(CFG)
    data = model[controller.ROOT]
    assert data["site-list"] == [RANGE, SINGLE]
    assert data["apply-policy"] == [
        {
            "site-list": "REGIONAL",
            "kind": "data-policy",
            "name": "REGIONAL-SIG",
            "direction": "from-service",
        }
    ]
    assert data["policy"][0]["default-action"] == "drop"
    assert data["policy"][0]["sequence"][0]["action"] == {
        "disposition": "accept",
        "count": "SIG-HITS",
        "sig": True,
    }
    assert controller.parse(controller.render(model)) == model
    assert controller.audit(CFG)["unresolved"] == []


@pytest.mark.parametrize(
    "syntax",
    [
        "site-list REGIONAL site-id 100-199",
        "site-list REGIONAL\n   site-id 100-199",
    ],
)
def test_compact_and_expanded_ranges(syntax):
    text = CFG.replace(
        "  site-list REGIONAL\n   site-id 100-199\n   site-id 301\n  !", f"  {syntax}\n  !"
    )
    assert controller.parse(text)[controller.ROOT]["site-list"] == [RANGE]


@pytest.mark.parametrize(
    "members",
    [
        "site-id 7-7",
        "site-id 9-8",
        "site-id 0-8",
        "site-id 1-4294967296",
        "site-id 1-2-3",
        "site-id 01-3",
        "site-id -1-3",
        "site-id 1-3\n   site-id 3-5",
        "site-id 1-3\n   site-id 2-4",
        "site-id 1-3\n   site-id 8-9\n   site-id 8",
    ],
)
def test_bad_ranges_and_intersections_are_rejected(members):
    text = CFG.replace("site-id 100-199\n   site-id 301", members)
    with pytest.raises(ConfigError):
        controller.parse(text)


def test_large_range_is_not_expanded_and_adjacent_ranges_are_valid():
    huge = CFG.replace("site-id 100-199\n   site-id 301", "site-id 1-4294967295")
    assert controller.parse(huge)[controller.ROOT]["site-list"][0] == {
        "name": "REGIONAL",
        "site-id": 1,
        "last-site-id": 4294967295,
    }
    adjacent = CFG.replace("site-id 100-199\n   site-id 301", "site-id 100-199\n   site-id 200-299")
    assert len(controller.parse(adjacent)[controller.ROOT]["site-list"]) == 2


@pytest.mark.parametrize("span", ["199", "80-100", "199-200", "140-170", "1-500", "301"])
@pytest.mark.parametrize("direction", ["from-service", "all"])
def test_cross_list_scope_conflicts_follow_kind_and_direction(span, direction):
    text = CFG.replace(" lists\n", f" lists\n  site-list OTHER site-id {span}\n")
    text = text.replace(
        "apply-policy\n", f"apply-policy\n site-list OTHER data-policy REGIONAL-SIG {direction}\n"
    )
    with pytest.raises(ConfigError):
        controller.parse(text)
    permitted = text.replace(
        f"OTHER data-policy REGIONAL-SIG {direction}", "OTHER data-policy RETURN from-tunnel"
    )
    block = CFG[CFG.index(" data-policy REGIONAL-SIG\n") : CFG.index("!\napply-policy")]
    permitted = permitted.replace(
        "!\napply-policy",
        block.replace("REGIONAL-SIG", "RETURN").replace("SIG-HITS", "RETURN-HITS")
        + "!\napply-policy",
    )
    assert controller.audit(permitted)["unresolved"] == []


def test_missing_site_reference_and_direct_invalid_model():
    text = CFG.replace("site-list REGIONAL data-policy", "site-list MISSING data-policy")
    assert controller.audit(text)["unresolved"] == ["site-list"]
    model = controller.parse(CFG)
    model[controller.ROOT]["site-list"][0]["last-site-id"] = 99
    with pytest.raises(ConfigError):
        controller.render(model)


def test_missing_default_is_preserved_and_warns_about_unmatched_packets():
    omitted = CFG.replace("   default-action drop\n", "")
    assert "default-action" not in controller.render(controller.parse(omitted))
    assert "implicit-drop-unmatched-traffic" in controller.audit(omitted)["reviews"]
    assert "default-drop-unmatched-traffic" in controller.audit(CFG)["reviews"]
    accepted = CFG.replace("default-action drop", "default-action accept")
    assert not any("drop-unmatched" in code for code in controller.audit(accepted)["reviews"])
