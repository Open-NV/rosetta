import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, parse_xr_session, translate

RESEARCH = Path(__file__).parents[2] / "fixtures" / "research"


def groups(model):
    return model[ROOT]["interfaces"]["interface"][0]["config"]["gateway-group"]


def test_scoped_research_corpus_has_all_expected_results():
    counts = {}
    for file in RESEARCH.glob("*.json"):
        p = file.stem
        for row in json.loads(file.read_text()):
            if not row["feature"].startswith("fhrp-"):
                continue
            counts[p] = counts.get(p, 0) + 1
            if p == "iosxr":
                doc = parse_xr_session(row["native"]).candidate
                with pytest.raises(ConfigError):
                    parse(p, row["native"])
            else:
                doc = parse(p, row["native"])
            native = translate(p, doc)
            assert "commit" not in native.splitlines()
            assert parse(p, native) == doc
    minimum = {
        "ios": 5,
        "iosxe": 6,
        "iosxr": 4,
        "nxos": 6,
        "eos": 2,
        "vyos": 2,
        "iosxe_sdwan": 4,
    }
    assert all(counts.get(k, 0) >= v for k, v in minimum.items())


@pytest.mark.parametrize(
    "profile, command",
    [
        ("ios", "standby 256 ip 192.0.2.1"),
        ("ios", "standby version 1\n standby 256 ip 192.0.2.1"),
        ("ios", "standby version 2\n standby 4096 ip 192.0.2.1"),
        ("ios", "standby 1 ip 192.0.2.1\n standby 1 timers 5 5"),
        ("ios", "vrrp 0 ip 192.0.2.1"),
        ("ios", "vrrp 10 ip 192.0.2.1\n vrrp 10 priority 255"),
        ("ios", "vrrp 10 ip 192.0.2.1\n vrrp 10 timers advertise 0"),
        ("ios", "vrrp 20 ip 192.0.2.1\n vrrp 20 ip 192.0.2.3"),
        ("ios", "glbp 1024 ip 192.0.2.1"),
        ("ios", "glbp 1 ip 192.0.2.1\n glbp 1 weighting 100 lower 101 upper 105"),
        ("iosxe", "standby 1 ip 224.0.0.2"),
        ("iosxe", "standby 1 priority 120"),
        ("iosxe", "standby 1 ip 192.0.2.1\n switchport mode trunk"),
        ("iosxe_sdwan", "standby 501 ip 192.0.2.1"),
        ("iosxe_sdwan", "glbp 1 ip 192.0.2.1"),
        ("iosxe_sdwan", "vrrp 5 address-family ipv6\n  address 192.0.2.1 primary"),
        (
            "iosxe_sdwan",
            "vrrp 5 address-family ipv4\n  address 192.0.2.1 primary\n  timers advertise 99",
        ),
        ("nxos", "hsrp 20 ipv6\n  ip 2001:db8::1"),
        (
            "nxos",
            "vrrpv3 2 address-family ipv4\n  address 192.0.2.5 primary\n  timers advertise 40951",
        ),
        ("nxos", "vrrpv3 2 address-family ipv4\n  address 2001:db8::1 primary"),
        ("nxos", "hsrp 15\n  priority 150\n  track 0 decrement 30\n  ip 192.0.2.1"),
        ("eos", "vrrp 256 ipv4 192.0.2.1"),
        ("eos", "vrrp 5 ipv6 192.0.2.1"),
        ("eos", "vrrp 5 ipv4 192.0.2.1\n vrrp 5 ipv4 version 1"),
    ],
)
def test_reject_ambiguous_gateway_settings(profile, command):
    with pytest.raises(ConfigError):
        parse(profile, "interface Vlan120\n " + command)


def test_gateway_family_merge_and_profile_boundaries():
    prefix = "feature vrrpv3\ninterface Vlan120\n vrrpv3 11 address-family ipv"
    v4 = parse("nxos", prefix + "4\n  address 192.0.2.254 primary\n  timers advertise 1000")
    v6 = parse("nxos", prefix + "6\n  address 2001:db8::1 primary\n  priority 115")
    result = merge(v6, v4)
    assert [item["family"] for item in groups(result)] == ["ipv4", "ipv6"]
    assert groups(result)[0]["advertisement-ms"] == 1000
    assert parse("nxos", translate("nxos", result)) == result
    classic = parse(
        "ios", "interface Vlan120\n vrrp 11 ip 192.0.2.254\n vrrp 11 timers advertise 1"
    )
    assert groups(classic)[0]["advertisement-seconds"] == 1
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", classic)


def test_vyos_no_preempt_and_delay_are_exclusive():
    text = "\n".join(
        "set high-availability vrrp group LAB " + value
        for value in (
            "interface eth0",
            "vrid 1",
            "address 192.0.2.1/24",
            "no-preempt",
            "preempt-delay 10",
        )
    )
    with pytest.raises(ConfigError):
        parse("vyos", text)


