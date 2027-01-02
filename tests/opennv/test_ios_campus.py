"""Classic IOS campus roles and strict scope boundaries."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.openconfig import to_openconfig
from opennv_rosetta.references import check_references

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
PAIR = FIXTURES / "devices" / "ios-campus"
BORDER = (PAIR / "border.cfg").read_text()
CONTROL = (PAIR / "control.cfg").read_text()
HEADER = "router lisp\n encapsulation vxlan\n"
KEY = "ios-campus-vxlan"


@pytest.mark.parametrize("name,raw", [("border", BORDER), ("control", CONTROL)])
def test_saved_device_is_the_hardware_plan_and_reports_review(name, raw):
    cases = json.loads((FIXTURES / "hardware" / "ios.json").read_text())
    case = next(c for c in cases if c["id"] == "ios-campus-vxlan-" + name)
    assert case["native"] == raw
    model = parse("ios", raw)
    assert check_references(model) == ()
    rendered = translate("ios", model)
    assert parse("ios", rendered) == model
    assert rendered.count("router lisp\n") == 1
    assert rendered.index("interface Loopback") < rendered.index("router lisp")
    report = check_device("ios", raw, readback=rendered)
    assert report.comparison == "equivalent-model"
    assert "ios-campus-hardware-underlay-and-forwarding-review-required" in report.candidate.issues
    assert ("ios-campus-site-authentication-review-required" in report.candidate.issues) == (
        name == "control"
    )
    with pytest.raises(ConfigError):
        to_openconfig(model)


def test_source_and_remote_roles_remain_distinct():
    model = parse("ios", BORDER)
    campus = model[ROOT][KEY]
    assert "lisp-itr" not in model[ROOT]
    assert campus["campus-source"] == [
        {"name": "TenGigabitEthernet4/12", "source-locator": "Loopback10"}
    ]
    assert campus["lisp-eid-table"][1] == {
        "table": "BLUE",
        "instance-id": 51,
        "map-request-prefix": ["203.0.113.128/25", "2001:db8:51::/64"],
    }
    assert campus["lisp-address-family"][1] == {
        "afi": "ipv6",
        "sgt": True,
        "proxy-etr": True,
        "proxy-itr": "192.0.2.10",
        "itr-map-resolver": ["192.0.2.20"],
    }
    rendered = translate("ios", model)
    assert rendered.count("interface TenGigabitEthernet4/12") == 1
    assert " vrf forwarding BLUE\n ip address " in rendered
    assert " ip lisp source-locator Loopback10\n!" in rendered
    for alternative in (
        BORDER.replace("\n exit\n", "\n  exit\n"),
        BORDER.replace("\n exit\n", "\n"),
    ):
        assert parse("ios", alternative) == model


def test_two_sites_and_explicit_zero_can_be_written_without_widening_permission():
    raw = HEADER + (
        " site GLOBAL\n  eid-prefix instance-id 0 203.0.113.0/24\n exit\n"
        " site OTHER\n  eid-prefix instance-id 16777215 203.0.113.0/24 accept-more-specifics\n exit\n"
        " ipv4 map-server\n"
    )
    model = parse("ios", raw)
    output = translate("ios", model)
    assert output.count("accept-more-specifics") == 1
    assert " eid-prefix 203.0.113.0/24\n" in output
    assert " eid-prefix instance-id 16777215 " in output
    assert parse("ios", output) == model


@pytest.mark.parametrize(
    "profile", ["iosxe", "iosxe_sdwan", "iosxr", "nxos", "eos", "sonic", "vyos"]
)
def test_cannot_change_platform(profile):
    with pytest.raises(ConfigError):
        translate(profile, parse("ios", CONTROL))


@pytest.mark.parametrize(
    "native",
    [
        CONTROL.replace(" encapsulation vxlan\n", ""),
        CONTROL.replace(" vxlan", " lisp"),
        CONTROL.replace(" site site1", " site site1\n  authentication-key OMIT-ME"),
        CONTROL.replace(" site site1", " site site1\n  site nested"),
        CONTROL.replace(" ipv4 map-server", " ipv4 map-server\n ipv4 map-server"),
        CONTROL.replace(" exit\n ipv4 map-server", "  ipv4 map-server"),
        CONTROL.replace("51 203.0.113.128/25", "0 203.0.113.0/25"),
        CONTROL.replace("1 weight 100", "256 weight 100"),
        CONTROL.replace("weight 100", "weight 101"),
        BORDER.replace(" 192.0.2.10 priority", " 224.0.0.1 priority"),
        BORDER.replace(" ipv4 proxy-itr 192.0.2.10", " ipv4 proxy-itr 0.0.0.0"),
        BORDER.replace(" ipv6 itr map-resolver 192.0.2.20", " ipv6 itr map-resolver 2001:db8::20"),
        BORDER.replace("instance-id 51", "instance-id 16777216"),
        BORDER.replace("instance-id 51", "instance-id 0"),
        BORDER.replace("203.0.113.0/25", "203.0.113.1/25"),
        BORDER.replace("2001:db8:51::/64", "ff00::/8"),
        BORDER.replace("map-request", "map-request extra"),
        BORDER.replace(" source-locator Loopback10", " source-locator Vlan10"),
        BORDER.replace(" no switchport", " switchport"),
        BORDER.replace("TenGigabitEthernet4/12", "Vlan200"),
        HEADER,
        HEADER + " site EMPTY\n ipv4 map-server\n",
        HEADER + " ipv4 sgt\nrouter lisp\n ipv4 map-server\n",
        HEADER + " ipv4 sgt\n exit\n ipv4 map-server\n",
        HEADER + " ipv4 itr map-resolver 192.0.2.20\n" * 3,
    ],
)
def test_invalid_or_incomplete_sections_fail_without_echo(native):
    with pytest.raises(ConfigError) as caught:
        parse("ios", native)
    assert "OMIT-ME" not in str(caught.value)


@pytest.mark.parametrize(
    "before,after,code",
    [
        ("vrf BLUE instance-id", "vrf ABSENT instance-id", "ios-campus-vrf"),
        ("source-locator Loopback10", "source-locator Loopback12", "ios-campus-source-locator"),
        ("192.0.2.10 priority", "192.0.2.99 priority", "ios-campus-local-locator"),
        ("proxy-itr 192.0.2.10", "proxy-itr 192.0.2.99", "ios-campus-proxy-itr"),
    ],
)
def test_local_reference_gaps_are_visible(before, after, code):
    issues = check_references(parse("ios", BORDER.replace(before, after)))
    assert {issue.code for issue in issues} == {code}


def test_rejects_missing_port_and_conflicting_lisp_owners():
    model = parse("ios", BORDER)
    model[ROOT][KEY]["campus-source"][0]["name"] = "GigabitEthernet2/2"
    with pytest.raises(ConfigError):
        validate(model)
    with pytest.raises(ConfigError):
        merge(parse("ios", "router lisp\n ipv4 itr\n"), parse("ios", CONTROL))


def test_structured_input_cannot_drop_a_required_field():
    model = parse("ios", CONTROL)
    del model[ROOT][KEY]["lisp-locator-set"][0]["campus-locator"][0]["weight"]
    with pytest.raises(ConfigError):
        translate("ios", model)
