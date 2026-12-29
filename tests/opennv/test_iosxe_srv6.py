"""IOS XE 17.12+ global SRv6 locator syntax is narrowly profile bound."""

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.iosxe_srv6 import parse, render, validate

BASE = (
    "segment-routing srv6\n"
    " locators\n"
    "  locator LAB\n"
    "   format usid-f3216\n"
    "   prefix 2001:db8:120::/48\n"
)


def test_locator_round_trip_and_render():
    expected = {
        "profile": "iosxe",
        "locator": [{"name": "LAB", "format": "usid-f3216", "prefix": "2001:db8:120::/48"}],
    }
    assert parse("iosxe", BASE) == expected
    assert parse("iosxe", render("iosxe", expected)) == expected


def test_multiple_supported_locators_round_trip():
    text = BASE + "  locator EDGE\n   format usid-f3216\n   prefix 2001:db8:121::/48\n"
    data = parse("iosxe", text)
    assert [row["name"] for row in data["locator"]] == ["LAB", "EDGE"]
    assert parse("iosxe", render("iosxe", data)) == data


def test_more_than_ten_locators_is_rejected():
    rows = [
        {"name": f"LOC{i}", "format": "usid-f3216", "prefix": f"2001:db8:{i:x}::/48"}
        for i in range(11)
    ]
    with pytest.raises(ConfigError):
        validate({"profile": "iosxe", "locator": rows})


@pytest.mark.parametrize(
    "text",
    [
        "segment-routing srv6\n locators\n  locator LAB\n   prefix 2001:db8:120::/48\n",
        BASE.replace("format usid-f3216", "format usid-f3216\n   format usid-f3216"),
        BASE.replace(
            "prefix 2001:db8:120::/48", "prefix 2001:db8:120::/48\n   prefix 2001:db8:121::/48"
        ),
        BASE.replace("format usid-f3216", "format arbitrary"),
        BASE.replace("LAB", "1LAB"),
        BASE.replace("2001:db8:120::/48", "2001:db8:120::1/48"),
        BASE + "  locator LAB\n   format usid-f3216\n   prefix 2001:db8:122::/48\n",
        BASE + " encapsulation\n  hop-limit 60\n",
    ],
)
def test_unsupported_or_malformed_configuration_is_rejected(text):
    with pytest.raises(ConfigError):
        parse("iosxe", text)


def test_iosxe_selector_rejects_other_profiles():
    for profile in ("ios", "iosxe_sdwan", "nxos", "iosxr", "eos"):
        with pytest.raises(ConfigError):
            parse(profile, BASE)


def test_data_model_rejects_cross_profile_and_bad_fields():
    valid = parse("iosxe", BASE)
    bad = {**valid, "profile": "iosxe_sdwan"}
    with pytest.raises(ConfigError):
        validate(bad)
    bad = parse("iosxe", BASE)
    bad["locator"][0]["format"] = "usid-f3224"
    with pytest.raises(ConfigError):
        validate(bad)
    with pytest.raises(ConfigError):
        render("iosxe_sdwan", valid)


def test_candidate_without_explicit_supported_format_is_not_accepted():
    old_candidate = BASE.replace("   format usid-f3216\n", "")
    with pytest.raises(ConfigError):
        parse("iosxe", old_candidate)


@pytest.mark.parametrize("bad", ["2001:db8::/64", "2001:db8:120::1/48", "ff00::/48", "::/0", "bad"])
def test_typed_scope_rejects_unsupported_prefixes(bad):
    from opennv_rosetta import parse as parse_candidate

    with pytest.raises(ConfigError):
        parse_candidate("iosxe", BASE.replace("2001:db8:120::/48", bad))


def test_typed_locator_requires_platform_and_rollout_review():
    from opennv_rosetta import ROOT, check_device, translate
    from opennv_rosetta import parse as parse_candidate

    with pytest.raises(ConfigError):
        parse_candidate(
            "iosxe", BASE + "  locator ALSO\n   format usid-f3216\n   prefix 2001:db8:120::/48\n"
        )
    candidate = parse_candidate("iosxe", BASE)
    assert candidate[ROOT]["iosxe-srv6"] == parse("iosxe", BASE)
    assert translate("iosxe", candidate) == BASE
    for other in ("iosxe_sdwan", "iosxr", "nxos", "ios", "sonic", "vyos", "eos"):
        with pytest.raises(ConfigError):
            translate(other, candidate)
    report = check_device("iosxe", BASE, readback=BASE)
    assert "iosxe-srv6-locator-platform-and-forwarding-review-required" in report.candidate.issues
    assert not report.passed_offline_checks
