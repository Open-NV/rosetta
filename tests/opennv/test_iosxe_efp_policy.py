"""Service policy references, rewrite scope and directional readback regressions."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.references import check_references


def example(suffix):
    path = Path(__file__).parents[2] / "fixtures/research/iosxe.json"
    return next(r["native"] for r in json.loads(path.read_bytes()) if r["id"] == "iosxe-" + suffix)


def test_original_example_stays_unresolved_without_an_evc():
    original = example("ethernet-wan-evc-qos")
    model = parse("iosxe", original)
    assert [(i.code, i.item) for i in check_references(model)] == [("ethernet-service-evc", 1)]
    (efp,) = model[ROOT]["ethernet-services"]["service-instance"]
    assert efp == {
        "id": 333,
        "interface": "GigabitEthernet0/0/1",
        "evc-name": "evc1",
        "outer-vlan": 10,
        "rewrite": "translate-1-to-1-symmetric",
        "rewrite-outer-vlan": 300,
        "bridge-domain": 1,
        "policy-input": "WAN-INGRESS",
    }
    rendered = translate("iosxe", model)
    assert "  bridge-domain 1\n" in rendered
    assert "ethernet evc evc1" not in rendered
    assert parse("iosxe", rendered) == model
    assert (
        "iosxe-police-implicit-action-and-burst-review-required"
        in check_device("iosxe", original).candidate.issues
    )


@pytest.mark.parametrize(
    "suffix",
    [
        "global-registry",
        "named-ingress",
        "named-egress",
        "two-directions",
        "two-handoffs",
        "two-services",
        "explicit-policer",
        "egress-unnamed",
        "ingress-unnamed",
        "coexisting-tags",
    ],
)
def test_complete_examples_are_round_trippable_but_require_review(suffix):
    native = example("evc-" + suffix)
    model = parse("iosxe", native)
    assert not check_references(model)
    rendered = translate("iosxe", model)
    assert parse("iosxe", rendered) == model
    assert not check_device("iosxe", native).passed_offline_checks
    if "service-policy " in native:
        assert (
            "iosxe-efp-qos-direction-and-hardware-review-required"
            in check_device("iosxe", native).candidate.issues
        )
        assert (
            rendered.index("policy-map ")
            < rendered.index("interface ")
            < rendered.index("service-policy ")
        )
        assert "qos-service-policy-binding" in model[ROOT]["qos"]
        assert model[ROOT]["qos"]["qos-service-policy-binding"] == []
    for target in ("ios", "iosxe_sdwan", "iosxr", "nxos", "eos", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            translate(target, model)


@pytest.mark.parametrize(
    "field,value", [("evc-name", "wrong"), ("policy-input", "wrong"), ("policy-output", "wrong")]
)
def test_missing_reference_is_attributed_to_efp_direction(field, value):
    model = parse("iosxe", example("evc-two-directions"))
    model[ROOT]["ethernet-services"]["service-instance"][0][field] = value
    expected = "ethernet-service-" + ("evc" if field == "evc-name" else field)
    assert [(i.code, i.item) for i in check_references(model)] == [(expected, 1)]
    assert value not in repr(check_references(model))


@pytest.mark.parametrize(
    "change",
    [
        {"outer-vlan": 0},
        {"rewrite-inner-vlan": 2},
        {"inner-vlan": 100},
        {"rewrite-outer-vlan": 4095},
        {"rewrite-outer-vlan": True},
        {"evc-name": "bad\nname"},
        {"evc-name": "x" * 101},
        {"policy-output": "A" * 65},
        {"rewrite": "translate-2-to-2-symmetric"},
        {"policy-input": "bad name"},
        {"policy-input": "WAN-OUT"},
    ],
)
def test_reject_direct_model_corruption_and_egress_queue_on_input(change):
    broken = deepcopy(parse("iosxe", example("evc-two-directions")))
    broken[ROOT]["ethernet-services"]["service-instance"][0].update(change)
    with pytest.raises(ConfigError):
        validate(broken)


@pytest.mark.parametrize(
    "before,after",
    [
        ("ethernet evc evc1", "ethernet evc evc1\nethernet evc EVC1"),
        (
            "service-policy output WAN-OUT",
            "service-policy output WAN-OUT\n  service-policy output WAN-OUT",
        ),
        ("bridge domain 1", "bridge domain 1\n  bridge-domain 1"),
        ("dot1q 10\n", "dot1q 10 second-dot1q 11\n"),
        ("encapsulation dot1q 10\n  ", ""),
        ("1-to-1", "1-to-2"),
        (" symmetric", ""),
        ("service-policy input WAN-INGRESS", "service-policy input WAN-OUT"),
    ],
)
def test_fail_closed_on_direction_conflicts_and_unsupported_forms(before, after):
    native = example("evc-two-directions").replace("bridge-domain", "bridge domain")
    assert native.count(before) == 1
    with pytest.raises(ConfigError):
        parse("iosxe", native.replace(before, after))


@pytest.mark.parametrize("input_vlan,target_vlan", [(1, 4094), (4094, 1), (120, 220), (10, 300)])
def test_port_and_service_policies_do_not_cross_scopes(input_vlan, target_vlan):
    native = example("evc-two-directions").replace(
        " no ip address", " no ip address\n service-policy input WAN-INGRESS"
    )
    native = native.replace("dot1q 10\n", f"dot1q {input_vlan}\n").replace(
        "dot1q 300 symmetric", f"dot1q {target_vlan} symmetric"
    )
    model = parse("iosxe", native)
    rendered = translate("iosxe", model)
    assert rendered.count("service-policy input WAN-INGRESS") == 2
    assert parse("iosxe", rendered) == model
    assert len(model[ROOT]["qos"]["qos-service-policy-binding"]) == 1
    for line in (
        "\n service-policy input WAN-INGRESS\n",
        "\n  service-policy input WAN-INGRESS\n",
        "\n  service-policy output WAN-OUT\n",
    ):
        assert line in rendered
        assert (
            check_device("iosxe", native, readback=rendered.replace(line, "\n")).comparison
            == "different"
        )


def test_same_instance_on_separate_handoffs_is_not_one_attachment():
    native = example("evc-two-handoffs")
    model = parse("iosxe", native)
    first, second = model[ROOT]["ethernet-services"]["service-instance"]
    assert first["id"] == second["id"] == 333 and first["interface"] != second["interface"]
    second["policy-input"] = first.pop("policy-input")
    assert not check_references(model)
    assert (
        check_device("iosxe", native, readback=translate("iosxe", model)).comparison == "different"
    )
