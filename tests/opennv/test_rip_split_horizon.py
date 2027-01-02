"""Keep physical port, routing process and address-family scope distinct."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.rip import validate

XR = "router rip\n interface GigabitEthernet0/0/0/0\n"
NX = "interface Ethernet1/1\n ip router rip PARTNER\n"
CLASSIC = "interface GigabitEthernet1\n"


def round_trip(platform, source):
    device = parse(platform, source)
    assert device == parse(platform, translate(platform, device))
    return device[ROOT]


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
@pytest.mark.parametrize("prefix", ["", "no "])
def test_classic_ipv4_setting_does_not_create_a_rip_process(platform, prefix):
    source = CLASSIC + f" {prefix}ip split-horizon\n"
    device = round_trip(platform, source)
    assert "rip" not in device
    assert device["interfaces"]["interface"][0]["config"]["ios-ip-split-horizon"] is (not prefix)
    assert "router rip" not in translate(platform, {ROOT: device})
    assert (
        "rip-split-horizon-disabled" in check_device(platform, source).candidate.issues
    ) == bool(prefix)
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", {ROOT: device})


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_process_controls_do_not_move_to_ports_or_to_a_second_process(platform):
    text = (
        "ipv6 router rip A\n split-horizon\n poison-reverse\n"
        "ipv6 router rip B\n no split-horizon\n no poison-reverse\n"
        "ipv6 router rip C\n"
    )
    a, b, c = round_trip(platform, text)["rip"]["rip-process"]
    assert a["split-horizon"] is True and a["poison-reverse"] is True
    assert b["split-horizon"] is False and b["poison-reverse"] is False
    assert "split-horizon" not in c and "poison-reverse" not in c


def test_xr_override_is_preserved_and_flagged():
    text = XR + "  split-horizon disable\n  poison-reverse\n"
    (link,) = round_trip("iosxr", text)["rip"]["rip-process"][0]["rip-interface"]
    assert link["split-horizon"] is False and link["poison-reverse"] is True
    report = check_device("iosxr", text)
    assert "xr-rip-poison-reverse-ignored" in report.candidate.issues
    assert not report.passed_offline_checks


def test_nexus_pending_controls_bind_by_family_and_port():
    source = (
        "interface Ethernet1/1\n ip rip poison-reverse\n no ipv6 rip poison-reverse\n"
        " ipv6 router rip V6\n ip router rip V4\n"
    )
    rows = round_trip("nxos", source)["rip"]["rip-process"]
    values = {p["id"]: p["rip-interface"][0]["poison-reverse"] for p in rows}
    assert values == {"V4": True, "V6": False}


def test_vyos_separate_protocols_on_one_port():
    text = (
        "set protocols rip interface eth0 split-horizon poison-reverse\n"
        "set protocols ripng interface eth0 split-horizon disable\n"
    )
    processes = round_trip("vyos", text)["rip"]["rip-process"]
    assert {p["family"]: p["rip-interface"][0]["split-horizon-mode"] for p in processes} == {
        "ipv4": "poison-reverse",
        "ipv6": "disable",
    }


def test_vyos_tagged_and_untagged_ports_have_distinct_choices():
    source = (
        "set protocols rip interface eth0.217 split-horizon poison-reverse\n"
        "set protocols rip interface eth0 split-horizon disable\n"
    )
    ports = round_trip("vyos", source)["rip"]["rip-process"][0]["rip-interface"]
    assert {p["name"]: p["split-horizon-mode"] for p in ports} == {
        "eth0": "disable",
        "eth0.217": "poison-reverse",
    }


@pytest.mark.parametrize(
    "profile, source",
    [
        ("ios", CLASSIC + " ip split-horizon\n no ip split-horizon\n"),
        ("iosxe", CLASSIC + " ip rip poison-reverse"),
        ("iosxe_sdwan", CLASSIC + " no ip split-horizon"),
        ("iosxe_sdwan", "ipv6 router rip sdwan\n poison-reverse"),
        ("ios", "router rip\n poison-reverse"),
        ("iosxr", XR + "  split-horizon disable\n  no split-horizon disable"),
        ("nxos", NX + " ipv6 rip poison-reverse"),
        ("nxos", NX + " ip rip poison-reverse\n no ip rip poison-reverse"),
        ("eos", "interface Ethernet1\n ip rip split-horizon"),
        ("vyos", "set protocols rip interface eth0 split-horizon poisoned-reverse"),
        ("vyos", "set protocols rip interface eth0.4095 split-horizon disable"),
        ("vyos", "set protocols ripng interface eth0 split-horizon disabled"),
        (
            "vyos",
            "set protocols rip interface eth0 split-horizon disable\n"
            "set protocols rip interface eth0 split-horizon poison-reverse",
        ),
    ],
)
def test_reject_unqualified_or_conflicting_syntax(profile, source):
    with pytest.raises(ConfigError):
        parse(profile, source)


@pytest.mark.parametrize(
    "profile, text, level, field, value",
    [
        ("ios", "ipv6 router rip A", "process", "split-horizon", 0),
        ("iosxe_sdwan", "ipv6 router rip sdwan", "process", "poison-reverse", True),
        ("iosxr", XR, "link", "split-horizon", "false"),
        ("iosxr", XR, "process", "poison-reverse", False),
        ("nxos", NX, "link", "split-horizon", False),
        ("nxos", NX, "link", "poison-reverse", 1),
        ("nxos", NX, "link", "split-horizon-mode", "disable"),
        ("vyos", "set protocols rip interface eth0", "link", "split-horizon-mode", True),
    ],
)
def test_reject_structured_payloads_that_would_lose_scope(profile, text, level, field, value):
    data = parse(profile, text)[ROOT]["rip"]
    process = data["rip-process"][0]
    scope = process if level == "process" else process["rip-interface"][0]
    scope[field] = value
    with pytest.raises(ConfigError):
        validate(data)


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos", "iosxr", "vyos"])
def test_all_documented_horizon_variations(profile):
    cases = json.loads(Path("fixtures/research", profile + ".json").read_bytes())
    selected = [
        r
        for r in cases
        if "rip" in r["id"]
        and any(command in r["native"] for command in ("split-horizon", "poison-reverse"))
    ]
    assert len(selected) >= 4
    for row in selected:
        round_trip(profile, row["native"])


@pytest.mark.parametrize(
    "folder, left, right, needle, normal, risk, code",
    [
        (
            "extranet-vyos",
            "iosxe.cfg",
            "vyos.set",
            "interface GigabitEthernet1\n",
            " ip split-horizon\n",
            " no ip split-horizon\n",
            "left-rip-split-horizon-disabled",
        ),
        (
            "extranet-nxos",
            "left.cfg",
            "right.cfg",
            " ip router rip PARTNER\n",
            " no ip rip poison-reverse\n",
            " ip rip poison-reverse\n",
            "left-rip-poison-reverse-peer-review-required",
        ),
        (
            "extranet-xr",
            "../../../fixtures/devices/extranet/ios.cfg",
            "iosxr.cfg",
            " interface TenGigE0/0/0/1\n",
            "  no split-horizon disable\n  no poison-reverse\n",
            "  split-horizon disable\n",
            "right-rip-split-horizon-disabled",
        ),
        (
            "extranet-vyos",
            "iosxe.cfg",
            "vyos.set",
            "",
            "",
            "set protocols rip interface eth0 split-horizon disable\n",
            "right-rip-split-horizon-disabled",
        ),
    ],
)
def test_partner_check_handles_explicit_safe_controls_and_names_route_risks(
    folder, left, right, needle, normal, risk, code
):
    from opennv_rosetta.extranet import check_extranet

    root = Path("docs/examples") / folder
    agreement = (root / "agreement.json").read_text()
    files = [(root / key).read_text() for key in (left, right)]
    side = int(code.startswith("right-"))
    original = files[side]
    assert needle in original
    files[side] = original.replace(needle, needle + normal, 1)
    assert check_extranet(agreement, *files).passed_agreement_checks
    files[side] = original.replace(needle, needle + risk, 1)
    report = check_extranet(agreement, *files)
    assert code in report.issues and not report.passed_agreement_checks
