"""Keep AsterNOS Enterprise v6 QinQ examples in their vendor profile."""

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
from opennv_rosetta import parse as parse_device
from opennv_rosetta import sonic_asternos_qinq as qinq

ROOT = Path(__file__).parents[2]
FIXTURE = ROOT / "fixtures/distribution/sonic-asternos-qinq.json"
YANG = ROOT / "opennv_rosetta/yang/opennv-sonic-asternos-qinq.yang"
LIBRARY = ROOT / "opennv_rosetta/yang/asternos-qinq-library.json"
CASES = json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_cases_have_manual_expected_models_and_canonical_cli(case):
    assert case["feature"] == "QinQ and EVC"
    assert case["profile"] == qinq.PROFILE
    assert (
        case["source"]
        == "https://docs.asternos.com/enterprise/v6/command-line-reference/ethernet-switching/qinq-configuration/"
    )
    assert case["scope"] and case["assumption"] and case["verification"]
    assert qinq.parse(case["native"]) == case["expected"]
    assert qinq.render(case["expected"]).rstrip("\n") == case["native"]
    assert qinq.parse(qinq.render(case["expected"])) == case["expected"]
    with pytest.raises(ConfigError):
        parse_device("sonic", case["native"])


def test_at_least_twelve_distinct_positive_examples_cover_documented_forms():
    assert len(CASES) >= 12
    assert len({case["native"] for case in CASES}) == len(CASES)
    native = "\n".join(case["native"] for case in CASES)
    for command in (
        "qinq protocol 0x8100",
        "qinq protocol 0x88a8",
        "no qinq protocol",
        "qinq enable",
        "vlan-stack tagged",
        "vlan-stack untagged",
        "remark-dot1p",
        "remark-tc",
        "no vlan-stack tagged",
        "no vlan-stack untagged",
    ):
        assert command in native


@pytest.mark.parametrize(
    "native",
    [
        "",
        "interface ethernet 0\n qinq enable\n exit",
        "interface ethernet 10000\n qinq enable\n exit",
        "interface Ethernet 1\n qinq enable\n exit",
        "interface ethernet 1\n qinq protocol 0x9100\n exit",
        "interface ethernet 1\n qinq protocol 0X88A8\n exit",
        "interface ethernet 1\n qinq protocol 0x88a8 extra\n exit",
        "interface ethernet 1\n qinq enable extra\n exit",
        "interface ethernet 1\n no qinq enable\n exit",
        "interface ethernet 1\n vlan-stack tagged 0 100\n exit",
        "interface ethernet 1\n vlan-stack tagged 100 4095\n exit",
        "interface ethernet 1\n vlan-stack tagged 100 200 remark-dot1p 8\n exit",
        "interface ethernet 1\n vlan-stack tagged 100 200 remark-tc 8\n exit",
        "interface ethernet 1\n vlan-stack tagged 100 200 remark-tc 1 remark-dot1p 2\n exit",
        "interface ethernet 1\n vlan-stack tagged 100 200 extra\n exit",
        "interface ethernet 1\n no vlan-stack tagged 100\n exit",
        "interface ethernet 1\n no vlan-stack untagged 100\n exit",
        "interface ethernet 1\n qinq enable\n vlan-stack tagged 100 200\n exit",
        "interface ethernet 1\n qinq protocol 0x88a8\n no qinq protocol\n exit",
        "interface ethernet 1\n no vlan-stack tagged\n vlan-stack tagged 100 200\n exit",
        "interface ethernet 1\n vlan-stack tagged 100 200\n no vlan-stack tagged\n exit",
        "interface ethernet 1\n qinq protocol 0x88a8\n qinq protocol 0x8100\n exit",
        "interface ethernet 1\n qinq enable\n exit\ninterface ethernet 1\n qinq enable\n exit",
        "interface ethernet 1\n qinq enable\n exit\nshow interface vlan-stack",
        "interface ethernet 1\n qinq enable\n",
        "interface ethernet 1\n qinq enable\n exit\n\n",
    ],
)
def test_parser_rejects_unsupported_or_malformed_cli(native):
    with pytest.raises(ConfigError):
        qinq.parse(native)


