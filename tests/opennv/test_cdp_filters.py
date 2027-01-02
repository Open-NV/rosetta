"""Keep outbound CDP policy separate from protocol activation and vendor features."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.cdp import BINDING, LISTS, selected_filter
from opennv_rosetta.openconfig import to_openconfig

FIX = Path(__file__).parents[2] / "fixtures"
IOS = ("ios", "iosxe")
OTHERS = ("nxos", "iosxr", "iosxe_sdwan", "eos", "sonic", "vyos")
MEMBERS = {
    "capability",
    "cos",
    "duplex",
    "ext-port-id",
    "hello-protocol",
    "ip-prefix",
    "mgmt-address",
    "native-vlan",
    "platform",
    "port-id",
    "power-available",
    "powernet",
    "spare-pair-poe",
    "trust",
    "unidirectional-mode",
    "version",
    "vtp-mgmt-domain",
    "vvid",
}


def samples(profile):
    return {
        row["id"].removeprefix(profile + "-cdp-filter-"): row["native"]
        for row in json.loads((FIX / "research" / f"{profile}.json").read_text())
        if row["id"].startswith(profile + "-cdp-filter-")
    }


@pytest.mark.parametrize("profile", IOS)
def test_cross_platform_preserves_all_documented_filters(profile):
    members = set()
    for raw in samples(profile).values():
        data = parse(profile, raw)
        for row in data[ROOT]["system"]["config"].get(LISTS, []):
            members.update(row["blocked-tlv"])
        for target in IOS:
            rendered = translate(target, data)
            assert parse(target, rendered) == data
            assert "interface range" not in rendered
            if "cdp filter-tlv-list " in rendered:
                assert rendered.rindex("cdp tlv-list ") < rendered.index("cdp filter-tlv-list ")
    assert members == MEMBERS


@pytest.mark.parametrize("profile", IOS)
def test_interface_filter_replaces_instead_of_combining_with_default(profile):
    raw = samples(profile)["override"] + "!\ninterface GigabitEthernet2\n cdp enable\n"
    model = parse(profile, raw)
    assert selected_filter(model, "GigabitEthernet1") == {
        "scope": "interface",
        "name": "LAB-EDGE",
        "blocked-tlv": ["version", "native-vlan", "mgmt-address"],
    }
    assert selected_filter(model, "GigabitEthernet2") == {
        "scope": "global",
        "name": "LAB-GLOBAL",
        "blocked-tlv": ["platform", "capability", "cos"],
    }
    verdict = check_device(profile, raw).candidate
    assert "cdp-interface-filter-overrides-global" in verdict.issues
    assert "cdp-filter-advertisement-and-reload-review-required" in verdict.issues
    with pytest.raises(ConfigError):
        selected_filter(model, "GigabitEthernet99")
    assert (
        selected_filter(parse(profile, samples(profile)["per-port"]), "GigabitEthernet0/3") is None
    )
    explicit = selected_filter(
        parse(profile, samples(profile)["same-list"]), "TenGigabitEthernet0/1"
    )
    assert explicit["scope"] == "interface"


def test_candidate_list_merge_replaces_one_block_set_and_leaves_other_limits():
    old = parse("ios", samples("ios")["override"])
    update = parse("ios", "cdp tlv-list LAB-EDGE\n platform\n!\n")
    changed = merge(update, old)
    assert selected_filter(changed, "GigabitEthernet1")["blocked-tlv"] == ["platform"]
    assert len(changed[ROOT]["system"]["config"][LISTS]) == 2
    assert len(selected_filter(old, "GigabitEthernet1")["blocked-tlv"]) == 3
    assert parse("iosxe", translate("iosxe", changed)) == changed


@pytest.mark.parametrize("profile", IOS)
def test_port_ranges_and_explicit_disabled_port(profile):
    model = parse(profile, samples(profile)["range"])
    for number in (8, 9, 10):
        assert selected_filter(model, f"GigabitEthernet1/0/{number}")["name"] == "Partner.2"
    model = parse(profile, samples(profile)["disabled-port"])
    assert selected_filter(model, "GigabitEthernet1/0/7")["name"] == "PUBLIC"
    assert model[ROOT]["interfaces"]["interface"][0]["config"]["cdp-enabled"] is False


@pytest.mark.parametrize("target", OTHERS)
def test_wrong_target_cannot_silently_drop_the_filter(target):
    raw = samples("iosxe")["override"]
    with pytest.raises(ConfigError):
        parse(target, raw)
    with pytest.raises(ConfigError):
        translate(target, parse("iosxe", raw))


def test_no_lossy_openconfig_export_and_unresolved_structured_reference():
    model = parse("ios", samples("ios")["override"])
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="ios")
    model[ROOT]["interfaces"]["interface"][0]["config"][BINDING] = "ABSENT"
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize(
    "raw",
    [
        "cdp filter-tlv-list L",
        "cdp tlv-list L",
        "cdp tlv-list L\n address",
        "cdp tlv-list L\n device-id",
        "cdp tlv-list L\n version\n version",
        "cdp tlv-list L\n version\n  capability",
        "cdp tlv-list L\n version\ncdp tlv-list L\n capability",
        "cdp tlv-list X\n version\ncdp filter-tlv-list X\ncdp filter-tlv-list X",
        "cdp tlv-list L\n version\ninterface GigabitEthernet1\n cdp filter-tlv-list L\n cdp filter-tlv-list L",
        "cdp tlv-list L\n version\ninterface Loopback1\n cdp filter-tlv-list L",
        "cdp tlv-list L\n version\ninterface GigabitEthernet1.12\n cdp filter-tlv-list L",
        "cdp tlv-list L\n version\ncdp filter-tlv-list l",
        "cdp tlv-list L\n cdp run",
        "cdp tlv-list L\n no version",
        "cdp tlv-list L\n no cdp enable",
        "cdp tlv-list not a name\n version",
        "cdp tlv-list " + "a" * 65 + "\n version",
        "cdp tlv-list L\n version\nno cdp filter-tlv-list L",
        "cdp tlv-list L\n version\ninterface range Gi1/0/1 - 2\n cdp filter-tlv-list BAD",
    ],
)
def test_unsafe_or_unrepresentable_filters_are_rejected(raw):
    for profile in IOS:
        with pytest.raises(ConfigError):
            parse(profile, raw + "\n")


def test_vm_tracer_is_a_separate_eos_port_setting():
    cases = json.loads((FIX / "supplements/eos-vmtracer.json").read_text())
    for case in cases:
        model = parse("eos", case["native"])
        configs = model[ROOT]["interfaces"]["interface"]
        assert {row["name"]: row["config"]["eos-vmtracer-vmware-esx"] for row in configs} == case[
            "ports"
        ]
        assert all("cdp-enabled" not in row["config"] for row in configs)
        assert parse("eos", translate("eos", model)) == model
        assert (
            "eos-vmtracer-image-and-vswitch-review-required"
            in check_device("eos", case["native"]).candidate.issues
        )
        with pytest.raises(ConfigError):
            to_openconfig(model, platform="eos")
        for target in (*IOS, "iosxe_sdwan", "iosxr", "nxos", "sonic", "vyos"):
            with pytest.raises(ConfigError):
                translate(target, model)
    for bad in [
        "interface Loopback9\n vmtracer vmware-esx",
        "interface Ethernet1\n vmtracer vmware-esx\n no vmtracer vmware-esx",
        "vmtracer vmware-esx",
        "cdp run",
    ]:
        with pytest.raises(ConfigError):
            parse("eos", bad)


def test_readback_ignores_member_order_but_detects_a_lost_field_or_binding():
    requested = samples("iosxe")["override"]
    reordered = requested.replace(" platform\n capability", " capability\n platform")
    same = check_device("iosxe", requested, readback=reordered)
    assert same.comparison == "equivalent-model"
    assert not same.changed_fields
    assert not same.passed_offline_checks  # the review warnings still apply
    lost = check_device("iosxe", requested, readback=reordered.replace(" version\n", ""))
    assert lost.changed_fields == ("system/config/cdp-tlv-list/blocked-tlv",)
    moved = check_device(
        "iosxe",
        requested,
        readback=reordered.replace("filter-tlv-list LAB-EDGE", "filter-tlv-list LAB-GLOBAL"),
    )
    assert moved.comparison == "different"
    assert moved.changed_fields == ("interfaces/interface/config/cdp-filter-tlv-list",)


def test_override_review_only_flags_fields_absent_from_the_selected_list():
    raw = samples("iosxe")["override"]
    global_off = "cdp-filter-global-activation-unconfirmed"
    exposure = "cdp-port-list-leaves-global-fields-unfiltered"
    assert {global_off, exposure} <= set(check_device("iosxe", raw).candidate.issues)
    active = samples("iosxe")["override-active"]
    verdict = check_device("iosxe", active).candidate
    assert global_off not in verdict.issues and exposure in verdict.issues
    strict = active.replace(" version\n", " version\n platform\n capability\n cos\n")
    extra = check_device("iosxe", strict).candidate
    assert "cdp-interface-filter-overrides-global" in extra.issues
    assert exposure not in extra.issues
    assert global_off not in check_device("iosxe", samples("iosxe")["staged"]).candidate.issues
