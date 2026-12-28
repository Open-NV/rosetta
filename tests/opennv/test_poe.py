"""Offline port-power checks are independent of load tests and negotiation."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate
from opennv_rosetta.model import validate

PORTS = dict(
    ios="GigabitEthernet1/0/8", iosxe="GigabitEthernet1/0/12", nxos="Ethernet1/23", eos="Ethernet8"
)
FIXTURES = Path(__file__).parents[2] / "fixtures/hardware"
EXAMPLES = [
    (p, r)
    for p in PORTS
    for r in json.loads((FIXTURES / (p + ".json")).read_text())
    if r["feature"] == "PoE"
]
REVIEW = "poe-port-budget-and-device-review-required"


def native(platform, command):
    return f"interface {PORTS[platform]}\n {command}\n"


def power(candidate):
    return candidate[ROOT]["interfaces"]["interface"][0]["config"]["ethernet"]["poe"]


@pytest.mark.parametrize("platform,row", EXAMPLES, ids=[r["id"] for _, r in EXAMPLES])
def test_hardware_power_examples(platform, row):
    model = parse(platform, row["native"])
    assert power(model)
    assert parse(platform, translate(platform, model)) == model
    assert merge(model, model) == model
    result = check_device(platform, row["native"], readback=row["native"])
    assert result.candidate.round_trip and result.candidate.issues == (
        "ethernet-port-and-peer-review-required",
        REVIEW,
    )
    assert not result.passed_offline_checks
    with pytest.raises(ConfigError):
        translate("ios" if platform != "ios" else "iosxe", model)


@pytest.mark.parametrize("profile,upper", [("ios", 30000), ("iosxe", 60000), ("nxos", 60000)])
@pytest.mark.parametrize("mode", ["auto", "static"])
def test_maximums_are_milliwatts_on_selected_port_classes(profile, upper, mode):
    base = f"power inline {mode}"
    for command, expected in [(base, {"mode": mode})] + [
        (f"{base} max {v}", {"mode": mode, "maximum-mw": v}) for v in [4000, upper]
    ]:
        model = parse(profile, native(profile, command))
        assert power(model) == expected
        assert command in translate(profile, model)
    for v in [0, 3999, upper + 1, 90000, "+4000", "004000", "15.4", "60 watts"]:
        with pytest.raises(ConfigError):
            parse(profile, native(profile, f"{base} max {v}"))


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos"])
@pytest.mark.parametrize("action", ["log", "errdisable", "default-action"])
def test_policing_retains_explicit_action(profile, action):
    cmd = "power inline police" + ("" if action == "default-action" else " action " + action)
    text = native(profile, cmd)
    if action == "default-action" and profile == "nxos":
        with pytest.raises(ConfigError):
            parse(profile, text)
        return
    obj = parse(profile, text)
    assert power(obj) == {"policing": action}
    assert cmd in translate(profile, obj)
    assert ("nxos-poe-feature-missing" in check_device(profile, text).candidate.issues) == (
        profile == "nxos"
    )


@pytest.mark.parametrize("limit", ["class 0", "class 6", "0 watts", "60 watts", "1 watts"])
def test_eos_class_is_independent_of_watts(limit):
    command = "poe limit " + limit
    obj = parse("eos", native("eos", command))
    assert power(obj) == (
        {"class": int(limit[-1])} if limit.startswith("class") else {"watts": int(limit.split()[0])}
    )
    assert command in translate("eos", obj)


@pytest.mark.parametrize(
    "platform,command",
    [
        ("ios", "poe limit class 1"),
        ("iosxe", "power inline never max 4000"),
        ("ios", "power inline auto\n power inline static"),
        ("ios", "power inline police\n power inline police action log"),
        ("iosxe", "power inline police action shutdown"),
        ("eos", "power inline never"),
        ("eos", "poe limit class 7"),
        ("eos", "poe limit 61 watts"),
        ("eos", "poe limit 0.1 watts"),
        ("eos", "poe limit 01 watts"),
        ("eos", "poe limit 10 watts\n poe limit class 1"),
        ("eos", "poe disabled\n poe disabled"),
        ("nxos", "power inline static max 90000"),
    ],
)
def test_bad_or_duplicate_control_fails_closed(platform, command):
    with pytest.raises(ConfigError):
        parse(platform, native(platform, command))


@pytest.mark.parametrize(
    "port",
    [
        "Port-channel1",
        "Loopback0",
        "GigabitEthernet1/0/1.5",
        "HundredGigE1/0/1",
        "Vlan25",
        "Serial0/0/1",
    ],
)
def test_power_is_scoped_to_supported_physical_port_forms(port):
    with pytest.raises(ConfigError):
        parse("iosxe", f"interface {port}\n power inline auto\n")


@pytest.mark.parametrize(
    "bad",
    [
        {},
        {"mode": "never", "maximum-mw": 5000},
        {"maximum-mw": 20000},
        {"policing": "fake"},
        {"class": 0},
        {"mode": "auto", "maximum-mw": 30001},
    ],
)
def test_direct_model_requires_emittable_intent(bad):
    candidate = parse("ios", native("ios", "power inline auto"))
    power(candidate).clear()
    power(candidate).update(bad)
    with pytest.raises(ConfigError):
        validate(candidate)


def test_distinct_eos_ports_and_review_for_power_replacement():
    base = parse(
        "eos", "interface Ethernet7\n poe limit class 0\ninterface Ethernet8\n poe limit 0 watts\n"
    )
    assert power(base) == {"class": 0}
    assert parse("eos", translate("eos", base)) == base
    with pytest.raises(ConfigError):
        merge(parse("eos", native("eos", "poe disabled")), base)


def test_feature_only_still_needs_nexus_budget_review():
    assert REVIEW in check_device("nxos", "feature poe\n").candidate.issues


@pytest.mark.parametrize("profile", ["iosxe_sdwan", "iosxr", "vyos", "sonic"])
def test_no_assumption_about_other_platforms(profile):
    with pytest.raises(ConfigError):
        parse(profile, native("iosxe", "power inline static"))


@pytest.mark.parametrize("profile", list(PORTS))
@pytest.mark.parametrize("variant", ["static-reservation", "auto-policing", "unused-port"])
def test_access_ports_retain_snooping_relay_and_power_controls(profile, variant):
    """Reuse two source fixtures. Change only which access port receives the power policy."""
    access = (FIXTURES.parent / "devices/access" / f"{profile}.cfg").read_text()
    suffix = (
        {
            "static-reservation": "class-limit",
            "auto-policing": "zero-watt-limit",
            "unused-port": "disabled",
        }[variant]
        if profile == "eos"
        else variant
    )
    row = next(r for pl, r in EXAMPLES if pl == profile and r["id"] == f"{pl}-poe-{suffix}")
    commands = row["native"].split("interface ", 1)[1].splitlines()[1:]
    client = {
        "ios": "GigabitEthernet0/3",
        "iosxe": "GigabitEthernet1/0/3",
        "nxos": "Ethernet1/3",
        "eos": "Ethernet3",
    }[profile]
    header = f"interface {client}\n"
    assert access.count(header) == 1
    if profile == "nxos":
        access = "feature poe\n" + access
    source = access.replace(header, header + "\n".join(commands) + "\n")
    model = parse(profile, source)
    rendered = translate(profile, model)
    assert rendered.count(header) == 1
    assert parse(profile, rendered) == model
    assert merge(model, model) == model
    before = parse(profile, access)[ROOT]
    after = model[ROOT]
    for key in ("static-fdb", "dhcpv6", "l2-protection"):
        assert after[key] == before[key]
    applied = [
        (r["name"], r["config"]["ethernet"]["poe"])
        for r in after["interfaces"]["interface"]
        if "poe" in r["config"].get("ethernet", {})
    ]
    assert applied == [(client, power(parse(profile, row["native"])))]
    drift = check_device(profile, source, readback=access)
    assert drift.comparison == "different" and REVIEW in drift.candidate.issues
    assert REVIEW not in drift.readback.issues or profile == "nxos"


MANAGED_PORT = "GigabitEthernet0/1/0"
MANAGED = [
    case
    for case in json.loads((FIXTURES / "iosxe_sdwan.json").read_text())
    if case["feature"] == "PoE"
]


@pytest.mark.parametrize("row", MANAGED, ids=lambda r: r["id"])
def test_manager_power_rows_always_require_a_power_sourcing_port_and_budget(row):
    text = row["native"]
    model = parse("iosxe_sdwan", text)
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", model)) == model
    review = check_device("iosxe_sdwan", text, readback=text)
    assert review.comparison == "identical"
    assert REVIEW in review.candidate.issues
    assert not review.passed_offline_checks
    with pytest.raises(ConfigError):
        translate("iosxe", model)


@pytest.mark.parametrize("limit", [4000, 15400, 30000, 60000])
def test_managed_power_numeric_bounds_are_distinct_from_capability(limit):
    text = f"interface {MANAGED_PORT}\n power inline auto max {limit}\n"
    auto = f"interface {MANAGED_PORT}\n power inline auto\n"
    assert power(parse("iosxe_sdwan", text)) == {"mode": "auto", "maximum-mw": limit}
    assert check_device("iosxe_sdwan", text, readback=auto).comparison == "different"


@pytest.mark.parametrize(
    "option",
    [
        "static",
        "static max 15000",
        "never max 4000",
        "auto max 3999",
        "auto max 60001",
        "police",
        "police action log",
        "auto\n power inline never",
    ],
)
def test_managed_power_subset_rejects_unqualified_or_conflicting_options(option):
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", f"interface {MANAGED_PORT}\n power inline {option}\n")


@pytest.mark.parametrize(
    "port", ["GigabitEthernet0/1/0.20", "Loopback1", "Vlan20", "Port-channel1", "Tunnel1"]
)
def test_managed_power_on_virtual_ports_is_rejected(port):
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", f"interface {port}\n power inline auto\n")
