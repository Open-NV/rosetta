from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.cisco_ptp import Projection, render, validate
from opennv_rosetta.native import inspect

ROOT = Path(__file__).parents[2]


def project(profile: str, native: str) -> dict:
    projection = Projection(profile)
    for statement in inspect(profile, native).statements:
        projection.consume(statement)
    data = projection.data()
    if data is None:
        raise ConfigError("No PTP configuration")
    return data


def hardware_cases(profile: str) -> list[dict]:
    path = ROOT / "fixtures" / "hardware" / f"{profile}.json"
    return [row for row in json.loads(path.read_text()) if row["feature"] == "PTP and SyncE"]


@pytest.mark.parametrize("profile", ["ios", "iosxe", "iosxr", "nxos"])
def test_existing_cisco_hardware_cases_round_trip(profile: str):
    cases = hardware_cases(profile)
    assert cases
    for case in cases:
        data = project(profile, case["native"])
        assert data["profile"] == profile
        assert project(profile, render(profile, data)) == data
        model = parse(profile, case["native"])
        rendered = translate(profile, model)
        assert (
            parse(profile, rendered)["opennv-rosetta:device"]["cisco-ptp"]
            == model["opennv-rosetta:device"]["cisco-ptp"]
        )


@pytest.mark.parametrize(
    "profile,native",
    [
        (
            "iosxe",
            "ptp mode e2etransparent\nptp domain 24\ninterface TenGigabitEthernet1/0/2\n ptp enable\n",
        ),
        (
            "iosxr",
            "frequency synchronization\ninterface GigabitEthernet0/0/0/0\n frequency synchronization\n  selection input\n  time-of-day-priority 100\nptp\n clock profile g.8275.1 clock-type T-BC\n domain 24\n physical-layer-frequency\n time-of-day priority 1\ncommit\n",
        ),
        (
            "iosxr",
            "frequency synchronization\n synchronous-ethernet prefer-interface ptp-receiver\ncommit\n",
        ),
        (
            "nxos",
            "feature ptp\nptp device-type boundary-clock\nptp source 198.51.100.10\nptp domain 25\ninterface Ethernet1/11\n ptp\n ptp transport ipv4\n ptp transmission unicast\n ptp role dynamic\n ptp peer 198.51.100.11\n",
        ),
    ],
)
def test_new_documented_variants_round_trip(profile: str, native: str):
    data = project(profile, native)
    assert project(profile, render(profile, data)) == data
    model = parse(profile, native)
    assert (
        parse(profile, translate(profile, model))["opennv-rosetta:device"]["cisco-ptp"]
        == model["opennv-rosetta:device"]["cisco-ptp"]
    )


def test_full_parser_and_renderer_include_the_profile_bound_subtree():
    source = """ptp mode e2etransparent
ptp domain 24
interface TenGigabitEthernet1/0/2
 ptp enable
"""
    model = parse("iosxe", source)
    ptp = model["opennv-rosetta:device"]["cisco-ptp"]
    assert ptp == {
        "profile": "iosxe",
        "mode": "e2etransparent",
        "domain": 24,
        "ptp-interface": [{"interface-name": "TenGigabitEthernet1/0/2", "enabled": True}],
    }
    output = translate("iosxe", model)
    assert "ptp mode e2etransparent\n" in output
    assert " ptp enable\n" in output
    assert parse("iosxe", output)["opennv-rosetta:device"]["cisco-ptp"] == ptp


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", "ptp mode boundary\nptp domain 24\n"),
        ("iosxe", "ptp mode boundary\n"),
        ("iosxe", "interface TenGigabitEthernet1/0/2\n ptp mode boundary pdelay-req\n"),
        ("iosxr", "ptp\n clock profile g.8275.1 clock-type T-BC\n"),
        ("iosxr", "ptp\n domain 24\n unknown-command\n"),
        ("nxos", "feature ptp\nptp device-type boundary-clock\nptp domain 24\n"),
        (
            "nxos",
            "feature ptp\nptp device-type boundary-clock\nptp source 198.51.100.10\nptp domain 24\ninterface Ethernet1/11\n ptp\n ptp transmission unicast\n ptp role dynamic\n ptp peer 198.51.100.11\n",
        ),
    ],
)
def test_invalid_or_incomplete_native_is_rejected(profile: str, native: str):
    with pytest.raises(ConfigError):
        project(profile, native)


def test_profile_crossing_and_unsupported_values_are_rejected():
    data = project("iosxe", "ptp mode e2etransparent\n")
    with pytest.raises(ConfigError):
        render("ios", data)
    data["profile"] = "ios"
    validate(data)  # The native IOS and IOS XE transparent-clock subsets coincide.
    data["profile"] = "nxos"
    with pytest.raises(ConfigError):
        validate(data)
    with pytest.raises(ConfigError):
        project("iosxe", "ptp mode e2etransparent\nptp mode boundary pdelay-req\n")
    with pytest.raises(ConfigError):
        project("iosxe", "ptp mode e2etransparent\nptp domain 128\n")


