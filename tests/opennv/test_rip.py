"""RIP projection tests use the native statement parser without global wiring."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, parse, translate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.references import check_references
from opennv_rosetta.rip import Projection, render, validate

CASES = [
    (p.stem, item)
    for p in (Path(__file__).parents[2] / "fixtures/research").glob("*.json")
    for item in json.loads(p.read_text())
    # Match protocol tokens. "description" is also an Ethernet feature.
    if {"rip", "ripng"}.intersection(item["feature"].lower().split("-"))
]


def project(platform, source):
    view = Projection(platform)
    for statement in inspect(platform, source).statements:
        view.consume(statement)
    return view.data()


@pytest.mark.parametrize("platform,case", [pytest.param(p, c, id=c["id"]) for p, c in CASES])
def test_research_fixtures_parse_to_profile_scoped_data(platform, case):
    if case["id"] == "eos-rip-v2-interface":
        with pytest.raises(ConfigError):
            parse(platform, case["native"])
        return
    data = project(platform, case["native"])
    if platform in {"ios", "iosxe"} and "-rip-ip-split-horizon-" in case["id"]:
        # An interface setting alone must never start a routing process.
        assert data is None
        device = parse(platform, case["native"])
        rows = device[ROOT]["interfaces"]["interface"]
        assert rows and all("ios-ip-split-horizon" in port["config"] for port in rows)
        assert "router rip" not in translate(platform, device)
        return
    assert data and data["profile"] == platform
    assert render(platform, data).endswith("\n")
    with pytest.raises(ConfigError):
        render("iosxr" if platform != "iosxr" else "ios", data)


def test_ripv2_and_ripng_keep_distinct_process_and_interface_scopes():
    source = """router rip
 version 2
 network 192.0.2.0
 no auto-summary
ipv6 router rip LAB-V6
interface GigabitEthernet0/0/1
 ipv6 rip LAB-V6 enable
"""
    data = project("iosxe", source)
    assert [(p["family"], p["id"], p["syntax"]) for p in data["rip-process"]] == [
        ("ipv4", "default", "classic"),
        ("ipv6", "LAB-V6", "ripng"),
    ]
    out = render("iosxe", data)
    assert "ipv6 router rip LAB-V6" in out
    assert "ipv6 rip LAB-V6 enable" in out
    assert "network 192.0.2.0" in out


def test_classic_interface_version_is_typed_as_a_string_leaf():
    data = project(
        "iosxe",
        "router rip\n version 2\ninterface GigabitEthernet0/0/0\n ip rip send version 2\n",
    )
    (process,) = data["rip-process"]
    assert process["rip-interface"] == [{"name": "GigabitEthernet0/0/0", "send-version": "2"}]


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_classic_ripv2_interface_prefix_distribute_lists_roundtrip(platform):
    source = """router rip
 version 2
 network 192.0.2.0
 distribute-list prefix LAB-IN in GigabitEthernet0/0/0
 distribute-list prefix LAB-OUT out GigabitEthernet0/0/1
"""
    data = project(platform, source)
    (process,) = data["rip-process"]
    assert process["rip-interface"] == [
        {"name": "GigabitEthernet0/0/0", "distribute-list-in": "LAB-IN"},
        {"name": "GigabitEthernet0/0/1", "distribute-list-out": "LAB-OUT"},
    ]
    rendered = render(platform, data)
    assert "distribute-list prefix LAB-IN in GigabitEthernet0/0/0" in rendered
    assert "distribute-list prefix LAB-OUT out GigabitEthernet0/0/1" in rendered
    assert project(platform, rendered) == data


def test_classic_ripv2_accepts_spaced_interface_type_and_combined_directions():
    data = project(
        "ios",
        "router rip\n"
        " distribute-list prefix LAB-EDGE in GigabitEthernet 0/0/1\n"
        " distribute-list prefix LAB-EDGE out GigabitEthernet0/0/1\n",
    )
    (process,) = data["rip-process"]
    assert process["rip-interface"] == [
        {
            "name": "GigabitEthernet0/0/1",
            "distribute-list-in": "LAB-EDGE",
            "distribute-list-out": "LAB-EDGE",
        }
    ]
    assert project("ios", render("ios", data)) == data


def test_classic_ripv2_distribute_list_rejects_conflicting_duplicate_direction():
    view = Projection("iosxe")
    statements = inspect(
        "iosxe",
        "router rip\n"
        " distribute-list prefix FIRST in GigabitEthernet0/0/1\n"
        " distribute-list prefix SECOND in GigabitEthernet0/0/1\n",
    ).statements
    assert view.consume(statements[0])
    assert view.consume(statements[1])
    with pytest.raises(ConfigError):
        view.consume(statements[2])


@pytest.mark.parametrize(
    ("profile", "family", "syntax"),
    [("iosxe_sdwan", "ipv4", "managed"), ("ios", "ipv6", "ripng"), ("nxos", "ipv4", "nxos")],
)
def test_distribute_list_attachment_cannot_cross_profile_or_family(profile, family, syntax):
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": profile,
                "rip-process": [
                    {
                        "id": "default",
                        "family": family,
                        "vrf": "default",
                        "syntax": syntax,
                        "rip-interface": [
                            {"name": "GigabitEthernet0/0/1", "distribute-list-in": "LAB-IN"}
                        ],
                    }
                ],
            }
        )


def test_classic_distribute_list_requires_local_ipv4_prefix_list_reference():
    source = """ip prefix-list LAB-IN seq 10 permit 198.51.100.0/24
