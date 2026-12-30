"""Closed offline checks for documented AsterNOS Routing & Gateway RIP CLI."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest
from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from opennv_rosetta import ConfigError
from opennv_rosetta import sonic_asternos_rip as rip

SOURCE = Path(__file__).parents[2] / "fixtures/distribution/sonic-asternos-rip.json"
CASES = json.loads(SOURCE.read_text(encoding="utf-8"))
YANG = Path(__file__).parents[2] / "opennv_rosetta/yang/opennv-sonic-asternos-rip.yang"


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_vendor_documented_cases_round_trip(case):
    assert case["feature"] == "RIP and RIPng"
    assert case["profile"] == rip.PROFILE
    assert case["source"].startswith("https://docs.asternos.com/routing/command-line-reference/")
    assert case["scope"] and case["assumption"] and case["verification"]
    parsed = rip.parse(case["native"], case["profile"])
    assert parsed == case["expected"]
    assert rip.render(parsed) == case["native"] + "\n"
    assert rip.parse(rip.render(parsed), case["profile"]) == parsed


def test_explicit_version_control_is_ipv4_only():
    native = "router rip\n network ethernet 3\n version 2"
    model = rip.parse(native, rip.PROFILE)
    assert model[rip.ROOT]["ripv4"]["version"] == 2
    with pytest.raises(ConfigError):
        rip.parse("router ripng\n network ethernet 3\n version 2", rip.PROFILE)


@pytest.mark.parametrize(
    "native",
    [
        "",
        "router rip\n network ethernet 0",
        "router rip\n network ethernet 17",
        "router rip\n network 192.0.2.0/24",
        "router rip\n network ethernet 3\n no passive-interface ethernet 3",
        "router rip\n network ethernet 3\n no version 2",
        "router rip\n network ethernet 3\n timers basic 4 180 120",
        "router rip\n network ethernet 3\n timers basic 30 0 120",
        "router rip\n network ethernet 3\n timers basic 30 180 2147483648",
        "router rip\n network ethernet 3\n timers basic " + "9" * 5000 + " 180 120",
        "router rip\n network ethernet 3\n\nrouter ripng\n network ethernet 4\n",
        "router ripng\n network ethernet 3\n version 2",
        "router rip\n network ethernet 3\n redistribute static",
        "router rip\n network ethernet 3\n passive-interface ethernet 4",
        "router rip\n network ethernet 3\nrouter rip\n network ethernet 4",
        "router rip\n network ethernet 3\n exit",
        "router rip\n network ethernet 3\n private-token",
    ],
)
def test_parser_rejects_unsupported_or_malformed_forms(native):
    with pytest.raises(ConfigError):
        rip.parse(native, rip.PROFILE)


@pytest.mark.parametrize("profile", ["sonic", "asternos-enterprise-v6", None, True])
def test_parser_rejects_unscoped_or_untyped_profile(profile):
    with pytest.raises(ConfigError):
        rip.parse("router rip\n network ethernet 3", profile)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda value: value.update(extra="x"),
        lambda value: value[rip.ROOT].update(extra="x"),
        lambda value: value[rip.ROOT].update(profile="sonic"),
        lambda value: value[rip.ROOT].update(
            ripv4={"network-interface": ["Ethernet3"], "version": 3}
        ),
        lambda value: value[rip.ROOT].update(
            ripv4={"network-interface": ["Ethernet3"], "version": 2.0}
        ),
        lambda value: value[rip.ROOT]["ripv4"].update(extra="x"),
        lambda value: value[rip.ROOT]["ripv4"].update(
            **{"network-interface": ["Ethernet3", "Ethernet3"]}
        ),
        lambda value: value[rip.ROOT]["ripv4"].update(**{"network-interface": [["Ethernet3"]]}),
        lambda value: value[rip.ROOT]["ripv4"].update(
            **{"network-interface": ["Ethernet3"], "passive-interface": ["Ethernet4"]}
        ),
        lambda value: value[rip.ROOT]["ripv4"].update(
            **{
                "network-interface": ["Ethernet3"],
                "timers": {"update": True, "timeout": 180, "garbage": 120},
            }
        ),
        lambda value: value[rip.ROOT].update(ripv4=None, ripng=None),
    ],
)
def test_validator_rejects_mutated_or_unrepresentable_models(mutate):
    value = deepcopy(CASES[0]["expected"])
    mutate(value)
    with pytest.raises(ConfigError):
        rip.validate(value)


def test_dedicated_yang_module_accepts_fixture_instances(tmp_path):
    library = tmp_path / "asternos-yang-library.json"
    library.write_text(
        json.dumps(
            {
                "ietf-yang-library:modules-state": {
                    "module-set-id": "opennv-asternos-rip-test",
                    "module": [
                        {
                            "name": "opennv-sonic-asternos-rip",
                            "revision": "2026-12-29",
                            "conformance-type": "implement",
                        }
                    ],
                }
            }
        ),
        encoding="utf-8",
    )
    model = DataModel.from_file(str(library), [str(YANG.parent)])
    for case in CASES:
        model.from_raw(case["expected"]).validate(ctype=ContentType.config)
    with pytest.raises(YangsonException):
        model.from_raw({rip.ROOT: {"profile": rip.PROFILE, "ripv4": None, "ripng": None}}).validate(
            ctype=ContentType.config
        )


def test_dedicated_yang_module_passes_pyang():
    pyang = shutil.which("pyang")
    if pyang is None:
        candidate = Path(sys.executable).with_name("pyang")
        if candidate.is_file():
            pyang = str(candidate)
    if pyang is None:
        pytest.skip("pyang is not installed")
    result = subprocess.run(
        [pyang, "-p", str(YANG.parent), str(YANG)],
        capture_output=True,
        check=False,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert not result.stdout


@pytest.mark.parametrize("family,keyword", [("rip", ""), ("ripng", "ipv6 ")])
def test_both_ethernet_filter_directions_and_scope(family, keyword):
    base = f"router {family}\n network ethernet 16\n"

    def binding(name, direction):
        return f" {keyword}distribute-list prefix {name} {direction} ethernet 16\n"

    first = binding("PartnerIn", "in")
    text = base + first + binding("PartnerOut", "out")
    checked = rip.parse(text, rip.PROFILE)
    assert rip.render(checked) == text
    for wrong in (
        text + first,
        text + binding("Other", "in"),
        base + first.replace("ethernet 16", "ethernet 4"),
        base + first.replace(" in ", " both "),
        base + first.replace("PartnerIn", "A" * 64),
        base + first.replace("PartnerIn", "P/1"),
        text.replace(
            "router " + family + "\n", "router " + ("rip" if family == "ripng" else "ripng") + "\n"
        ),
    ):
        with pytest.raises(ConfigError):
            rip.parse(wrong, rip.PROFILE)
    for field in ["direction", "name", "interface"]:
        bad = deepcopy(checked)
        bad[rip.ROOT]["ripv4" if family == "rip" else "ripng"]["prefix-filter"][0][field] = []
        with pytest.raises(ConfigError):
            rip.validate(bad)
