"""Scope, units and composition of OSPFv2 convergence settings."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate


def replay(profile, native):
    model = parse(profile, native)
    assert parse(profile, translate(profile, model)) == model
    return model[ROOT]


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "flag", ["", " no-redistribution", " no-summary", " no-redistribution no-summary"]
)
def test_nssa_per_area_only(profile, flag):
    native = f"router ospf 15\n area 0.0.0.10 nssa{flag}\n area 11 nssa\n network 10.0.0.0 0.0.0.255 area 10"
    process = replay(profile, native)["routing"]["ospfv2-process"][0]
    expected = {"area-id": 10, "kind": "nssa", **{name: True for name in flag.split()}}
    assert process["ios-ospf-area"] == [expected, {"area-id": 11, "kind": "nssa"}]
    assert process["network-match"][0]["area"] == 10
    assert (
        replay(profile, native.replace("0.0.0.10", "10"))["routing"]["ospfv2-process"][0] == process
    )


@pytest.mark.parametrize("duration", [5, 90, 600, 86400])
def test_explicit_manager_seconds(duration):
    text = f"router ospf 12\n max-metric router-lsa on-startup {duration}"
    row = replay("iosxe_sdwan", text)["routing"]["ospfv2-process"][0]
    assert row == {"id": "12", "sdwan-max-metric-on-startup": duration}


@pytest.mark.parametrize("values", [(1, 1, 1), (50, 200, 5000), (10, 4800, 600000)])
def test_spf_in_milliseconds_preserves_area_scope(values):
    command = "timers throttle spf %d %d %d" % values
    text = f"router ospf RED\n {command}\n area 0\n  interface GigabitEthernet0/0/0/0\n   cost 3"
    row = replay("iosxr", text)["routing"]["ospfv2-process"][0]
    assert row["iosxr-spf-throttle"] == dict(
        zip(["start", "hold", "max-wait"], values, strict=True)
    )
    assert row["area"][0]["area-interface"][0]["cost"] == 3


def test_nexus_timers_do_not_manufacture_attachment():
    text = "interface ethernet 1/23\n ip ospf dead-interval 65535\n ip ospf hello-interval 1"
    base = replay("nxos", text)["interfaces"]["interface"][0]
    assert base["name"] == "Ethernet1/23"
    assert "ospfv2" not in base["config"]
    assert base["config"]["nxos-ospf-timers"] == {"hello-interval": 1, "dead-interval": 65535}
    full = text + "\n ip router ospf A area 0\nrouter ospf A\n router-id 192.0.2.1"
    assert replay("nxos", full)["interfaces"]["interface"][0]["config"]["ospfv2"] == {
        "process": "A",
        "area": 0,
    }
    assert not check_device("nxos", full).candidate.unresolved


def test_vyos_per_interface_merge_and_references():
    text = (
        "set protocols ospf interface eth1 hello-interval 5\n"
        "set protocols ospf interface eth2 cost 65535\n"
        "set protocols ospf interface eth1 dead-interval 20\n"
        "set protocols ospf interface eth1 passive disable\n"
    )
    assert [r.code for r in check_device("vyos", text).candidate.unresolved] == [
        "ospfv2-interface"
    ] * 2
    full = (
        text
        + "set interfaces ethernet eth1 address 192.0.2.1/30\nset interfaces ethernet eth2 address 198.51.100.1/30"
    )
    assert not check_device("vyos", full).candidate.unresolved
    row = replay("vyos", full)["routing"]["ospfv2-process"][0]
    assert row["vyos-ospf-interface"] == [
        {"name": "eth1", "hello-interval": 5, "dead-interval": 20},
        {"name": "eth2", "cost": 65535},
    ]
    delta = parse("vyos", "set protocols ospf interface eth1 dead-interval 25")
    assert merge(delta, parse("vyos", full)) == parse(
        "vyos", full.replace("dead-interval 20", "dead-interval 25")
    )


@pytest.mark.parametrize(
    ("profile", "text"),
    [
        ("ios", "router ospf 15\n area 0 nssa"),
        ("iosxe", "router ospf 15\n area 0.0.0.0 nssa"),
        ("ios", "router ospf 1\n area 1 nssa\n area 0.0.0.1 nssa no-summary"),
        ("ios", "router ospf 1\n area 1 nssa translate type7 always"),
        ("iosxe_sdwan", "router ospf 1\n area 1 nssa"),
        ("iosxe_sdwan", "router ospf 1\n max-metric router-lsa on-startup 4"),
        ("iosxe_sdwan", "router ospf 1\n max-metric router-lsa on-startup 86401"),
        ("iosxe_sdwan", "router ospf 1\n max-metric router-lsa on-startup"),
        (
            "iosxe_sdwan",
            "router ospf 1\n max-metric router-lsa on-startup 80\n max-metric router-lsa on-startup 180",
        ),
        ("iosxr", "router ospf A\n timers throttle spf 0 200 5000"),
        ("iosxr", "router ospf A\n timers throttle spf 50 200 199"),
        ("iosxr", "router ospf A\n timers throttle spf 50 0 5000"),
        ("iosxr", "router ospf A\n timers throttle spf 50 200 600001"),
        ("iosxr", "router ospf A\n area 0\n  timers throttle spf 50 200 5000"),
        ("nxos", "interface Ethernet1/23\n switchport\n ip ospf hello-interval 10"),
        ("nxos", "interface Ethernet1/23\n ip ospf dead-interval 0"),
        ("nxos", "interface Ethernet1/23\n ip ospf hello-interval 65536"),
        ("nxos", "interface Ethernet1/23\n ip ospf hello-interval 10\n ip ospf hello-interval 15"),
        ("vyos", "set protocols ospf interface eth1 cost -1"),
        ("vyos", "set protocols ospf interface eth1 cost 65536"),
        ("vyos", "set protocols ospf interface eth1 dead-interval 0"),
        (
            "vyos",
            "set protocols ospf interface eth1 hello-interval 1\nset protocols ospf interface eth1 hello-interval 5",
        ),
        ("vyos", "set protocols ospf interface default hello-interval 1"),
        ("vyos", "set protocols ospf interface Serial0 cost 5"),
    ],
)
def test_bad_or_unsupported_forms_are_rejected(profile, text):
    with pytest.raises(ConfigError):
        parse(profile, text)


@pytest.mark.parametrize(
    ("source", "other", "text"),
    [
        ("ios", "eos", "router ospf 1\n area 1 nssa"),
        ("iosxe_sdwan", "iosxe", "router ospf 1\n max-metric router-lsa on-startup 90"),
        ("iosxr", "nxos", "router ospf A\n timers throttle spf 50 200 5000"),
        ("nxos", "iosxe", "interface Ethernet1/23\n ip ospf hello-interval 10"),
        ("vyos", "iosxr", "set protocols ospf interface eth1 cost 10"),
    ],
)
def test_no_cross_platform_loss(source, other, text):
    with pytest.raises(ConfigError):
        translate(other, parse(source, text))


def test_no_false_nssa_negation():
    model = parse("ios", "router ospf 1\n area 1 nssa")
    model[ROOT]["routing"]["ospfv2-process"][0]["ios-ospf-area"][0]["no-summary"] = False
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize("profile", ["nxos", "vyos"])
@pytest.mark.parametrize("seconds", [1, 10, 11, 40])
def test_review_timers_without_conflating_semantics_and_syntax(profile, seconds):
    if profile == "nxos":
        text = (
            f"interface Ethernet1/23\n ip ospf hello-interval 10\n ip ospf dead-interval {seconds}"
        )
    else:
        text = f"set protocols ospf interface eth1 hello-interval 10\nset protocols ospf interface eth1 dead-interval {seconds}"
    result = check_device(profile, text).candidate
    assert result.round_trip
    assert ("ospfv2-dead-interval-not-greater-than-hello" in result.issues) == (seconds <= 10)


@pytest.mark.parametrize("kind", ["stub", "stub no-summary", "nssa", "nssa no-summary"])
@pytest.mark.parametrize("cost", [0, 20, 16777215])
def test_abr_cost_with_explicit_area_kind(kind, cost):
    text = f"router ospf 12\n area 10.0.0.10 {kind}\n area 10.0.0.10 default-cost {cost}"
    row = replay("iosxe", text)["routing"]["ospfv2-process"][0]["ios-ospf-area"][0]
    assert row["kind"] == kind.split()[0]
    assert row["default-cost"] == cost
    assert row["area-id"] == 167772170


@pytest.mark.parametrize(
    ("clause", "extras"),
    [
        ("", {}),
        (" advertise", {"advertise": True}),
        (" not-advertise", {"advertise": False}),
        (" cost 0", {"cost": 0}),
        (" cost 16777215", {"cost": 16777215}),
    ],
)
def test_managed_range_options_survive_without_defaulting(clause, extras):
    text = f"router ospf 12\n area 20 range 198.51.100.0 255.255.255.0{clause}"
    row = replay("iosxe_sdwan", text)["routing"]["ospfv2-process"][0]["sdwan-ospf-range"]
    assert row == [{"area-id": 20, "prefix": "198.51.100.0/24", **extras}]
    with pytest.raises(ConfigError):
        translate("iosxe", parse("iosxe_sdwan", text))


def test_nexus_area_filter_keys_and_references():
    text = "router ospf A\n area 10 filter-list route-map A_IN in\n area 0.0.0.10 filter-list route-map A_OUT out"
    rows = replay("nxos", text)["routing"]["ospfv2-process"][0]["nxos-ospf-area-filter"]
    assert rows == [
        {"area-id": 10, "direction": "in", "route-map": "A_IN"},
        {"area-id": 10, "direction": "out", "route-map": "A_OUT"},
    ]
    assert [r.code for r in check_device("nxos", text).candidate.unresolved] == [
        "ospfv2-route-map"
    ] * 2
    full = text + "\n!\nroute-map A_IN permit 10\n!\nroute-map A_OUT permit 10\n"
    assert check_device("nxos", full).candidate.passed
    with pytest.raises(ConfigError):
        translate("iosxr", parse("nxos", text))


def test_nexus_per_port_override_retains_process_default():
    text = "router ospf A\n passive-interface default\n!\ninterface Ethernet1/1\n ip router ospf A area 0\n no ip ospf passive-interface\ninterface Ethernet1/2\n ip ospf passive-interface"
    model = replay("nxos", text)
    assert model["routing"]["ospfv2-process"][0]["passive-default"] is True
    assert [row["config"]["nxos-ospf-passive"] for row in model["interfaces"]["interface"]] == [
        False,
        True,
    ]


@pytest.mark.parametrize(
    ("profile", "commands"),
    [
        ("iosxe", "area 10 default-cost 20"),
        ("iosxe", "area 0 stub"),
        ("iosxe", "area 10 nssa\n area 10 stub"),
        ("iosxe", "area 10 stub no-redistribution"),
        ("iosxe", "area 10 nssa\n area 10 default-cost 16777216"),
        ("iosxe_sdwan", "area 10 range 192.0.2.1 255.255.255.0"),
        ("iosxe_sdwan", "area 10 range 192.0.2.0 0.0.0.255"),
        ("iosxe_sdwan", "area 10 range 192.0.2.0 255.255.255.0 cost 16777216"),
        ("iosxe_sdwan", "area 10 range 192.0.2.0 255.255.255.0 advertise cost 10"),
        ("nxos", "area 0.0.0.10 filter-list prefix LAB-AREA in"),
        ("nxos", "passive-interface default\n no passive-interface ethernet 1/33"),
        ("nxos", "area 10 filter-list route-map A in\n area 0.0.0.10 filter-list route-map B in"),
    ],
)
def test_invalid_area_forms_and_unverified_nexus_spellings(profile, commands):
    with pytest.raises(ConfigError):
        parse(profile, "router ospf 10\n " + commands)
