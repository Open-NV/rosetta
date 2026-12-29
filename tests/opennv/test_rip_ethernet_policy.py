"""Do not change the scope of RIP metrics or export policy during a round trip."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.references import check_references
from opennv_rosetta.rip import render as render_rip
from opennv_rosetta.rip import validate as validate_rip

ROOT_DIR = Path(__file__).resolve().parents[2]
PROFILES = ("ios", "iosxe")
BASE = "router rip\n version 2\n network 192.0.2.0\n"
PORT = "interface GigabitEthernet1\n"


def candidate(profile, scope):
    rows = json.loads((ROOT_DIR / "fixtures" / "research" / (profile + ".json")).read_text())
    return next(row["native"] for row in rows if row["id"] == profile + "-rip-" + scope)


def process(data):
    return data[ROOT]["rip"]["rip-process"][0]


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("mode", ["md5", "text", None])
def test_external_chain_names_remain_unresolved_and_do_not_supply_keys(profile, mode):
    native = candidate(profile, "partner-key-reference")
    if not mode:
        native = native.replace(" ip rip authentication mode md5\n", "")
    else:
        native = native.replace("mode md5", "mode " + mode)
    data = parse(profile, native)
    link = process(data)["rip-interface"][0]
    assert link.get("authentication-mode") == mode
    assert link["authentication-key-chain"] == "LAB-PARTNER"
    output = translate(profile, data)
    assert "key-string" not in output
    assert parse(profile, output) == data
    assert [i.code for i in check_references(data)] == ["rip-external-key-chain"]
    report = check_device(profile, native, readback=native)
    assert not report.passed_offline_checks
    assert report.candidate.issues == ("rip-authentication-review-required",)
    assert "LAB-PARTNER" not in str(report)


@pytest.mark.parametrize("profile", PROFILES)
def test_process_and_port_offset_lists_do_not_override_one_another(profile):
    native = candidate(profile, "ethernet-metrics")
    data = parse(profile, native)
    row = process(data)
    assert row["offset-out"] == {"metric": 1, "access-list": "0"}
    assert row["rip-interface"][0]["offset-in"] == {"metric": 2, "access-list": "LAB-REMOTE"}
    assert check_device(profile, native, readback=translate(profile, data)).passed_offline_checks
    different = native.replace("LAB-REMOTE in 2", "LAB-REMOTE in 3")
    assert check_device(profile, native, readback=different).comparison == "different"
    assert [
        x.code
        for x in check_references(
            parse(profile, native.replace("offset-list LAB-REMOTE", "offset-list LOST"))
        )
    ] == ["rip-offset-standard-acl"]
    other = native[native.index("interface ") :]
    extended = "ip access-list extended LAB-REMOTE\n 10 permit ip any any\n"
    assert [x.code for x in check_references(parse(profile, extended + other))] == [
        "rip-offset-standard-acl"
    ]


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("tail", ["", " on-passive", " route-map TEST"])
def test_origination_is_explicit_and_requires_export_review(profile, tail):
    text = BASE + " default-information originate" + tail + "\n"
    data = parse(profile, text)
    assert process(data)["default-originate"]["mode"] == (
        tail.strip().split(" ")[0] or "unconditional"
    )
    assert text.strip().splitlines()[-1] in translate(profile, data).splitlines()
    report = check_device(profile, text)
    assert report.candidate.issues == ("rip-default-export-review-required",)
    assert bool(report.candidate.unresolved) == bool("route-map" in tail)
    assert "default-originate" not in process(parse(profile, BASE))
    if "route-map" in tail:
        with_map = "route-map TEST permit 10\n" + text
        assert not check_references(parse(profile, with_map))


@pytest.mark.parametrize("delay", [8, 50])
@pytest.mark.parametrize(
    "timers,risky",
    [
        ("1 3 3 4", False),
        ("10 29 30 60", True),
        ("10 30 0 60", True),
        ("1 3 3 3", True),
        ("1 3 3 65535", False),
    ],
)
def test_timer_units_and_semantic_warning(delay, timers, risky):
    source = BASE + f" timers basic {timers}\n output-delay {delay}\n"
    model = parse("iosxe", source)
    row = process(model)
    assert row["output-delay"] == delay
    assert row["basic-timers"] == dict(
        zip(("update", "invalid", "holddown", "flush"), map(int, timers.split()), strict=True)
    )
    assert parse("iosxe", translate("iosxe", model)) == model
    assert ("rip-timer-review-required" in check_device("iosxe", source).candidate.issues) == risky


@pytest.mark.parametrize(
    "command",
    [
        "offset-list 100 in 1",
        "offset-list 00 out 1",
        "offset-list 2000 out 1",
        "offset-list STD in 17",
        "offset-list 1 in 1 Serial0",
        "offset-list 1 in 1\n offset-list 2 in 1",
        "output-delay 51",
        "output-delay 7",
        "output-delay -9",
        "timers basic 1 2 3",
        "timers basic 0 10 0 30",
        "timers basic 1 65536 30 60",
        "timers basic 1 2 3 4 5",
        "default-information originate on-passive route-map WRONG",
        "default-information originate\n default-information originate route-map OTHER",
    ],
)
def test_invalid_cisco_policy_rejected(command):
    with pytest.raises(ConfigError):
        parse("ios", BASE + " " + command + "\n")


@pytest.mark.parametrize(
    "command",
    [
        "mode unsupported",
        "key-chain NAME second",
        "key-string VALUE",
        "mode text\n ip rip authentication mode md5",
        "key-chain FIRST\n ip rip authentication key-chain SECOND",
    ],
)
def test_no_authentication_fallback_or_inline_values(command):
    with pytest.raises(ConfigError):
        parse("iosxe", PORT + " ip rip authentication " + command + "\n")


@pytest.mark.parametrize(
    "command",
    [
        "offset-list 0 in 1",
        "timers basic 30 180 180 240",
        "output-delay 30",
        "default-information originate",
    ],
)
def test_autonomous_policy_does_not_cross_into_managed_xe(command):
    source = BASE + " " + command + "\n"
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", source)
    model = parse("iosxe", source)
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", model)
    rip = model[ROOT]["rip"]
    rip["profile"] = "iosxe_sdwan"
    rip["rip-process"][0]["syntax"] = "managed"
    with pytest.raises(ConfigError):
        validate_rip(rip)
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize(
    "key,bad",
    [
        ("basic-timers", {"update": 1}),
        ("basic-timers", {"update": 30, "invalid": 180, "holddown": False, "flush": 240}),
        ("default-originate", {"mode": "route-map"}),
        ("default-originate", {"mode": "on-passive", "route-map": "UNEXPECTED"}),
        ("offset-in", {"access-list": "0", "metric": False}),
        ("output-delay", True),
    ],
)
def test_manual_model_cannot_omit_data_or_inject_fields(key, bad):
    original = parse("ios", BASE)
    data = deepcopy(original)
    process(data)[key] = bad
    with pytest.raises(ConfigError):
        validate_rip(data[ROOT]["rip"])
    with pytest.raises(ConfigError):
        translate("ios", data)


def test_c8000v_input_is_assembled_from_the_checked_fixture():
    native = (ROOT_DIR / "lab/c8000v/rip.cfg").read_text()
    assert native.endswith(candidate("iosxe", "ethernet-extranet"))
    assert check_device("iosxe", native).candidate.passed
    assert (
        "203.0.113.1/24"
        in parse("iosxe", native)[ROOT]["interfaces"]["interface"][0]["config"]["address"]
    )


@pytest.mark.parametrize(
    "source",
    [
        "set protocols rip network 2001:db8::/32\n",
        "set protocols ripng network 192.0.2.0/24\n",
    ],
)
def test_rip_does_not_accept_a_network_from_the_other_family(source):
    with pytest.raises(ConfigError):
        parse("vyos", source)


@pytest.mark.parametrize(
    "profile,line",
    [("eos", " network 192.0.2.0/24"), ("ios", " passive-interface GigabitEthernet1")],
)
def test_repeated_selectors_are_rejected_during_final_validation(profile, line):
    with pytest.raises(ConfigError):
        parse(profile, "router rip\n" + line + "\n" + line + "\n")


@pytest.mark.parametrize(
    "profile,native,field",
    [
        ("ios", BASE + " passive-interface GigabitEthernet1\n", "rip-passive-interface"),
        ("iosxe", BASE + " offset-list 1 in 1 GigabitEthernet1\n", "rip-interface"),
        ("iosxe_sdwan", BASE + " passive-interface GigabitEthernet1\n", "rip-passive-interface"),
        ("iosxe", "ipv6 router rip LAB\n" + PORT + " ipv6 rip LAB enable\n", "rip-interface"),
        (
            "iosxr",
            "router rip\n interface GigabitEthernet0/0/0/1\n  send version 2\n",
            "rip-interface",
        ),
        (
            "nxos",
            "router rip PARTNER\n address-family ipv4 unicast\ninterface Ethernet1/1\n ip router rip PARTNER\n",
            "rip-interface",
        ),
        (
            "nxos",
            "router rip PARTNER\n address-family ipv6 unicast\ninterface Ethernet1/1\n ipv6 router rip PARTNER\n",
            "rip-interface",
        ),
        ("vyos", "set protocols rip interface 'eth0'\n", "rip-interface"),
        ("vyos", "set protocols ripng interface 'eth0'\n", "rip-interface"),
    ],
)
@pytest.mark.parametrize(
    "name", ["Serial0/0", "s0/0", "Dialer1", "ATM0", "Frame-Relay0", "pppoe1", "PPP0"]
)
def test_rip_standalone_and_device_paths_enforce_the_same_media_scope(profile, native, field, name):
    model = parse(profile, native)
    data = model[ROOT]["rip"]
    standalone = render_rip(profile, data)
    assert parse(profile, standalone) == model
    process(model)[field][0]["name"] = name
    with pytest.raises(ConfigError, match="non-Ethernet"):
        validate_rip(data)
    with pytest.raises(ConfigError, match="non-Ethernet"):
        render_rip(profile, data)
    with pytest.raises(ConfigError):
        translate(profile, model)


@pytest.mark.parametrize("name", ["Serial 0/0", "ATM 0/1.9", "Frame-Relay 2/2", "Se 0/0"])
def test_rip_checks_normalized_port_names_before_rendering(name):
    model = parse("ios", BASE + " passive-interface GigabitEthernet1\n")
    process(model)["rip-passive-interface"][0]["name"] = name
    with pytest.raises(ConfigError, match="non-Ethernet"):
        render_rip("ios", model[ROOT]["rip"])