@pytest.mark.parametrize(
    "native",
    [
        "interface ethernet 1\n qinq enable\n exit\n" + "x" * 65536,
        "interface ethernet 1\n qinq enable\n exit\n#",
    ],
)
def test_parser_rejects_oversized_or_non_ascii(native):
    with pytest.raises(ConfigError):
        qinq.parse(native)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda value: value.update(extra="x"),
        lambda value: value[qinq.ROOT].update(extra="x"),
        lambda value: value[qinq.ROOT].update(profile="asternos-routing-gateway"),
        lambda value: value[qinq.ROOT]["interface"].append(
            {"name": "Ethernet1", "basic-enabled": True}
        ),
        lambda value: value[qinq.ROOT]["interface"][0].update(name="Ethernet0"),
        lambda value: value[qinq.ROOT]["interface"][0].update(protocol="0x9100"),
        lambda value: value[qinq.ROOT]["interface"][0].update({"reset-protocol": False}),
        lambda value: value[qinq.ROOT]["interface"][0].update({"basic-enabled": False}),
        lambda value: value[qinq.ROOT]["interface"][0].update(
            {"stack-rule": [{"mode": "bad", "vlan-id": 1, "stack-id": 2}]}
        ),
        lambda value: value[qinq.ROOT]["interface"][0].update(
            {"stack-rule": [{"mode": "tagged", "vlan-id": 4095, "stack-id": 2}]}
        ),
        lambda value: value[qinq.ROOT]["interface"][0].update(
            {"stack-rule": [{"mode": "tagged", "vlan-id": 1, "stack-id": 4095}]}
        ),
        lambda value: value[qinq.ROOT]["interface"][0].update(
            {"stack-rule": [{"mode": "tagged", "vlan-id": 1, "stack-id": 2, "remark-dot1p": 8}]}
        ),
        lambda value: value[qinq.ROOT]["interface"][0].update(
            {"stack-rule": [{"mode": "tagged", "vlan-id": 1, "stack-id": 2, "remark-tc": 8}]}
        ),
        lambda value: value[qinq.ROOT]["interface"][0].update(
            {"clear-stack": ["tagged", "tagged"]}
        ),
        lambda value: value[qinq.ROOT]["interface"].clear(),
    ],
)
def test_validator_rejects_mutated_or_unrepresentable_models(mutate):
    model = deepcopy(CASES[4]["expected"])
    mutate(model)
    with pytest.raises(ConfigError):
        qinq.render(model)


def _yang_model():
    return DataModel.from_file(str(LIBRARY), [str(YANG.parent)])


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_yang_accepts_every_fixture(case):
    _yang_model().from_raw(case["expected"]).validate(ctype=ContentType.config)


def test_yang_rejects_out_of_range_stack_ids_false_switches_and_mode_conflict():
    model = _yang_model()
    candidate = deepcopy(CASES[4]["expected"])
    candidate[qinq.ROOT]["interface"][0]["stack-rule"][0]["stack-id"] = 4095
    with pytest.raises(YangsonException):
        model.from_raw(candidate).validate(ctype=ContentType.config)
    candidate = deepcopy(CASES[3]["expected"])
    candidate[qinq.ROOT]["interface"][0]["basic-enabled"] = False
    with pytest.raises(YangsonException):
        model.from_raw(candidate).validate(ctype=ContentType.config)
    candidate = deepcopy(CASES[3]["expected"])
    candidate[qinq.ROOT]["interface"][0]["stack-rule"] = [
        {"mode": "tagged", "vlan-id": 1, "stack-id": 2}
    ]
    with pytest.raises(YangsonException):
        model.from_raw(candidate).validate(ctype=ContentType.config)


def test_cli_and_documentation_do_not_promote_distribution_cli_to_community_sonic():
    doc = (ROOT / "docs/sonic-asternos-qinq.md").read_text(encoding="utf-8")
    assert "separate from community SONiC CONFIG_DB" in doc
    assert "does not qualify a release" in doc
    assert "exact Enterprise v6 build and SKU" in doc


def test_module_passes_pyang_when_available():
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
        text=True,
        check=False,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert not result.stdout