ip prefix-list LAB-OUT seq 10 permit 203.0.113.0/24
interface GigabitEthernet0/0/0
 ip address 192.0.2.1 255.255.255.0
"""
    candidate = parse("ios", source)
    candidate[ROOT]["rip"] = project(
        "ios",
        "router rip\n"
        " distribute-list prefix LAB-IN in GigabitEthernet0/0/0\n"
        " distribute-list prefix MISSING out GigabitEthernet0/0/0\n",
    )
    assert [issue.code for issue in check_references(candidate)] == ["rip-prefix-list"]
    candidate[ROOT]["rip"]["rip-process"][0]["rip-interface"][0]["distribute-list-out"] = "LAB-OUT"
    assert check_references(candidate) == ()

    candidate[ROOT]["rip"]["rip-process"][0]["rip-interface"][0]["name"] = "GigabitEthernet0/0/9"
    assert [issue.code for issue in check_references(candidate)] == ["rip-interface"]


def test_cedge_vrf_process_does_not_flatten_to_global_network_scope():
    source = """router rip
 version 2
 address-family ipv4 vrf 10
  network 198.51.100.0
  exit-address-family
"""
    data = project("iosxe_sdwan", source)
    (af,) = [p for p in data["rip-process"] if p["vrf"] == "10"]
    assert af["rip-network"] == [{"address": "198.51.100.0"}]
    out = render("iosxe_sdwan", data)
    assert "address-family ipv4 vrf 10\n  network 198.51.100.0\n exit-address-family" in out
    assert out.count("router rip") == 1


@pytest.mark.parametrize("vpn", ["0", "512", "65531", "00"])
def test_cedge_rejects_nonservice_or_noncanonical_vpn(vpn):
    source = f"router rip\n address-family ipv4 vrf {vpn}\n  network 198.51.100.0\n"
    with pytest.raises(ConfigError):
        project("iosxe_sdwan", source)


def test_nxos_ipv6_and_interface_attachment_keep_af():
    source = """feature rip
router rip LAB-V6
 address-family ipv6 unicast
  maximum-paths 8
interface Ethernet1/18
 ipv6 router rip LAB-V6
"""
    data = project("nxos", source)
    (process,) = data["rip-process"]
    assert process["family"] == "ipv6"
    assert process["maximum-paths"] == 8
    assert process["rip-interface"] == [{"name": "Ethernet1/18", "enabled": True}]


def test_nxos_tunnel_interface_is_not_interpreted_as_rip_without_rip_children():
    case = next(
        item
        for item in json.loads(
            (Path(__file__).parents[2] / "fixtures/research/nxos.json").read_text()
        )
        if item["id"] == "nxos-gre-tunnel-interface"
    )
    projection = Projection("nxos")
    for statement in inspect("nxos", case["native"]).statements:
        assert projection.consume(statement) is False


def test_iosxr_interface_send_receive_are_nested_without_commit():
    source = """router rip
 interface GigabitEthernet0/0/0/0
  receive version 2
  send version 2
