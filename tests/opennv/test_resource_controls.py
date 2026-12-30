"""Validate selected device-specific allocations and alert policies without applying them."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.model import ROOT
from opennv_rosetta.resource_controls import physical_entries, render, validate

FIXTURES = Path(__file__).parents[2] / "fixtures"
PLATFORMS = ("ios", "iosxe", "iosxe_sdwan", "nxos", "eos", "iosxr", "vyos")
CONTROL = "resource-controls"
HANDLERS = (
    "sdm prefer ",
    "platform qfp utilization monitor load ",
    "system routing template-",
    "hardware access-list tcam region ",
    "hardware tcam\n",
    "hardware capacity alert table ",
    "hw-module profile stats acl-permit",
    "no hw-module profile stats acl-permit",
    "hw-module profile route scale lpm ",
    "hw-module profile tcam format access-list ",
    "set system conntrack table-size ",
    "set system conntrack hash-size ",
    "set system conntrack expect-table-size ",
)


def cases():
    for p in PLATFORMS:
        source = "research" if p == "vyos" else "hardware"
        for row in json.loads((FIXTURES / source / f"{p}.json").read_text()):
            if row["native"].startswith(HANDLERS):
                yield pytest.param(p, row["native"], id=row["id"])


@pytest.mark.parametrize("p,native", tuple(cases()))
def test_review_stays_blocking_for_all_resource_cases(p, native):
    model = parse(p, native)
    controls = model[ROOT][CONTROL]
    assert controls["profile"] == p
    rendered = translate(p, model)
    assert parse(p, rendered) == model
    normalized = rendered.strip().replace("'", "") if p == "vyos" else rendered.strip()
    assert normalized == native.strip()
    report = check_device(p, native, readback=rendered)
    assert report.candidate.round_trip and not report.candidate.unresolved
    assert any(i.endswith("review-required") for i in report.candidate.issues)
    assert not report.passed_offline_checks
    with pytest.raises(ConfigError):
        parse(p, native.rstrip() + "\n" + native)
    for target in PLATFORMS:
        if target != p:
            with pytest.raises(ConfigError):
                translate(target, model)


@pytest.mark.parametrize(
    "p,line",
    [
        ("ios", "sdm prefer nat"),
        ("ios", "sdm prefer indirect-ipv4-and-ipv6-routing extra"),
        ("ios", "sdm prefer dual-ipv4-and-ipv6"),
        ("ios", "sdm prefer routing\nsdm prefer access"),
        ("iosxe", "sdm prefer access"),
        ("iosxe", "sdm prefer custom"),
        ("iosxe", "sdm prefer default"),
        ("iosxe", "no sdm prefer"),
        ("iosxe", "sdm prefer nat\nsdm prefer core"),
        ("iosxe", "platform qfp utilization monitor load 80"),
        ("iosxe_sdwan", "sdm prefer core"),
        ("iosxe_sdwan", "platform qfp utilization monitor load 65536"),
        ("iosxe_sdwan", "platform qfp utilization monitor load 80 percent"),
        ("iosxe_sdwan", "platform qfp utilization monitor load 080"),
        ("nxos", "hardware access-list tcam region e-racl 0"),
        ("nxos", "hardware access-list tcam region e-racl 257"),
        ("nxos", "hardware access-list tcam region e-racl 1024"),
        (
            "nxos",
            "hardware access-list tcam region e-racl 512\nhardware access-list tcam region e-qos 256",
        ),
        ("nxos", "hardware access-list tcam region e-qos 512"),
        (
            "nxos",
            "hardware access-list tcam region e-qos-lite 256\nhardware access-list tcam region e-qos-lite 512",
        ),
        ("nxos", "system routing template-lpm-heavy\nsystem routing template-internet-peering"),
        ("nxos", "system routing template-unlisted"),
        ("nxos", "interface Ethernet1/1\n system routing template-lpm-heavy"),
        ("eos", "hardware tcam"),
        ("eos", "hardware tcam\n profile default copy default"),
        ("eos", "hardware tcam\n profile LAB copy other"),
        ("eos", "hardware tcam\n profile LAB copy default\nsystem profile tcam LAB"),
        (
            "eos",
            "hardware tcam\n profile LAB copy default\nhardware capacity alert table EFP feature Slice-2 threshold 99",
        ),
        ("eos", "hardware capacity alert table IFP feature Slice-5 threshold 100"),
        ("eos", "hardware capacity alert table IFP feature Slice-5 threshold 90"),
        ("eos", "hardware capacity alert table EFP feature Slice-16 threshold 99"),
        (
            "eos",
            "hardware capacity alert table IFP feature Slice-5 threshold 95\nhardware capacity alert table IFP feature Slice-5 threshold 99",
        ),
        ("iosxr", "hw-module profile route scale lpm wide-entries"),
        (
            "iosxr",
            "hw-module profile route scale lpm full-scale\nhw-module profile route scale lpm tcam-banks",
        ),
        (
            "iosxr",
            "hw-module profile tcam format access-list ipv4 src-addr common-acl location 0/0/CPU0",
        ),
        ("vyos", "set system conntrack table-size 0"),
        ("vyos", "set system conntrack hash-size 1023"),
        ("vyos", "set system conntrack hash-size 50000001"),
        ("vyos", "set system conntrack expect-table-size -1"),
        ("vyos", "set system conntrack table-size 1000\nset system conntrack table-size 2048"),
        ("vyos", "set system conntrack table-size 50000001"),
    ],
)
def test_reject_unmodeled_or_unsafe_variants(p, line):
    with pytest.raises(ConfigError):
        parse(p, line)


@pytest.mark.parametrize("n", [0, 1, 49, 50, 75, 90, 91, 60535, 65535])
def test_qfp_keeps_raw_value(n):
    line = f"platform qfp utilization monitor load {n}"
    data = parse("iosxe_sdwan", line)[ROOT][CONTROL]
    assert data == {"profile": "iosxe_sdwan", "qfp-monitor-load": n}
    assert render("iosxe_sdwan", data).strip() == line


def test_nexus_slice_width_and_region_order():
    line = "hardware access-list tcam region e-racl 256\nhardware access-list tcam region e-qos 256"
    for suffix, physical in [("e-qos", 768), ("e-qos-lite", 512)]:
        c = line.replace("e-qos", suffix)
        m = parse("nxos", c)
        assert physical_entries(m[ROOT][CONTROL]["egress-region"]) == physical
        assert translate("nxos", m).strip() == c


def test_slice_warning_suppression_is_detected_and_separate_from_capacity():
    c = "hardware capacity alert table IFP feature Slice-5 threshold 0\nhardware capacity alert table EFP feature Slice-5 threshold 99"
    result = check_device("eos", c)
    assert result.candidate.round_trip
    assert "eos-tcam-capacity-warnings-disabled" in result.candidate.issues
    assert (
        "eos-tcam-capacity-warnings-disabled"
        not in check_device("eos", c.replace("threshold 0", "threshold 95")).candidate.issues
    )


def test_linecard_key_family_scope_and_location():
    rows = json.loads((FIXTURES / "hardware/iosxr.json").read_text())
    a, b = [
        r["native"]
        for r in rows
        if r["native"].startswith("hw-module profile tcam format access-list ")
    ]
    multi = "\n".join([a, b, a.replace("0/7/CPU0", "0/8/CPU0")])
    model = parse("iosxr", multi)
    assert len(model[ROOT][CONTROL]["acl-format"]) == 3
    assert parse("iosxr", translate("iosxr", model)) == model
    for cmd in (
        a.replace("common-acl ", ""),
        a.replace("0/7/CPU0", "0/07/CPU0"),
        a.replace("src-addr", "udf1"),
        b.replace("ipv6", "ipv4"),
        multi + "\nhw-module profile route scale lpm tcam-banks",
    ):
        with pytest.raises(ConfigError):
            parse("iosxr", cmd)


@pytest.mark.parametrize(
    "key,minimum", [("hash-size", 1024), ("table-size", 1), ("expect-table-size", 1)]
)
def test_independent_conntrack_bounds(key, minimum):
    for value in (minimum, 50_000_000):
        data = {"profile": "vyos", key: value}
        assert parse("vyos", render("vyos", data))[ROOT][CONTROL] == data
    for value in (minimum - 1, 50_000_001, True, 1.0, "12345", {}, []):
        with pytest.raises(ConfigError):
            render("vyos", {"profile": "vyos", key: value})


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {},
        {"profile": {}},
        {"profile": "sonic", "sdm-template": "access"},
        {"profile": "ios", "sdm-template": []},
        {"profile": "iosxe", "sdm-template": "core", "routing-template": "lpm-heavy"},
        {"profile": "iosxe_sdwan", "qfp-monitor-load": True},
        {"profile": "nxos", "egress-region": []},
        {"profile": "nxos", "egress-region": [{"region": [], "entries": 256}]},
        {"profile": "nxos", "egress-region": [{"region": "e-racl", "entries": 256.0}]},
        {
            "profile": "iosxr",
            "acl-format": [
                {"family": "ipv4", "location": "0/0/CPU0", "common-acl": True, "qualifier": []}
            ],
        },
        {"profile": "eos", "tcam-copy": "LAB\nsystem profile tcam LAB"},
        {"profile": "eos", "capacity-alert": [{"table": "IFP", "slice": True, "threshold": 95}]},
        {"profile": "eos", "capacity-alert": [{"table": "EFP", "slice": 2, "threshold": False}]},
    ],
)
def test_direct_model_rejects_invalid_data(bad):
    with pytest.raises(ConfigError):
        validate(bad)
