"""Check meanings against source commands, independently expected leaves and actual readbacks."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from lab.eos.campaign.validate_report import validate_report
from opennv_rosetta import ROOT, ConfigError, parse, translate, validate
from opennv_rosetta.ethernet_pair import check_ethernet_pair
from opennv_rosetta.openconfig import INTERFACES, from_openconfig, to_openconfig
from opennv_rosetta.openconfig_lag import MEMBER
from opennv_rosetta.openconfig_switching import ETHERNET, SWITCHED

FIX = Path(__file__).resolve().parents[2] / "fixtures"
CEOS = FIX / "captures/eos/link/trial-4.json"
SONIC = FIX / "captures/sonic/campaigns/sonic-port-rates-7"
R100 = "openconfig-if-ethernet:SPEED_100MB"
R25G = "openconfig-if-ethernet:SPEED_25GB"
FIXED = {"port-speed": R100, "duplex-mode": "FULL", "auto-negotiate": False}
OFFER = {"port-speed": R100, "auto-negotiate": True}
GI = "GigabitEthernet0/1/7"
XR = "GigabitEthernet0/0/0/1"
PORT = {
    "ios": "GigabitEthernet0/1",
    "iosxe": "GigabitEthernet1/0/1",
    "iosxe_sdwan": GI,
    "eos": "Ethernet1",
    "nxos": "Ethernet1/2",
    "iosxr": XR,
    "vyos": "eth0",
    "sonic": "Ethernet0",
}


def cli(profile, *commands):
    if profile == "vyos":
        return "".join(f"set interfaces ethernet eth0 {cmd}\n" for cmd in commands)
    return f"interface {PORT[profile]}\n" + "".join(" " + cmd + "\n" for cmd in commands)


def port(**fields):
    return json.dumps({"PORT": {"Ethernet0": fields}})


def export(profile, raw):
    return to_openconfig(parse(profile, raw), platform=profile)


def first(data):
    return data[INTERFACES]["interface"][0][ETHERNET]["config"]


def migrate(source, target, raw):
    data = export(source, raw)
    snapshot = deepcopy(data)
    model = from_openconfig(data, platform=target, interface_map={PORT[source]: PORT[target]})
    assert data == snapshot
    rendered = translate(target, model)
    assert parse(target, rendered) == model
    assert first(export(target, rendered)) == first(data)
    return rendered


@pytest.mark.parametrize("profile", ["ios", "iosxe", "iosxe_sdwan", "vyos", "eos"])
@pytest.mark.parametrize("duplex", ["full", "half"])
def test_fixed_copper_links_in_both_directions(profile, duplex):
    src = cli("iosxe", "speed 100", "duplex " + duplex)
    expected = {**FIXED, "duplex-mode": duplex.upper()}
    assert first(export("iosxe", src)) == expected
    rendered = migrate("iosxe", profile, src)
    if profile == "eos":
        assert " speed 100" + duplex + "\n" in rendered
    elif profile == "iosxe_sdwan":
        assert " port-settings speed 100 duplex " + duplex + " autoneg disable\n" in rendered
    else:
        assert "speed 100" in rendered and "duplex " + duplex in rendered
    assert first(export("iosxe", migrate(profile, "iosxe", rendered))) == expected


@pytest.mark.parametrize("profile", ["ios", "iosxe", "iosxe_sdwan", "sonic"])
def test_single_offer_never_becomes_a_forced_rate(profile):
    raw = cli("ios", "speed auto 100")
    assert first(export("ios", raw)) == OFFER
    output = migrate("ios", profile, raw)
    if profile == "sonic":
        assert json.loads(output) == json.loads(port(autoneg="on", adv_speeds="100"))
    elif profile == "iosxe_sdwan":
        assert "port-settings speed auto-list 100 autoneg enable" in output
    else:
        assert "speed auto 100" in output
    assert "speed auto 100" in migrate(profile, "ios", output)


@pytest.mark.parametrize(
    "profile", ["ios", "iosxe", "iosxe_sdwan", "iosxr", "vyos", "sonic", "eos"]
)
def test_unconstrained_autonegotiation_does_not_pick_a_speed(profile):
    configured = migrate("iosxr", profile, cli("iosxr", "negotiation auto"))
    assert first(export(profile, configured)) == {"auto-negotiate": True}


@pytest.mark.parametrize("profile", ["ios", "iosxe", "eos", "vyos"])
def test_explicit_pause_off_uses_both_directions(profile):
    rendered = migrate(
        "eos", profile, cli("eos", "flowcontrol send off", "flowcontrol receive off")
    )
    if profile == "vyos":
        assert "disable-flow-control" in rendered
    else:
        assert "flowcontrol send off" in rendered and "flowcontrol receive off" in rendered
    assert first(export(profile, rendered)) == {"enable-flow-control": False}


def test_xr_copper_and_sonic_manual_rate_no_invented_duplex():
    fixed = cli("iosxr", "speed 100", "no negotiation auto")
    data = first(export("iosxr", fixed))
    assert data == {"auto-negotiate": False, "port-speed": R100}
    raw = migrate("iosxr", "sonic", fixed)
    assert json.loads(raw) == json.loads(port(autoneg="off", speed="100"))
    assert "no negotiation auto" in migrate("sonic", "iosxr", raw)
    with pytest.raises(ConfigError):
        parse("iosxr", "interface TenGigE0/0/0/0\n negotiation auto")


@pytest.mark.parametrize("enabled", [False, True])
def test_sonic_nexus_selects_configured_or_advertised_rate(enabled):
    source = (
        port(autoneg="on", adv_speeds="25000") if enabled else port(autoneg="off", speed="25000")
    )
    assert first(export("sonic", source)) == {"auto-negotiate": enabled, "port-speed": R25G}
    if not enabled:
        with pytest.raises(ConfigError):
            migrate("sonic", "nxos", source)
        with pytest.raises(ConfigError):
            export("nxos", cli("nxos", "no negotiate auto 25000"))
        return
    rendered = migrate("sonic", "nxos", source)
    assert rendered.splitlines()[1].strip() == "negotiate auto 25000"
    assert json.loads(migrate("nxos", "sonic", rendered)) == json.loads(source)


def test_saved_ceos_ports_match_their_independent_intent():
    outcomes = validate_report(CEOS)
    assert len(outcomes) == 4 and all(
        row[1] == "passed" and row[-1] == "roundtrip" for row in outcomes
    )
    rows = json.loads(CEOS.read_text())["cases"]
    expected = [
        FIXED,
        {**FIXED, "auto-negotiate": True},
        {"enable-flow-control": True},
        {"enable-flow-control": False},
    ]
    for row, fields in zip(rows, expected, strict=True):
        header, *cmds = row["readback"]
        native = "\n ".join([header, *cmds])
        data = export("eos", native)
        assert first(data) == fields
        assert from_openconfig(data, platform="eos") == parse("eos", native)


def test_sonic_storage_matches_every_input_and_round_trips_the_saved_rows():
    cases = json.loads((SONIC / "manifest.json").read_text())["cases"]
    assert len(cases) == 7
    originals = {
        r["id"]: json.loads(r["native"])
        for r in json.loads((FIX / "research/sonic.json").read_text())
        if r["id"].startswith("sonic-port-rates-")
    }
    assert set(originals) == {c["case_id"] for c in cases}
    for row in cases:
        name = row["case_id"]
        entry = json.loads((SONIC / (name + ".json")).read_text())
        readback = entry["sanitized_readback_config"]
        assert row["status"] == "passed" and readback == entry["expected_config"] == originals[name]
        model = parse("sonic", json.dumps(readback))
        assert json.loads(translate("sonic", model)) == readback
        if name.endswith(("fixed-25g", "single-25g")):
            assert (
                from_openconfig(to_openconfig(model, platform="sonic"), platform="sonic") == model
            )
        else:
            with pytest.raises(ConfigError):
                to_openconfig(model, platform="sonic")


@pytest.mark.parametrize(
    "p, commands",
    [
        ("ios", ["speed 100"]),
        ("ios", ["duplex full"]),
        ("ios", ["speed 1000", "duplex full"]),
        ("iosxe", ["port-settings speed 1000 duplex full autoneg enable"]),
        ("iosxe_sdwan", ["port-settings speed 100"]),
        ("iosxe_sdwan", ["port-settings speed auto-list 10 100 autoneg enable"]),
        ("iosxr", ["speed 100", "negotiation auto"]),
        ("vyos", ["speed 100", "duplex auto"]),
        ("eos", ["speed auto 100g-4"]),
        ("eos", ["speed 1000full"]),
        ("eos", ["speed 100full", "link-debounce time 100"]),
        ("eos", ["flowcontrol send off"]),
        ("ios", ["flowcontrol send off", "flowcontrol receive on"]),
        ("ios", ["flowcontrol send desired", "flowcontrol receive desired"]),
        ("nxos", ["flowcontrol receive off"]),
    ],
)
def test_unsafe_or_lossy_native_projection_fails(p, commands):
    model = parse(p, cli(p, *commands))
    with pytest.raises(ConfigError):
        to_openconfig(model, platform=p)


@pytest.mark.parametrize(
    "fields",
    [
        {"port-speed": R100},
        {"duplex-mode": "FULL"},
        {"auto-negotiate": 1},
        {"auto-negotiate": True, "port-speed": "openconfig-if-ethernet:SPEED_UNKNOWN"},
        {"auto-negotiate": True, "port-speed": "SPEED_100MB"},
        {"auto-negotiate": False, "mac-address": "02:00:00:00:00:01"},
    ],
)
def test_missing_or_unsupported_openconfig_values_fail(fields):
    data = export("ios", cli("ios", "speed 100", "duplex full"))
    first(data).clear()
    first(data).update(fields)
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="ios")


def test_profile_and_target_cannot_be_guessed_or_lose_settings():
    model = parse("ios", cli("ios", "speed 100", "duplex full"))
    for p in (None, "iosxe", "sonic"):
        with pytest.raises(ConfigError):
            to_openconfig(model, platform=p)
    data = to_openconfig(model, platform="ios")
    for p in (None, "iosxr", "sonic", "nxos"):
        with pytest.raises(ConfigError):
            from_openconfig(
                data, platform=p, interface_map={PORT["ios"]: PORT[p] if p else PORT["ios"]}
            )
    for p in ("ios", "iosxe", "iosxe_sdwan", "vyos"):
        with pytest.raises(ConfigError):
            migrate("eos", p, cli("eos", "speed auto 100full"))


def test_port_settings_on_trunk_routed_parent_and_member_do_not_erase_neighbors():
    trunk = cli(
        "iosxe",
        "speed 100",
        "duplex full",
        "switchport",
        "switchport mode trunk",
        "switchport trunk allowed vlan 10,20",
    )
    data = export("iosxe", trunk)
    assert first(data) == FIXED and SWITCHED in data[INTERFACES]["interface"][0][ETHERNET]
    assert from_openconfig(data, platform="iosxe") == parse("iosxe", trunk)
    parent = (
        cli("iosxe", "speed 100", "duplex full")
        + "!\ninterface "
        + PORT["iosxe"]
        + ".17\n encapsulation dot1Q 410\n ip address 192.0.2.1 255.255.255.252\n"
    )
    data = export("iosxe", parent)
    assert first(data) == FIXED
    assert from_openconfig(data, platform="iosxe") == parse("iosxe", parent)
    bundle = json.loads((FIX / "openconfig-lag-sources.json").read_text())[0]["native"]
    bundle = bundle.replace(" channel-group", " speed 100full\n channel-group")
    data = export("eos", bundle)
    members = [p[ETHERNET]["config"] for p in data[INTERFACES]["interface"] if ETHERNET in p]
    assert len(members) == 2 and all(m == {**FIXED, MEMBER: "Port-Channel10"} for m in members)
    assert from_openconfig(data, platform="eos") == parse("eos", bundle)


@pytest.mark.parametrize(
    "profile, settings",
    [
        ("ios", ["speed auto 10 10"]),
        ("iosxe", ["speed 100", "speed auto 100"]),
        ("ios", ["speed auto", "speed auto 10"]),
        ("ios", ["speed auto 0"]),
        ("ios", ["speed auto 1000", "duplex half"]),
        ("iosxe", ["port-settings speed auto-list 100 autoneg disable"]),
        ("iosxe_sdwan", ["port-settings speed auto-list 100", "port-settings speed 100"]),
        ("iosxe_sdwan", ["port-settings speed auto-list 100", "port-settings autoneg disable"]),
        ("iosxe_sdwan", ["port-settings speed auto-list 100 1000 10000"]),
        ("iosxe_sdwan", ["port-settings speed auto-list 10 10"]),
        ("iosxe_sdwan", ["speed auto 10 100"]),
    ],
)
def test_invalid_or_conflicting_rates_are_rejected(profile, settings):
    with pytest.raises(ConfigError):
        parse(profile, cli(profile, *settings))


def test_malformed_typed_rates_do_not_become_valid_lists():
    m = parse("ios", cli("ios", "speed auto 100"))
    for values in ([], [10, 10], [10000], [True], ["10"]):
        m[ROOT]["interfaces"]["interface"][0]["config"]["ethernet"]["advertised-speeds-mbps"] = (
            values
        )
        with pytest.raises(ConfigError):
            validate(m)


def test_partner_rate_intersection_uses_active_offers_not_fallback():
    left = port(autoneg="on", speed="100000", adv_speeds="10000,25000")
    ok = check_ethernet_pair("sonic", left, "nxos", cli("nxos", "negotiate auto 25000"))
    assert ok.passed_pair_checks and "advertised-speeds" in ok.compared
    assert "negotiated-rate-unverified" in ok.reviews
    right = port(autoneg="on", speed="100000", adv_speeds="100000")
    mismatch = check_ethernet_pair("sonic", left, "sonic", right)
    assert mismatch.issues == ("no-common-advertised-speed",) and not mismatch.passed_pair_checks
    for fields in (
        dict(autoneg="on", adv_speeds="all"),
        dict(autoneg="on"),
        dict(adv_speeds="10000"),
    ):
        report = check_ethernet_pair("sonic", left, "sonic", port(speed="100000", **fields))
        assert not report.passed_pair_checks and "advertised-speeds-unknown" in report.reviews
    off = port(autoneg="off", speed="25000", adv_speeds="10000")
    assert check_ethernet_pair(
        "sonic", off, "sonic", port(autoneg="off", speed="25000")
    ).passed_pair_checks
    offers = cli("iosxe_sdwan", "port-settings speed auto-list 10 100 autoneg enable")
    report = check_ethernet_pair("iosxe_sdwan", offers, "ios", cli("ios", "speed auto 100 1000"))
    assert report.passed_pair_checks


def test_fixed_and_advertised_readbacks_are_not_interchangeable():
    base = FIX.parent / "examples"
    trial = json.loads(CEOS.read_text())["cases"]
    for stage, profile, expected in (
        ("iosxe-fixed", "iosxe", FIXED),
        ("eos-fixed", "eos", FIXED),
        ("eos-advertised", "eos", {**FIXED, "auto-negotiate": True}),
    ):
        source = (base / (stage + "-port.cfg")).read_text()
        data = json.loads((base / (stage + "-port.json")).read_text())
        assert export(profile, source) == data
        assert first(data) == expected
        if profile == "eos":
            lines = [s.strip() for s in source.splitlines() if s != "!"]
            assert lines == trial[int(expected["auto-negotiate"])]["readback"]
    fixed = (base / "eos-fixed-port.cfg").read_text()
    offered = (base / "eos-advertised-port.cfg").read_text()
    assert migrate("iosxe", "eos", (base / "iosxe-fixed-port.cfg").read_text()) == fixed
    mismatch = check_ethernet_pair("eos", fixed, "eos", offered)
    assert not mismatch.passed_pair_checks
    assert "autonegotiation-mismatch" in mismatch.issues


@pytest.mark.parametrize(
    "speed,identity",
    [
        (10, "10MB"),
        (100, "100MB"),
        (1000, "1GB"),
        (2500, "2500MB"),
        (5000, "5GB"),
        (10000, "10GB"),
        (25000, "25GB"),
        (40000, "40GB"),
        (50000, "50GB"),
        (100000, "100GB"),
    ],
)
@pytest.mark.parametrize("advertised", [True, False])
def test_all_bundled_speed_identities_preserve_mode(speed, identity, advertised):
    fields = (
        {"autoneg": "on", "adv_speeds": str(speed)}
        if advertised
        else {"autoneg": "off", "speed": str(speed)}
    )
    raw = port(**fields)
    assert first(export("sonic", raw)) == {
        "auto-negotiate": advertised,
        "port-speed": "openconfig-if-ethernet:SPEED_" + identity,
    }
    assert json.loads(migrate("sonic", "sonic", raw)) == json.loads(raw)


@pytest.mark.parametrize(
    "raw",
    [
        "speed forced 1000full",
        "speed forced 1000half",
        "speed auto 1gfull",
        "speed auto 2.5gfull",
        "speed auto 5gfull",
        "speed auto 10gfull",
        "speed auto 25g",
        "speed forced 25gfull",
        "speed auto 50gfull",
        "speed forced 50gfull",
        "speed forced 100gfull",
    ],
)
def test_explicit_eos_speed_modes_retain_rate_and_duplex(raw):
    native = cli("eos", raw)
    assert raw in migrate("eos", "eos", native)


def test_no_unknown_sonic_rates_and_no_hidden_port_fields():
    for raw in (
        port(autoneg="on", adv_speeds="400000"),
        port(autoneg="off", speed="1600000"),
        port(speed="1000"),
        port(autoneg="on", speed="100000"),
        port(autoneg="off", speed="100000", fec="rs"),
    ):
        model = parse("sonic", raw)
        with pytest.raises(ConfigError):
            to_openconfig(model, platform="sonic")


def test_renaming_two_ports_swaps_their_settings_exactly_once():
    raw = cli("eos", "speed 100full") + "!\ninterface Ethernet2\n speed auto 100full\n"
    data = export("eos", raw)
    model = from_openconfig(
        data, platform="eos", interface_map={"Ethernet1": "Ethernet2", "Ethernet2": "Ethernet1"}
    )
    rows = {
        row["name"]: row["config"]["ethernet"] for row in model[ROOT]["interfaces"]["interface"]
    }
    assert "autonegotiation" not in rows["Ethernet2"]
    assert rows["Ethernet1"]["autonegotiation"] is True


@pytest.mark.parametrize("profile", sorted(PORT))
def test_every_convertible_saved_link_case_can_be_rebuilt_on_its_source(profile):
    cases = json.loads((FIX / "hardware" / (profile + ".json")).read_text())
    for case in cases:
        if case["feature"] not in {"Port speed and duplex", "Ethernet pause"}:
            continue
        model = parse(profile, case["native"])
        try:
            data = to_openconfig(model, platform=profile)
        except ConfigError:
            # Some cases deliberately require richer native fields. Separate
            # tests pin the supported and rejected forms independently.
            continue
        target = from_openconfig(data, platform=profile)
        assert export(profile, translate(profile, target)) == data, case["id"]