"""
    data = project("iosxr", source)
    (process,) = data["rip-process"]
    assert process["rip-interface"] == [
        {
            "name": "GigabitEthernet0/0/0/0",
            "enabled": True,
            "receive-version": "2",
            "send-version": "2",
        }
    ]
    assert "commit" not in render("iosxr", data)


def test_vyos_set_paths_roundtrip_protocol_family_and_timers():
    source = """set protocols rip network '192.0.2.0/24'
set protocols rip interface 'eth1' send version '2'
set protocols rip interface 'eth1' receive version '2'
set protocols rip timers timeout '180'
set protocols rip timers garbage-collection '240'
"""
    data = project("vyos", source)
    out = render("vyos", data)
    assert "set protocols rip network '192.0.2.0/24'" in out
    assert "set protocols rip interface 'eth1' send version '2'" in out
    assert "set protocols rip timers timeout '180'" in out


def test_cidr_host_bits_and_ipv6_address_family_are_strict():
    eos = project("eos", "router rip\n network 192.0.2.7/24\n")
    assert eos["rip-process"][0]["rip-network"] == [{"address": "192.0.2.0/24"}]
    with pytest.raises(ConfigError):
        project("vyos", "set protocols ripng network '2001:db8::7/64'\n")


@pytest.mark.parametrize(
    ("command", "expected"),
    [("no shutdown", True), ("shutdown", False)],
)
def test_eos_rip_process_enable_state_is_explicit_and_roundtrips(command, expected):
    source = f"router rip\n {command}\n network 192.0.2.1/24\n"
    data = project("eos", source)
    (process,) = data["rip-process"]
    assert process["enabled"] is expected
    assert process["rip-network"] == [{"address": "192.0.2.0/24"}]
    rendered = render("eos", data)
    assert f"   {command}" in rendered
    assert project("eos", rendered) == data


def test_eos_rip_default_is_disabled_and_remains_implicit_when_omitted():
    data = project("eos", "router rip\n network 192.0.2.0/24\n")
    (process,) = data["rip-process"]
    assert "enabled" not in process  # EOS documents RIP as disabled by default.
    assert "shutdown" not in render("eos", data)


def test_eos_rip_timers_use_documented_seconds_and_roundtrip():
    source = "router rip\n no shutdown\n timers 60 90 150\n"
    data = project("eos", source)
    (process,) = data["rip-process"]
    assert process["enabled"] is True
    assert (process["update-interval"], process["expiration-time"], process["deletion-time"]) == (
        60,
        90,
        150,
    )
    assert project("eos", render("eos", data)) == data


def test_eos_rip_timer_boundaries_are_inclusive():
    data = project("eos", "router rip\n timers 5 2147483647 150\n")
    (process,) = data["rip-process"]
    assert process["update-interval"] == 5
    assert process["expiration-time"] == 2147483647


@pytest.mark.parametrize(
    "timers",
    ["4 90 150", "60 2147483648 150", "60 90 0", "00000000001 90 150", "60 90"],
)
def test_eos_rip_timer_invalid_values_and_arity_are_rejected(timers):
    view = Projection("eos")
    statements = inspect("eos", f"router rip\n timers {timers}\n").statements
    assert view.consume(statements[0])
    parts = timers.split()
    if len(parts) == 3 and all(part.isdecimal() and len(part) <= 10 for part in parts):
        with pytest.raises(ConfigError):
            view.consume(statements[1])
    else:
        assert view.consume(statements[1]) is False


def test_rip_timers_cannot_be_partially_represented_or_used_on_another_profile():
    process = {"id": "default", "family": "ipv4", "vrf": "default", "syntax": "eos"}
    for row in [
        {**process, "update-interval": 60},
        {**process, "update-interval": 60, "expiration-time": 90},
        {
            **process,
            "update-interval": 60,
            "expiration-time": 90,
            "deletion-time": 150,
            "enabled": "yes",
        },
    ]:
        with pytest.raises(ConfigError):
            validate({"profile": "eos", "rip-process": [row]})
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "ios",
                "rip-process": [
                    {
                        "id": "default",
                        "family": "ipv4",
                        "vrf": "default",
                        "syntax": "classic",
                        "enabled": False,
                    }
                ],
            }
        )


def test_rip_validation_rejects_lossy_or_malformed_combinations():
    base = {"id": "default", "family": "ipv4", "vrf": "default", "syntax": "eos"}
    bad_processes = [
        {**base, "id": "LAB-RIP"},
        {**base, "version": True},
        {**base, "enabled": "false"},
        {
            **base,
            "rip-interface": [{"name": "Ethernet1", "enabled": False}],
        },
        {
            **base,
            "rip-interface": [{"name": "Ethernet1", "passive": False}],
        },
        {
            **base,
            "rip-interface": [{"name": "Ethernet1", "send-version": 2}],
        },
    ]
    for row in bad_processes:
        with pytest.raises(ConfigError):
            validate({"profile": "eos", "rip-process": [row]})
    with pytest.raises(ConfigError):
        Projection([])
    with pytest.raises(ConfigError):
        validate({"profile": [], "rip-process": [base]})


def test_invalid_profile_family_ranges_duplicates_and_unknown_fields_rejected():
    base = {
        "profile": "ios",
        "rip-process": [{"id": "default", "family": "ipv4", "vrf": "default", "syntax": "classic"}],
    }
    with pytest.raises(ConfigError):
        validate({"profile": "iosxr", "rip-process": base["rip-process"]})
    for bad in [
        {**base, "rip-process": [{**base["rip-process"][0], "version": 3}]},
        {**base, "rip-process": [{**base["rip-process"][0], "unknown": True}]},
        {**base, "rip-process": [base["rip-process"][0], base["rip-process"][0]]},
    ]:
        with pytest.raises(ConfigError):
            validate(bad)


def test_cedge_render_keeps_per_family_and_global_summary_and_link_settings():
    source = """router rip
 version 2
 no auto-summary
 address-family ipv4 vrf 11
  network 198.51.100.0
  auto-summary
 exit-address-family
