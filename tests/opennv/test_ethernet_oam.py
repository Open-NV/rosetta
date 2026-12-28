from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, ethernet_oam
from opennv_rosetta.native import inspect

ROOT = Path(__file__).parents[2]


def _hardware_cases():
    for path in sorted((ROOT / "fixtures/hardware").glob("*.json")):
        profile = path.stem
        for case in json.loads(path.read_text(encoding="utf-8")):
            if case.get("feature") == "Ethernet OAM":
                yield profile, case


def _project(profile: str, native: str):
    projection = ethernet_oam.Projection(profile)
    snapshot = inspect(profile, native)
    consumed = []
    for statement in snapshot.statements:
        handled = projection.consume(statement)
        if statement.command.startswith(
            (
                "ethernet oam",
                "mode ",
                "ethernet cfm",
                "domain ",
                "service ",
                "continuity-check",
                "mep ",
                "monitor ethernet oam",
                "profile ",
                "link-error",
                "symbol ",
                "recovery-time ",
            )
        ):
            consumed.append((statement.command, handled))
    assert consumed and all(handled for _, handled in consumed), consumed
    return projection.data()


def _render_full(profile: str, data: dict) -> str:
    output = ethernet_oam.render(profile, data)
    for name in sorted(ethernet_oam.interface_names(data)):
        header = f"interface {name} l2transport" if profile == "iosxr" else f"interface {name}"
        output += header + "\n"
        output += "".join(
            " " + line + "\n" for line in ethernet_oam.interface_lines(profile, name, data)
        )
    return output


@pytest.mark.parametrize(
    "profile,case",
    list(_hardware_cases()),
    ids=lambda value: value if isinstance(value, str) else value["id"],
)
def test_hardware_ethernet_oam_examples_roundtrip(profile, case):
    data = _project(profile, case["native"])
    assert data is not None and data["profile"] == profile
    ethernet_oam.validate(data)
    rendered = _render_full(profile, data)
    restored = _project(profile, rendered)
    assert restored == data
    for name in ethernet_oam.interface_names(data):
        assert ethernet_oam.interface_lines(profile, name, data)


def test_unrelated_statements_and_interface_headers_remain_unhandled():
    projection = ethernet_oam.Projection("ios")
    snapshot = inspect("ios", "interface GigabitEthernet0/1\n ip policy route-map LAB\n")
    assert projection.consume(snapshot.statements[0]) is False
    assert projection.consume(snapshot.statements[1]) is False
    assert projection.data() is None
    assert projection.consume(inspect("ios", "ip routing\n").statements[0]) is False


@pytest.mark.parametrize(
    ("profile", "native", "target"),
    [
        (
            "iosxe",
            "ethernet cfm global\nrouter ospf 10\n service-policy input LAB\n",
            "service-policy input LAB",
        ),
        (
            "iosxr",
            "ethernet cfm\nrouter ospf 10\n domain LAB level 3\n service LAB-SVC down-meps\n",
            "domain LAB level 3",
        ),
        (
            "iosxr",
            "ethernet cfm\ninterface TenGigE0/0/0/1\n service LAB-SVC down-meps\n",
            "service LAB-SVC down-meps",
        ),
    ],
)
def test_cfm_state_does_not_claim_unrelated_service_or_domain_children(profile, native, target):
    projection = ethernet_oam.Projection(profile)
    snapshot = inspect(profile, native)
    matched = [statement for statement in snapshot.statements if statement.command == target]
    assert len(matched) == 1
    assert projection.consume(matched[0]) is False


@pytest.mark.parametrize(
    "native",
    [
        "interface GigabitEthernet0/1\n ethernet oam mode active\n ethernet oam mode passive\n",
        "interface Ethernet2/15\n ethernet oam\n  mode unsupported\n",
        "ethernet cfm ieee\nethernet cfm global\nethernet cfm domain LAB level 8\n",
        "ethernet cfm ieee\nethernet cfm global\nethernet cfm domain LAB level 3\n service lab vlan 0\n",
        "ethernet cfm\n domain LAB level 3 id string LAB-DOMAIN\n  service LAB-SVC down-meps\n   continuity-check interval 1m loss-threshold 1\n",
    ],
)
def test_conflicting_or_invalid_oam_inputs_reject(native):
    if native.startswith("ethernet cfm\n domain"):
        profile = "iosxr"
    elif native.startswith("ethernet cfm ieee"):
        profile = "iosxe"
    elif "Ethernet2/15" in native:
        profile = "nxos"
    else:
        profile = "ios"
    with pytest.raises(ConfigError):
        _project(profile, native)


def test_cross_profile_references_and_missing_cfm_services_reject():
    with pytest.raises(ConfigError):
        ethernet_oam.validate(
            {
                "profile": "eos",
                "lfs-profile": [
                    {
                        "name": "LAB",
                        "symbol-action": "log",
                        "symbol-period": {"value": 300, "unit": "frames"},
                        "symbol-threshold": 20,
                        "recovery-time": 40,
                    }
                ],
                "oam-port": [{"name": "Ethernet1/1", "profile-ref": "OTHER"}],
            }
        )
    with pytest.raises(ConfigError):
        ethernet_oam.validate(
            {
                "profile": "iosxr",
                "cfm-domain": [{"name": "LAB", "level": 3, "id-string": "LAB-DOMAIN"}],
            }
        )


