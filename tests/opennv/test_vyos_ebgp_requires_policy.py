"""Typed native VyOS process-level eBGP policy requirement."""

import pytest

from lab.vyos.bgp_limits import policy_probe, probe
from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.device_check import check_device
from opennv_rosetta.model import ROOT
from opennv_rosetta.openconfig import to_openconfig

COMMAND = "set protocols bgp parameters ebgp-requires-policy"


@pytest.mark.parametrize(
    "extra",
    [
        "",
        "set protocols bgp parameters graceful-restart stalepath-time '360'\n",
    ],
)
def test_vyos_ebgp_requires_policy_round_trip_alone_and_with_stale_path(extra):
    text = "set protocols bgp system-as '64512'\n" + extra + COMMAND + "\n"
    model = parse("vyos", text)
    tuning = model[ROOT]["routing"]["bgp"]["config"]["process-tuning"]
    expected = {"profile": "vyos", "ebgp-requires-policy": [None]}
    if extra:
        expected["stale-path-time"] = 360
    assert tuning == expected

    rendered = translate("vyos", model)
    assert COMMAND in rendered
    assert parse("vyos", rendered) == model


@pytest.mark.parametrize(
    "command",
    [
        "set protocols bgp parameters ebgp-requires-policy enable",
        "set protocols bgp parameters ebgp-requires-policy disable",
        "set protocols bgp parameters ebgp-requires-policy foo",
        "set protocols bgp parameters ebgp-requires-policy graceful-restart",
    ],
)
def test_vyos_ebgp_requires_policy_rejects_values_and_extra_flags(command):
    with pytest.raises(ConfigError):
        parse("vyos", f"set protocols bgp system-as '64512'\n{command}\n")


def test_vyos_ebgp_requires_policy_is_bound_to_native_vyos_profile():
    model = parse("vyos", f"set protocols bgp system-as '64512'\n{COMMAND}\n")
    for profile in ("ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "eos", "sonic"):
        with pytest.raises(ConfigError):
            translate(profile, model)


def test_vyos_ebgp_requires_policy_cannot_be_projected_as_non_native_tuning():
    with pytest.raises(ConfigError):
        parse("ios", f"router bgp 64512\n{COMMAND}\n")


def config(rows):
    return "\n".join(rows) + "\n"


def issues(rows):
    report = check_device("vyos", config(rows))
    assert report.candidate.round_trip
    return {code for code in report.candidate.issues if code.startswith("vyos-ebgp-")}


def test_lossy_openconfig_conversion_rejected_even_if_all_filters_exist():
    rows = probe.commands()[2:]
    to_openconfig(parse("vyos", config(rows)), platform="vyos")
    with pytest.raises(ConfigError):
        to_openconfig(parse("vyos", config([*rows, COMMAND])), platform="vyos")


def test_other_platform_cannot_claim_the_native_leaf():
    model = parse("vyos", config(policy_probe.phases()["required"]))
    tuning = model[ROOT]["routing"]["bgp"]["config"]["process-tuning"]
    tuning["profile"] = "iosxe"
    with pytest.raises(ConfigError):
        translate("vyos", model)


def test_filter_warnings_distinguish_direction_and_family_across_four_stages():
    stages = policy_probe.phases()
    no_import = "vyos-ebgp-prefix-limit-without-import-filter"
    review = "vyos-ebgp-policy-requirement-session-reset-review"
    exports = {f"vyos-ebgp-ipv{v}-unicast-export-filter-missing" for v in (4, 6)}
    v4 = "vyos-ebgp-ipv4-unicast-import-filter-missing"
    v6 = "vyos-ebgp-ipv6-unicast-import-filter-missing"
    assert issues(stages["default"]) == {no_import}
    assert issues(stages["required"]) == {no_import, review, v4, v6} | exports
    assert issues(stages["import4"]) == {no_import, review, v6} | exports
    assert issues(stages["import46"]) == {review} | exports
    assert issues([*probe.commands(), COMMAND]) == {review}


def test_filter_for_one_peer_does_not_cover_another_in_the_same_family():
    rows = [
        *probe.commands(),
        COMMAND,
        "set protocols bgp neighbor 192.0.2.103 remote-as 64514",
        "set protocols bgp neighbor 192.0.2.103 address-family ipv4-unicast maximum-prefix 4",
    ]
    assert "vyos-ebgp-ipv4-unicast-import-filter-missing" in issues(rows)
    rows.append(
        "set protocols bgp neighbor 192.0.2.103 address-family ipv4-unicast prefix-list import CUSTOMER-V4"
    )
    assert "vyos-ebgp-ipv4-unicast-import-filter-missing" not in issues(rows)
    assert "vyos-ebgp-ipv4-unicast-export-filter-missing" in issues(rows)


def test_ibgp_is_outside_the_external_policy_requirement():
    rows = [
        row.replace("remote-as 64513", "remote-as 64512")
        for row in policy_probe.phases()["required"]
    ]
    assert issues(rows) == {"vyos-ebgp-policy-requirement-session-reset-review"}
