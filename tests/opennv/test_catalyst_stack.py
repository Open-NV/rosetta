"""Stack provisioning is persistent. Election preferences require a separate check."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import (
    ROOT,
    ConfigError,
    check_device,
    cli,
    parse,
    stack_audit,
    stack_election,
    stack_members,
    translate,
)
from opennv_rosetta.model import merge

FIX = Path(__file__).parents[2] / "fixtures"
EXAMPLES = json.loads((FIX / "supplements/stack-elections.json").read_bytes())
PLATFORMS = [
    ("ios", "catalyst-3750x", "ws-c3750x-24p", 9),
    ("iosxe", "catalyst-9300", "c9300-24u", 8),
]


@pytest.mark.parametrize("profile,family,sku,limit", PLATFORMS)
def test_stack_inventory_tracks_member_and_slot_zero_ethernet_references(
    profile, family, sku, limit
):
    base = f"switch {limit} provision {sku}\nswitch 1 provision {sku}\n"
    port = f"GigabitEthernet{limit}/0/24"
    native = (
        base
        + f"vlan 231\n!\ninterface {port}\n switchport\n switchport mode access\n switchport access vlan 231\n!\n"
    )
    model = parse(profile, native)
    assert model[ROOT]["stack-members"] == {
        "profile": profile,
        "stack-member": [{"number": 1, "model": sku}, {"number": limit, "model": sku}],
    }
    rendered = translate(profile, model)
    assert rendered.index("switch 1 provision") < rendered.index("interface ")
    assert parse(profile, rendered) == model
    assert merge(model, model) == model
    result = check_device(profile, native, readback=rendered)
    assert result.comparison == "equivalent-model" and not result.candidate.unresolved
    assert "stack-members-sku-ring-and-interface-map-review-required" in result.candidate.issues
    for substitute, issue in [
        ("2/0/1", "stack-provisioned-member"),
        ("1/0/25", "stack-downlink-port"),
    ]:
        bad = native.replace(port, "GigabitEthernet" + substitute)
        assert {r.code for r in check_device(profile, bad).candidate.unresolved} == {issue}
    for other in ("iosxe_sdwan", "nxos", "eos", "iosxe" if profile == "ios" else "ios"):
        with pytest.raises(ConfigError):
            translate(other, model)
    with pytest.raises(ConfigError):
        merge(model, parse(profile, f"switch 1 provision {sku}\n"))


@pytest.mark.parametrize("profile,family,sku,limit", PLATFORMS)
def test_all_model_spellings_verify_slot_and_cli_boundaries(profile, family, sku, limit):
    corpus = json.loads((FIX / "research" / (profile + ".json")).read_bytes())
    explicit = {r["id"] for r in corpus if r["feature"] == "stack-members"}
    for model in stack_members.MODELS[profile]:
        assert profile + "-stack-members-" + model in explicit
        for member in (1, limit):
            raw = f"switch {member} provision {model.upper()}\n"
            assert translate(profile, parse(profile, raw)) == raw.lower()
    for num in ["00", "01", str(limit + 1), "9" * 5000]:
        with pytest.raises(ConfigError):
            parse(profile, f"switch {num} provision {sku}")
        with pytest.raises(ConfigError):
            stack_election.parse(profile, family, f"switch {num} priority 5")


@pytest.mark.parametrize("profile,family,sku,limit", PLATFORMS)
def test_physical_ring_cannot_mix_virtual_stack_or_change_actions(profile, family, sku, limit):
    base = f"switch 1 provision {sku}\n"
    virtual = (
        "stackwise-virtual\n domain 10\n!\n"
        if profile == "iosxe"
        else "switch virtual domain 10\n switch 1\n!\n"
    )
    for suffix in (
        virtual,
        "switch 1 priority 15\n",
        "switch 1 renumber 2\n",
        "no switch 1 provision\n",
        base,
    ):
        with pytest.raises(ConfigError):
            parse(profile, base + suffix)
    with pytest.raises(ConfigError):
        merge(parse(profile, base), parse(profile, virtual))
    with pytest.raises(ConfigError):
        stack_election.parse(profile, family, base)


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda x: x["id"])
def test_declaration_and_observation_regression(example):
    platform, family, text = example["profile"], example["family"], example["native"]
    with pytest.raises(ConfigError):
        parse(platform, text)
    result = stack_audit.audit(platform, family, text, example.get("readback"))
    assert result == example["expected"]
    assert result["requires_hardware_review"]
    assert stack_election.render(result["plan"]) == text
    assert "0200." not in json.dumps(result)
    if "readback" in example:
        assert result["comparison"] == (
            "different" if example["id"].endswith(("-missing", "-lower")) else "matching-priorities"
        )
        assert result["additional_members"] == (
            [3] if example["id"].endswith("-additional") else []
        )


@pytest.mark.parametrize("profile,family,sku,limit", PLATFORMS)
def test_real_priority_inputs_stay_out_of_the_running_config(profile, family, sku, limit):
    items = json.loads((FIX / "hardware" / (profile + ".json")).read_bytes())
    (entry,) = [
        r
        for r in items
        if r["id"] in {"ios-3750x-stack-priority", "iosxe-c9300-stackwise-priority"}
    ]
    report = stack_audit.audit(profile, family, entry["native"])
    assert report["plan"]["mode"] == (
        "global-configuration" if profile == "ios" else "privileged-exec"
    )
    assert report["comparison"] == "unobserved"
    with pytest.raises(ConfigError):
        parse(profile, entry["native"])


@pytest.mark.parametrize(
    "before,after",
    [
        ("Switch#", "hostname"),
        ("0200.0000.0002", "0200.0000.0001"),
        ("0200.0000.0002", "0100.0000.0002"),
        ("0200.0000.0001", "0000.0000.0000"),
        ("Active", "Master"),
        ("Standby", "Active"),
        ("Active", "Member"),
        ("2 Standby", "1 Standby"),
        ("2 Standby", "9 Standby"),
        ("2 Standby", "*2 Standby"),
        ("V01 Ready", "V01 Provisioned"),
        ("V01 Ready", "V01 Removed"),
        ("14 V01", "16 V01"),
        ("14 V01", "14 V01\nsecret"),
    ],
)
def test_wrong_family_nonready_or_conflicting_rows_cannot_pass(before, after):
    record = next(r for r in EXAMPLES if r["id"] == "iosxe-readback-match")
    bad = record["readback"].replace(before, after)
    assert bad != record["readback"]
    with pytest.raises(ConfigError):
        stack_audit.audit("iosxe", "catalyst-9300", record["native"], bad)


@pytest.mark.parametrize(
    "case,exit_code",
    [("match", 0), ("lower", 1), ("missing", 1), ("additional", 0), ("invalid", 2), ("long", 2)],
)
def test_cli_uses_only_requested_members_and_never_prints_raw_table(
    case, exit_code, tmp_path, monkeypatch, capsys
):
    example = next(
        x for x in EXAMPLES if x["id"] == "iosxe-readback-" + ("match" if exit_code == 2 else case)
    )
    plan, observed = tmp_path / "plan", tmp_path / "table"
    plan.write_text(example["native"])
    body = {"invalid": "SECRET-DEVICE-INPUT", "long": "x" * 4097}.get(case, example["readback"])
    observed.write_text(body)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "audit-stack-priority",
            "iosxe",
            "catalyst-9300",
            str(plan),
            "--readback",
            str(observed),
        ],
    )
    if exit_code:
        with pytest.raises(SystemExit) as exc:
            cli.main()
        assert exc.value.code == exit_code
    else:
        cli.main()
    output = capsys.readouterr()
    for token in ("0200.", "SECRET-DEVICE-INPUT", "x" * 40):
        assert token not in output.out + output.err
    if exit_code != 2:
        assert json.loads(output.out) == example["expected"]