@pytest.mark.parametrize(
    "profile,case",
    list(_hardware_cases()),
    ids=lambda value: value if isinstance(value, str) else value["id"],
)
def test_complete_oam_projection_preserves_scope_and_requires_peer_review(profile, case):
    from opennv_rosetta import ROOT as DEVICE
    from opennv_rosetta import check_device, parse, translate

    data = parse(profile, case["native"])
    native = translate(profile, data)
    assert parse(profile, native) == data
    result = check_device(profile, case["native"], readback=native)
    assert result.candidate.round_trip and not result.passed_offline_checks
    assert "ethernet-oam-peer-and-hardware-review-required" in result.candidate.issues
    if profile == "iosxe_sdwan":
        assert "enabled" not in data[DEVICE]["ethernet-oam"]["oam-port"][0]
    if profile == "iosxr":
        assert native.count(" l2transport") == 1
        with pytest.raises(ConfigError):
            parse(profile, native.replace(" l2transport", ""))
        with pytest.raises(ConfigError):
            parse(
                profile,
                native.replace(
                    " l2transport", " l2transport\n ipv4 address 192.0.2.1 255.255.255.0"
                ),
            )
    with pytest.raises(ConfigError):
        translate("iosxe" if profile != "iosxe" else "ios", data)


@pytest.mark.parametrize(
    "profile,source",
    [
        ("ios", "interface GigabitEthernet0/1\n ethernet oam mode active"),
        ("nxos", "interface Ethernet1/2\n ethernet oam\n mode passive"),
        ("iosxr", "interface TenGigE0/0/0/1 l2transport\n description NO-CFM"),
    ],
)
def test_incomplete_link_context_rejected(profile, source):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse(profile, source)


MANAGED_CFM = """ethernet cfm ieee
ethernet cfm global
ethernet evc LAB-EVC
ethernet cfm domain LAB level 3
 service LAB-MA evc LAB-EVC vlan 112 direction down
  continuity-check
  continuity-check interval 10s
interface GigabitEthernet0/1
 ethernet oam mode passive
 ethernet oam
 cfm mep domain LAB mpid 101 service LAB-MA
  alarm notification all
"""


def test_managed_cfm_domain_evc_mep_alarm_roundtrip():
    from opennv_rosetta import parse, translate

    data = parse("iosxe_sdwan", MANAGED_CFM)
    from opennv_rosetta import ROOT

    oam = data[ROOT]["ethernet-oam"]
    assert oam["cfm-domain"][0]["service"][0] == {
        "name": "LAB-MA",
        "kind": "evc-vlan",
        "vlan-id": 112,
        "evc": "LAB-EVC",
        "continuity-check": True,
        "interval": "10s",
    }
    assert oam["oam-port"][0]["mep"] == {"domain": "LAB", "id": 101, "service": "LAB-MA"}
    assert oam["oam-port"][0]["cfm-alarm-all"] is True
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", data)) == data


@pytest.mark.parametrize(
    "native",
    [
        MANAGED_CFM.replace("ethernet evc LAB-EVC\n", ""),
        MANAGED_CFM.replace(
            "cfm mep domain LAB mpid 101 service LAB-MA", "cfm mep domain LAB mpid 0 service LAB-MA"
        ),
        MANAGED_CFM.replace("alarm notification all", "alarm notification remote"),
        MANAGED_CFM.replace("  alarm notification all", "alarm notification all"),
        MANAGED_CFM.replace("  continuity-check\n", " continuity-check\n"),
        MANAGED_CFM.replace(
            "interface GigabitEthernet0/1\n ethernet oam mode passive",
            "interface GigabitEthernet0/1\n description LAB\n  ethernet oam mode passive",
        ),
        MANAGED_CFM.replace("service LAB-MA evc LAB-EVC", "service LAB-MA evc OTHER-EVC"),
        MANAGED_CFM.replace("cfm mep domain LAB", "cfm mep domain UNKNOWN"),
        MANAGED_CFM.replace(
            "service LAB-MA evc LAB-EVC", "service LAB-MA evc LAB-EVC\n service LAB-MA evc LAB-EVC"
        ),
        MANAGED_CFM.replace(
            "ethernet evc LAB-EVC\n", "ethernet evc LAB-EVC\nethernet evc LAB-EVC\n"
        ),
        MANAGED_CFM.replace(
            "ethernet evc LAB-EVC\n", "ethernet evc LAB-EVC\nethernet evc lab-evc\n"
        ),
        MANAGED_CFM.replace(
            "ethernet cfm domain LAB level 3",
            "ethernet cfm domain LAB level 3\nethernet cfm domain LAB level 3",
        ),
        MANAGED_CFM + "interface GigabitEthernet0/1\n cfm mep domain LAB mpid 102 service LAB-MA\n",
    ],
)
def test_managed_cfm_rejects_missing_references_bad_alarm_parent_or_duplicates(native):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native)


def test_managed_cfm_rejects_cfm_commands_outside_interface_or_domain():
    from opennv_rosetta import parse

    for native in (
        "cfm mep domain LAB mpid 101 service LAB-MA\n",
        "ethernet cfm global\n service LAB-MA evc LAB-EVC vlan 112 direction down\n",
    ):
        with pytest.raises(ConfigError):
            parse("iosxe_sdwan", native)


@pytest.mark.parametrize(
    "native",
    [
        "interface " + MANAGED_CFM.split("interface ")[1],
        MANAGED_CFM.replace("GigabitEthernet0/1", "TenGigE0/1"),
        MANAGED_CFM + "interface " + MANAGED_CFM.split("interface ")[1].replace("0/1", "0/2"),
    ],
)
def test_managed_mep_requires_qualified_port_service_and_distinct_id(native):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native)