def test_xr_gateway_group_identity_and_commit_boundary():
    fragment = "router hsrp\n interface TenGigE 0/2/0/1\n  address-family ipv4\n   hsrp 22 version 2\n    address 192.0.2.1\n    track TenGigE 0/2/0/2 20\n"
    session = parse_xr_session(fragment + "commit\n")
    assert session.candidate[ROOT]["routing"]["xr-gateway"] == [
        {
            "interface": "TenGigE0/2/0/1",
            "protocol": "hsrp",
            "family": "ipv4",
            "version": 2,
            "group-id": 22,
            "address": "192.0.2.1",
            "xr-track": [{"interface": "TenGigE0/2/0/2", "decrement": 20}],
        }
    ]
    for bad in (
        fragment + "router vrrp\n",
        fragment + fragment,
        fragment.replace("ipv4", "ipv6"),
        fragment.replace("version 2", "version 3"),
        fragment.replace("/2 20", "/2 0"),
    ):
        with pytest.raises(ConfigError):
            parse("iosxr", bad)
    with pytest.raises(ConfigError):
        translate("iosxe", session.candidate)


def test_xr_gateway_research_cases_keep_native_transaction_boundary_and_map():
    mapping = dict(
        row.split("|")
        for row in (RESEARCH.parents[1] / "inventory/research-map.psv").read_text().splitlines()
    )
    fixtures = {row["id"]: row for row in json.loads((RESEARCH / "iosxr.json").read_text())}
    mapped = {"fhrp-hsrp": "FHRP HSRP", "fhrp-vrrp": "FHRP VRRP", "dhcp-relay": "DHCP relay"}
    for case_id, row in fixtures.items():
        feature = row["feature"]
        if feature not in mapped or case_id == "iosxr-dhcpv4-relay-profile":
            continue
        assert mapping[case_id] == mapped[feature]
        if feature.startswith("fhrp-"):
            assert row["native"].rstrip().endswith("commit")
            session = parse_xr_session(row["native"])
            rendered = translate("iosxr", session.candidate)
            assert "commit" not in rendered.splitlines()
            assert parse_xr_session(rendered + session.boundary).candidate == session.candidate
        else:
            candidate = parse("iosxr", row["native"])
            rendered = translate("iosxr", candidate)
            assert "commit" not in rendered.splitlines()
            assert parse("iosxr", rendered) == candidate


def test_xr_gateway_rejects_wrong_parent_duplicate_tracking_and_invalid_values():
    invalid = (
        "interface TenGigE 0/2/0/1\n  address-family ipv4\n   hsrp 10 version 2\n    address 192.0.2.1\n",
        "router vrrp\n interface GigabitEthernet 0/0/0/1\n  address-family ipv4 vrrp 0\n   address 192.0.2.1\n",
        "router vrrp\n interface GigabitEthernet 0/0/0/1\n  address-family ipv4 vrrp 1\n   address 192.0.2.1\n   priority 255\n",
        "router vrrp\n interface GigabitEthernet 0/0/0/1\n  address-family ipv4 vrrp 1\n   address 192.0.2.1\n   timer 0\n",
        "router hsrp\n interface TenGigE 0/2/0/1\n  address-family ipv4\n   hsrp 10 version 2\n    address 192.0.2.1\n    track TenGigE 0/2/0/2 20\n    track TenGigE 0/2/0/2 30\n",
    )
    for native in invalid:
        with pytest.raises(ConfigError):
            parse("iosxr", native)


@pytest.mark.parametrize("number", [0, 1, 1023, 1024])
def test_nexus_7000_uses_glbp_group_submode(number):
    native = f"feature glbp\ninterface Vlan220\n glbp {number}\n  load-balancing weighted\n  ip 192.0.2.254\n"
    model = parse("nxos", native)
    group = groups(model)[0]
    assert (group["protocol"], group["profile"], group["group-id"]) == ("glbp", "nxos", number)
    assert group["ipv4-address"] == "192.0.2.254"
    result = translate("nxos", model)
    assert f" glbp {number}\n  load-balancing weighted" in result
    assert "hsrp" not in result
    for other in ["ios", "iosxe", "iosxe_sdwan", "eos"]:
        with pytest.raises(ConfigError):
            translate(other, model)


@pytest.mark.parametrize(
    "command", ["glbp 1 ip 192.0.2.1", "glbp 1025\n  ip 192.0.2.1", "glbp 1 ipv6"]
)
def test_nxos_rejects_flat_out_of_range_or_wrong_family_glbp(command):
    with pytest.raises(ConfigError):
        parse("nxos", "interface Vlan220\n " + command)