interface GigabitEthernet1
 ip rip receive version 2
 ip rip send version 2
"""
    model = parse("iosxe_sdwan", source)
    text = translate("iosxe_sdwan", model)
    assert parse("iosxe_sdwan", text) == model
    processes = {row["vrf"]: row for row in model[ROOT]["rip"]["rip-process"]}
    assert not processes["default"]["auto-summary"] and processes["11"]["auto-summary"]
    assert processes["default"]["rip-interface"] == [
        {"name": "GigabitEthernet1", "send-version": "2", "receive-version": "2"}
    ]
    assert "rip-interface" not in processes["11"]


@pytest.mark.parametrize("invalid", ["01", "0512", "00011", "9" * 5000])
def test_noncanonical_cedge_service_vpn_is_rejected_without_integer_overflow(invalid):
    with pytest.raises(ConfigError):
        parse(
            "iosxe_sdwan", f"router rip\n address-family ipv4 vrf {invalid}\n  network 192.0.2.0\n"
        )


def test_ripng_and_rip_timers_remain_independent_across_a_roundtrip():
    text = """set protocols rip timers timeout 195
set protocols rip timers garbage-collection 125
set protocols ripng timers timeout 205
set protocols ripng timers garbage-collection 135
"""
    model = parse("vyos", text)
    output = translate("vyos", model)
    assert parse("vyos", output) == model
    assert "set protocols ripng timers timeout '205'" in output
    assert "set protocols rip timers timeout '195'" in output


def test_eos_overlapping_partner_subnets_never_flatten_between_vrfs():
    model = parse(
        "eos",
        """router rip vrf BLUE
   no shutdown
   network 198.51.100.0/31
router rip vrf RED
   shutdown
   network 198.51.100.0/31
""",
    )
    rows = model[ROOT]["rip"]["rip-process"]
    assert {row["vrf"]: row["enabled"] for row in rows} == {"BLUE": True, "RED": False}
    assert parse("eos", translate("eos", model)) == model
    assert [issue.code for issue in check_references(model)] == ["rip-vrf", "rip-vrf"]
    for bad in ["vrf default", "vrf PARTNER BLUE", "vrf \\"]:
        with pytest.raises(ConfigError):
            parse("eos", f"router rip {bad}\n no shutdown\n")


def test_rip_distribute_only_does_not_invent_an_interface_declaration():
    source = "router rip\n distribute-list prefix FROM-PEER in GigabitEthernet1\n"
    rendered = translate("iosxe", parse("iosxe", source))
    assert "interface GigabitEthernet1" not in rendered
    assert rendered == source
