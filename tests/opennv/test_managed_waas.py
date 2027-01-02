from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate

PROFILE = "iosxe_sdwan"
FIXTURE = Path(__file__).parents[2] / "fixtures/devices/appnav/managed.cfg"
NATIVE = FIXTURE.read_text(encoding="utf-8")


def test_managed_waas_projection_and_round_trip_preserve_member_order():
    model = parse(PROFILE, NATIVE)
    assert model[ROOT]["managed-waas"] == {
        "profile": "iosxe_sdwan",
        "controller-group": [
            {
                "name": "LAB",
                "controller": [
                    {"address": "192.0.2.1", "vrf": "2"},
                    {"address": "192.0.2.2", "vrf": "2"},
                ],
            }
        ],
        "node-group": [
            {
                "name": "NODE",
                "node-address": ["198.51.100.11", "198.51.100.12"],
            }
        ],
        "waas-context": [
            {
                "id": 1,
                "controller-group": "LAB",
                "node-group": ["NODE"],
                "service-policy": "P1",
                "enabled": True,
            }
        ],
        "intercept": [
            {"interface": "Tunnel2", "enabled": True},
            {"interface": "Tunnel3", "enabled": True},
        ],
    }
    translated = translate(PROFILE, model)
    assert parse(PROFILE, translated) == model
    assert translated.index("service-insertion waas interface Tunnel2") < translated.index(
        "service-insertion waas interface Tunnel3"
    )


def test_negative_interception_is_valid_without_other_waas_configuration():
    native = "no service-insertion waas interface Tunnel2\n"
    model = parse(PROFILE, native)
    assert model[ROOT]["managed-waas"] == {
        "profile": PROFILE,
        "intercept": [{"interface": "Tunnel2", "enabled": False}],
    }
    assert parse(PROFILE, translate(PROFILE, model)) == model


def test_managed_waas_rejects_wrong_target_profile():
    model = parse(PROFILE, NATIVE)
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    with pytest.raises(ConfigError):
        parse("iosxe", NATIVE)


@pytest.mark.parametrize(
    "old,new",
    [
        ("appnav-controller 192.0.2.2 vrf 2", "appnav-controller 192.0.2.2"),
        ("service-node 198.51.100.12", "service-node 198.51.100.999"),
    ],
    ids=("missing-required-controller-vrf", "invalid-service-node-address"),
)
def test_malformed_or_unresolved_waas_configuration_is_rejected(old, new):
    with pytest.raises(ConfigError):
        parse(PROFILE, NATIVE.replace(old, new))


def test_review_keeps_external_dependencies_visible():
    from opennv_rosetta import check_device

    result = check_device(PROFILE, NATIVE)
    assert result.candidate.round_trip
    assert {ref.code for ref in result.candidate.unresolved} == {
        "managed-waas-external-policy",
        "managed-waas-vrf",
        "managed-waas-interface",
    }
    assert not result.passed_offline_checks
    for field, code in (
        ("appnav-controller-group LAB", "managed-waas-controller"),
        ("service-node-group NODE", "managed-waas-nodes"),
    ):
        # A template may rely on definitions provisioned separately.
        sections = NATIVE.split("!\n")
        fragment = "!\n".join(
            row for row in sections if not row.startswith("service-insertion " + field)
        )
        report = check_device(PROFILE, fragment).candidate
        assert report.round_trip and code in {r.code for r in report.unresolved}


@pytest.mark.parametrize(
    "extra",
    [
        "service-insertion waas interface Tunnel2",
        "service-insertion waas interface Loopback0",
        "sdwan\n appqoe\n  tcpopt enable",
        "service-insertion service-context waas/2\n enable",
    ],
)
def test_reject_ambiguous_interception_or_mixed_service_owners(extra):
    with pytest.raises(ConfigError):
        parse(PROFILE, NATIVE + extra + "\n")


def test_service_node_cap_applies_across_groups_and_structured_input():
    model = parse(PROFILE, NATIVE)
    app = model[ROOT]["managed-waas"]
    app["waas-context"][0]["node-group"].append("SECOND")
    extra = [f"203.0.113.{i}" for i in range(1, 31)]
    app["node-group"].append({"name": "SECOND", "node-address": extra})
    assert parse(PROFILE, translate(PROFILE, model)) == model
    extra.append("203.0.113.31")
    with pytest.raises(ConfigError):
        translate(PROFILE, model)


def test_reject_structured_interception_with_an_embedded_command():
    model = parse(PROFILE, NATIVE)
    model[ROOT]["managed-waas"]["intercept"][1]["interface"] = "Tunnel3\nno router bgp 64512"
    with pytest.raises(ConfigError):
        translate(PROFILE, model)