@pytest.mark.parametrize(
    "native",
    [
        "feature ptp\nptp device-type boundary-clock\nptp source 198.51.100.10\nptp domain 25\ninterface Ethernet1/11\n ptp\n ptp transport ipv4\n ptp transmission unicast\n ptp role dynamic\n ptp peer 198.51.100.10\n ptp peer 198.51.100.11\n",
        "feature ptp\nptp device-type boundary-clock\nptp source 0.0.0.0\nptp domain 25\n",
        "feature ptp\nptp device-type boundary-clock\nptp source 198.51.100.10\nptp domain 25\ninterface Ethernet1/11\n ptp\n ptp transport ipv4\n ptp transmission multicast\n ptp role dynamic\n ptp peer 198.51.100.11\n",
    ],
)
def test_nxos_unicast_peer_shape_is_exact(native: str):
    with pytest.raises(ConfigError):
        project("nxos", native)


@pytest.mark.parametrize("domain", [23, 24, 43, 44])
def test_xr_telecom_profile_bounds_and_session_terminator(domain):
    cfg = f"ptp\n clock profile g.8275.1 clock-type T-BC\n domain {domain}\ncommit\n"
    if not 24 <= domain <= 43:
        with pytest.raises(ConfigError):
            parse("iosxr", cfg)
        return
    model = parse("iosxr", cfg)
    assert translate("iosxr", model).endswith("commit\n")
    assert parse("iosxr", translate("iosxr", model)) == model
    for extra in ("commit\n", "ptp\n domain 24\n", "hostname after-transaction\n"):
        with pytest.raises(ConfigError):
            parse("iosxr", cfg + extra)


def test_xr_hybrid_fragment_retains_global_and_interface_priority_and_commit():
    case = next(c for c in hardware_cases("iosxr") if c["id"].endswith("hybrid-synce-input"))
    assert "commit" not in case["native"].splitlines()
    session = case["native"] + "commit\n"
    result = translate("iosxr", parse("iosxr", session))
    for text in (
        " physical-layer-frequency\n",
        " time-of-day priority 1\n",
        "  time-of-day-priority 100\n",
        "commit\n",
    ):
        assert result.count(text) == 1


@pytest.mark.parametrize("domain", [0, 1, 3, 4, 127, 128, 255])
def test_xe_explicit_configurable_domains_and_port_exclusion(domain):
    cfg = f"ptp mode boundary delay-req\nptp domain {domain}\ninterface GigabitEthernet1/0/1\n no ptp enable\n"
    if 4 <= domain <= 127:
        assert " no ptp enable\n" in translate("iosxe", parse("iosxe", cfg))
    else:
        with pytest.raises(ConfigError):
            parse("iosxe", cfg)


@pytest.mark.parametrize(
    "cfg",
    [
        "interface Ethernet1/1\n description uplink\n",
        "interface loopback0\n description local\n",
        "interface Vlan90\n description gateway\n",
    ],
)
def test_nexus_non_timing_settings_do_not_create_clock_ports(cfg):
    assert "cisco-ptp" not in parse("nxos", cfg)["opennv-rosetta:device"]


@pytest.mark.parametrize("name", ["Ethernet1/10.4", "GigabitEthernet1/0/3", "EthernetX", "eth1/10"])
def test_nexus_rejects_non_physical_port_formats(name):
    cfg = hardware_cases("nxos")[0]["native"]
    with pytest.raises(ConfigError):
        parse("nxos", cfg.replace("Ethernet1/10", name))


def test_nexus_peer_must_differ_from_local_address():
    cfg = next(row["native"] for row in hardware_cases("nxos") if "role dynamic" in row["native"])
    with pytest.raises(ConfigError):
        parse("nxos", cfg.replace("ptp peer 198.51.100.11", "ptp peer 198.51.100.10"))


@pytest.mark.parametrize("profile", ["iosxe", "iosxr", "nxos", "eos"])
def test_timing_attachments_share_physical_interface_headers(profile):
    from opennv_rosetta import check_device

    for row in hardware_cases(profile):
        model = parse(profile, row["native"])
        rendered = translate(profile, model)
        headers = [line for line in rendered.splitlines() if line.startswith("interface ")]
        assert len(headers) == len(set(headers))
        assert parse(profile, rendered) == model
        review = check_device(profile, row["native"], readback=rendered)
        assert "clock-hardware-profile-and-lock-review-required" in review.candidate.issues
        assert not review.passed_offline_checks
