import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate

EDGE = "iosxe_sdwan"
ROOT_KEY = "opennv-rosetta:device"
ROOT = Path(__file__).resolve().parents[2]


def test_managed_sdwan_visibility_round_trips_both_qualified_policy_siblings():
    native = """policy
 app-visibility
 ip visibility features
  cxp enable
  probe-saas enable
"""
    model = parse(EDGE, native)
    visibility = model[ROOT_KEY]["sd-wan"]["app-visibility"]
    assert visibility == {"enabled": True, "ip-visibility": {"cxp": True, "probe-saas": True}}
    rendered = translate(EDGE, model)
    assert rendered.startswith(native)
    assert parse(EDGE, rendered) == model


def test_managed_sdwan_visibility_feature_variant_round_trips():
    native = "policy\n ip visibility features\n  cxp enable\n"
    model = parse(EDGE, native)
    assert model[ROOT_KEY]["sd-wan"]["app-visibility"] == {"ip-visibility": {"cxp": True}}
    assert parse(EDGE, translate(EDGE, model)) == model


@pytest.mark.parametrize(
    "native",
    [
        "policy\n app-visibility\n  ip visibility features\n   cxp enable\n",
        "policy\n ip visibility features\n  cxp disable\n",
        "policy\n ip visibility features\n  unknown enable\n",
        "policy\n app-visibility\n app-visibility\n",
        "policy\n ip visibility features\n",
        "policy\n ip visibility features\n  cxp enable\n ip visibility features\n  probe-saas enable\n",
        "policy\n",
        "policy\n ip visibility features\n  cxp enable\n  cxp enable\n",
    ],
)
def test_visibility_rejects_unqualified_or_duplicate_native_forms(native):
    with pytest.raises(ConfigError):
        parse(EDGE, native)


def test_visibility_rejects_empty_typed_containers():
    with pytest.raises(ConfigError):
        translate(EDGE, {ROOT_KEY: {"sd-wan": {"app-visibility": {}}}})
    with pytest.raises(ConfigError):
        translate(EDGE, {ROOT_KEY: {"sd-wan": {"app-visibility": {"ip-visibility": {}}}}})


def test_visibility_candidate_cannot_translate_to_another_profile():
    model = parse(EDGE, "policy\n app-visibility\n")
    with pytest.raises(ConfigError):
        translate("iosxe", model)


def test_research_cases_use_qualified_sibling_hierarchy_and_cisco_sources():
    cases = json.loads((ROOT / "fixtures/research/iosxe_sdwan.json").read_text())
    selected = [case for case in cases if case["id"].startswith("iosxe-sdwan-telemetry-")]
    assert len(selected) == 2
    for case in selected:
        assert list(case) == ["id", "feature", "source", "assumption", "native"]
        assert case["feature"] == "telemetry"
        assert case["source"].startswith("https://www.cisco.com/")
        assert case["native"].endswith("\n")
        assert "\n app-visibility\n ip visibility features\n" in case["native"] or case[
            "native"
        ].startswith("policy\n ip visibility features\n")


def test_visibility_and_prefix_objects_share_one_policy_parent():
    source = """policy
 lists
  prefix-list LAB
   ip-prefix 192.0.2.0/24
 app-visibility
 ip visibility features
  probe-saas enable
"""
    model = parse(EDGE, source)
    rendered = translate(EDGE, model)
    assert rendered.splitlines().count("policy") == 1
    assert parse(EDGE, rendered) == model
