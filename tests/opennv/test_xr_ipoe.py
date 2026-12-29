"""Offline contract tests for IOS XR IPoE templates."""

import pytest

from opennv_rosetta import ConfigError, xr_ipoe
from opennv_rosetta.native import Statement


def statement(command, *parents):
    return Statement(0, tuple(parents), command)


def projection_for(commands):
    projection = xr_ipoe.Projection("iosxr")
    projection.consume(statement("dynamic-template"))
    for parents, command in commands:
        assert projection.consume(statement(command, *parents))
    return projection


def test_dual_stack_profile_renders_documented_native_shape():
    commands = [
        (("dynamic-template",), "type ipsubscriber LAB-IPOE"),
        (
            ("dynamic-template", "type ipsubscriber LAB-IPOE"),
            "accounting aaa list default type session periodic-interval 5",
        ),
        (
            ("dynamic-template", "type ipsubscriber LAB-IPOE"),
            "ipv4 verify unicast source reachable-via rx",
        ),
        (("dynamic-template", "type ipsubscriber LAB-IPOE"), "ipv4 unnumbered Loopback1"),
        (("dynamic-template", "type ipsubscriber LAB-IPOE"), "ipv6 enable"),
    ]
    candidate = projection_for(commands).data()
    assert candidate["template"][0]["ipv6-enabled"] is True
    rendered = xr_ipoe.render("iosxr", candidate)
    assert rendered == (
        "dynamic-template\n type ipsubscriber LAB-IPOE\n"
        "  accounting aaa list default type session periodic-interval 5\n"
        "  ipv4 verify unicast source reachable-via rx\n"
        "  ipv4 unnumbered Loopback1\n  ipv6 enable\n !\n!\n"
    )


@pytest.mark.parametrize(
    "commands",
    [
        [(("dynamic-template",), "type ipsubscriber A")],
        [
            (("dynamic-template",), "type ipsubscriber A"),
            (("dynamic-template",), "type ipsubscriber A"),
        ],
        [
            (("dynamic-template",), "type ipsubscriber A"),
            (("dynamic-template", "type ipsubscriber A"), "ipv4 unnumbered Loopback0"),
            (("dynamic-template", "type ipsubscriber A"), "ipv4 unnumbered Loopback1"),
        ],
    ],
)
def test_empty_duplicate_and_incomplete_fail(commands):
    with pytest.raises(ConfigError):
        projection_for(commands).data()


@pytest.mark.parametrize(
    "command",
    [
        "ipv4 unnumbered Loopback01",
        "ipv4 unnumbered GigabitEthernet0/0/0/0",
        "ipv4 verify unicast source reachable-via any",
        "ipv6 enable foo",
        "accounting aaa list default type session periodic-interval 65536",
        "accounting aaa list default type session periodic-interval 60 dual-stack-delay 31",
        "ipv6 nd managed-config-flag",
    ],
)
def test_unrecognized_and_out_of_range_values_fail_closed(command):
    projection = projection_for([(("dynamic-template",), "type ipsubscriber A")])
    with pytest.raises(ConfigError):
        projection.consume(statement(command, "dynamic-template", "type ipsubscriber A"))


def test_mixed_profile_is_rejected():
    with pytest.raises(ConfigError):
        xr_ipoe.Projection("iosxe")


def test_family_specific_variations_are_bounded():
    v4 = projection_for(
        [
            (("dynamic-template",), "type ipsubscriber V4"),
            (("dynamic-template", "type ipsubscriber V4"), "ipv4 unnumbered Loopback10"),
        ]
    ).data()
    v6 = projection_for(
        [
            (("dynamic-template",), "type ipsubscriber V6"),
            (("dynamic-template", "type ipsubscriber V6"), "ipv6 enable"),
            (
                ("dynamic-template", "type ipsubscriber V6"),
                "ipv6 verify unicast source reachable-via rx",
            ),
            (
                ("dynamic-template", "type ipsubscriber V6"),
                "accounting aaa list default type session periodic-interval 60 dual-stack-delay 1",
            ),
        ]
    ).data()
    xr_ipoe.validate(v4)
    xr_ipoe.validate(v6)


def test_absent_candidate_is_empty_and_renders_nothing():
    projection = xr_ipoe.Projection("iosxr")
    assert projection.data() is None
    assert xr_ipoe.render("iosxr", {}) == ""


@pytest.mark.parametrize(
    "body",
    [
        "",
        " type ipsubscriber LAB\n",
        " type ipsubscriber LAB\n  ipv6 enable\n  ipv4 verify unicast source reachable-via rx\n",
        " type ipsubscriber LAB\n  ipv4 unnumbered Loopback1\n  ipv6 verify unicast source reachable-via rx\n",
        " type ipsubscriber LAB\n  ipv6 enable\n  accounting aaa list default type session periodic-interval 65536\n",
        " type ipsubscriber LAB\n  ipv6 enable\n  accounting aaa list default type session periodic-interval 1 dual-stack-delay 0\n",
    ],
)
def test_incomplete_templates_do_not_disappear_from_the_projection(body):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse("iosxr", "hostname SITE\ndynamic-template\n" + body)


def test_separate_template_families_and_loopback_resolution():
    from opennv_rosetta import ROOT, check_device, parse, translate

    native = (
        "dynamic-template\n type ipsubscriber Z\n  ipv4 unnumbered Loopback1\n !\n"
        " type ipsubscriber A\n  ipv6 enable\n"
        "  accounting aaa list default type session periodic-interval 65535 dual-stack-delay 30\n !\n!\n"
    )
    model = parse("iosxr", native)
    assert [t["name"] for t in model[ROOT]["xr-ipoe"]["template"]] == ["Z", "A"]
    assert parse("iosxr", translate("iosxr", model)) == model
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    standalone = check_device("iosxr", native).candidate
    assert standalone.round_trip and not standalone.passed
    assert {r.code for r in standalone.unresolved} == {
        "xr-ipoe-loopback",
        "xr-ipoe-subscriber-accounting-list",
    }
    combined = check_device(
        "iosxr", "interface Loopback1\n ipv4 address 192.0.2.1 255.255.255.255\n!\n" + native
    ).candidate
    assert combined.round_trip and {r.code for r in combined.unresolved} == {
        "xr-ipoe-subscriber-accounting-list"
    }
