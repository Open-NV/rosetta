"""Typed validation and render tests for selected SPAN/ERSPAN forms."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta.mirroring import PROFILES, Projection, render, validate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect

ROOT = Path(__file__).parents[2]
CASES = {
    "ios-lab-hardware-span-session": "ios",
    "iosxe-span-local": "iosxe",
    "iosxe-erspan-source": "iosxe",
    "nxos-span-local-rx": "nxos",
    "nxos-erspan-source-session": "nxos",
    "nxos-span-vlan-source": "nxos",
    "eos-span-filtered-local-mirror": "eos",
    "eos-mirror-to-cpu": "eos",
    "vyos-phase3-span-ingress-mirror": "vyos",
    "vyos-phase3-span-egress-mirror": "vyos",
}


def _fixture(case_id):
    profile = CASES[case_id]
    for group in ("research", "hardware"):
        path = ROOT / "fixtures" / group / f"{profile}.json"
        if path.exists():
            rows = json.loads(path.read_text(encoding="utf-8"))
            for row in rows:
                if row.get("id") == case_id:
                    return profile, row["native"]
    raise AssertionError(f"Fixture not found: {case_id}")


def _project(profile, native, platform=None):
    projection = Projection(profile, platform=platform)
    for statement in inspect(profile, native).statements:
        projection.consume(statement)
    return projection.data()


def test_supported_profiles_are_explicit():
    assert PROFILES == {"ios", "iosxe", "nxos", "eos", "vyos"}


@pytest.mark.parametrize("case_id", CASES)
def test_existing_cases_parse_and_render_without_typed_loss(case_id):
    profile, native = _fixture(case_id)
    data = _project(profile, native)
    assert data is not None
    validate(data)
    reparsed = _project(profile, render(profile, data))
    assert reparsed == data


def test_iosxe_erspan_has_per_session_origin_and_destination():
    profile, native = _fixture("iosxe-erspan-source")
    data = _project(profile, native)
    session = data["mirror-session"][0]
    assert session["destination"] == {
        "kind": "erspan",
        "erspan-id": 11,
        "address": "192.0.2.50",
        "origin": "192.0.2.51",
    }


@pytest.mark.parametrize("platform", ["sm-x-16g4m2x", "sm-x-40g8m2x"])
@pytest.mark.parametrize("encapsulation", ["replicate", "dot1q"])
def test_iosxe_smx_local_destination_encapsulation_round_trips(platform, encapsulation):
    native = (
        "monitor session 1 source interface GigabitEthernet1/0/1 both\n"
        f"monitor session 1 destination interface GigabitEthernet1/0/2 encapsulation {encapsulation}\n"
    )
    data = _project("iosxe", native, platform=platform)
    assert data["platform"] == platform
    assert data["mirror-session"][0]["destination"] == {
        "kind": "interface",
        "interface": "GigabitEthernet1/0/2",
        "encapsulation": encapsulation,
    }
    assert _project("iosxe", render("iosxe", data), platform=platform) == data


def test_iosxe_smx_omitted_destination_encapsulation_stays_omitted():
    native = (
        "monitor session 1 source interface GigabitEthernet1/0/1 rx\n"
        "monitor session 1 destination interface GigabitEthernet1/0/2\n"
    )
    data = _project("iosxe", native, platform="sm-x-16g4m2x")
    assert "encapsulation" not in data["mirror-session"][0]["destination"]
    assert _project("iosxe", render("iosxe", data), platform="sm-x-16g4m2x") == data


def test_iosxe_smx_source_session_limit_is_eight():
    native = "".join(
        f"monitor session {session} source interface GigabitEthernet1/0/{session} rx\n"
        f"monitor session {session} destination interface GigabitEthernet1/0/24 encapsulation replicate\n"
        for session in range(1, 10)
    )
    with pytest.raises(ConfigError):
        _project("iosxe", native, platform="sm-x-16g4m2x")


def test_iosxe_smx_eight_sessions_are_allowed_and_multiple_sources_share_one_session():
    native = (
        "monitor session 1 source interface GigabitEthernet1/0/1 rx\n"
        "monitor session 1 source interface GigabitEthernet1/0/3 tx\n"
        "monitor session 1 destination interface GigabitEthernet1/0/2 encapsulation replicate\n"
        + "".join(
            f"monitor session {session} source interface GigabitEthernet1/0/{session + 3} both\n"
            f"monitor session {session} destination interface GigabitEthernet1/0/24 encapsulation replicate\n"
            for session in range(2, 9)
        )
    )
    data = _project("iosxe", native, platform="sm-x-40g8m2x")
    assert len(data["mirror-session"]) == 8
    assert [source["direction"] for source in data["mirror-session"][0]["mirror-source"]] == [
        "rx",
        "tx",
    ]
    assert _project("iosxe", render("iosxe", data), platform="sm-x-40g8m2x") == data


@pytest.mark.parametrize(
    "profile,platform,native",
    [
        (
            "iosxe",
            None,
            "monitor session 1 source interface GigabitEthernet1/0/1 rx\n"
            "monitor session 1 destination interface GigabitEthernet1/0/2 encapsulation replicate\n",
        ),
        (
            "ios",
            None,
            "monitor session 1 source interface GigabitEthernet1/0/1 rx\n"
            "monitor session 1 destination interface GigabitEthernet1/0/2 encapsulation replicate\n",
        ),
        (
            "iosxe",
            "sm-x-16g4m2x",
            "monitor session 1 source interface GigabitEthernet1/0/1 rx\n"
            "monitor session 1 destination interface GigabitEthernet1/0/2 encapsulation dot1q vlan 10\n",
        ),
        (
            "iosxe",
            "sm-x-16g4m2x",
            "monitor session 1 source interface GigabitEthernet1/0/1 rx\n"
            "monitor session 1 destination interface GigabitEthernet1/0/2 ingress dot1q vlan 10\n",
        ),
    ],
)
def test_smx_destination_encapsulation_is_profile_and_scope_limited(profile, platform, native):
    with pytest.raises(ConfigError):
        _project(profile, native, platform=platform)


@pytest.mark.parametrize(
    "platform",
    ["sm-x-16g4m2x", "sm-x-40g8m2x"],
)
def test_smx_hardware_context_cannot_be_used_with_classic_ios(platform):
    with pytest.raises(ConfigError):
        Projection("ios", platform=platform)


@pytest.mark.parametrize("platform", [[], {}, True])
def test_smx_hardware_context_rejects_malformed_platform_type(platform):
    with pytest.raises(ConfigError):
        Projection("iosxe", platform=platform)


@pytest.mark.parametrize("platform", ["sm-x-16g4m2x", "sm-x-40g8m2x"])
def test_smx_platform_context_without_mirror_config_returns_no_projection(platform):
    assert Projection("iosxe", platform=platform).data() is None


@pytest.mark.parametrize("encapsulation", [[], {}, True, "replicate-extra"])
def test_smx_typed_destination_rejects_malformed_encapsulation_values(encapsulation):
    data = {
        "profile": "iosxe",
        "platform": "sm-x-16g4m2x",
        "mirror-session": [
            {
                "id": 1,
                "kind": "local",
                "mirror-source": [
                    {
                        "sequence": 1,
                        "kind": "interface",
                        "interface": "GigabitEthernet1/0/1",
                        "direction": "rx",
                    }
                ],
                "destination": {
                    "kind": "interface",
                    "interface": "GigabitEthernet1/0/2",
                    "encapsulation": encapsulation,
                },
            }
        ],
    }
    with pytest.raises(ConfigError):
        validate(data)


def test_smx_native_projection_does_not_accept_managed_cedge_profile():
    with pytest.raises(ConfigError):
        Projection("iosxe_sdwan", platform="sm-x-16g4m2x")


def test_smx_module_context_does_not_infer_erspan_support():
    native = (
        "monitor session 1 type erspan-source\n"
        " source interface GigabitEthernet1/0/1 rx\n"
        " destination\n"
        "  erspan-id 1\n"
        "  ip address 192.0.2.2\n"
        "  origin ip address 192.0.2.1\n"
    )
    with pytest.raises(ConfigError):
        _project("iosxe", native, platform="sm-x-16g4m2x")


def test_nxos_erspan_keeps_global_origin_and_default_shutdown():
    profile, native = _fixture("nxos-erspan-source-session")
    data = _project(profile, native)
    assert data["erspan-origin"] == "192.0.2.41"
    session = data["mirror-session"][0]
    assert session["shutdown"] is True
    assert session["destination"] == {"kind": "erspan", "address": "192.0.2.40"}


def test_nxos_implicit_session_shutdown_is_not_rendered_as_explicit():
    data = _project(
        "nxos",
        "monitor session 3\n source interface ethernet 1/10 rx\n destination interface ethernet 1/20\n",
    )
    assert "shutdown" not in data["mirror-session"][0]
    assert _project("nxos", render("nxos", data)) == data


@pytest.mark.parametrize(
    "profile,native",
    [
        (
            "ios",
            "monitor session 12 source vlan 120 rx\n"
            "monitor session 12 destination interface GigabitEthernet1/0/24\n",
        ),
        (
            "eos",
            "monitor session LAB-GRE source ethernet 3 rx\n"
            "monitor session LAB-GRE destination tunnel mode gre source 192.0.2.10 destination 192.0.2.20\n",
        ),
        (
            "eos",
            "monitor session LAB-DEFAULT source ethernet 3\n"
            "monitor session LAB-DEFAULT destination ethernet 4\n",
        ),
    ],
)
def test_documented_source_variants_round_trip(profile, native):
    data = _project(profile, native)
    assert data is not None
    assert _project(profile, render(profile, data)) == data


def test_ios_source_and_destination_are_same_session():
    profile, native = _fixture("ios-lab-hardware-span-session")
    data = _project(profile, native)
    assert data["mirror-session"][0]["id"] == 2
    assert data["mirror-session"][0]["mirror-source"][0]["interface"] == "GigabitEthernet1/0/1"


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", "monitor session 1 destination interface GigabitEthernet1/0/2\n"),
        ("ios", "monitor session 1 source interface GigabitEthernet1/0/1 rx\n"),
        ("ios", "monitor session 67 source interface GigabitEthernet1/0/1 rx\n"),
        (
            "nxos",
            "monitor session 49\n source interface ethernet 1/10 rx\n destination interface ethernet 1/20\n",
        ),
        (
            "iosxe",
            "monitor session 1 source interface GigabitEthernet1/0/1 rx\nmonitor session 1 source vlan 10 rx\nmonitor session 1 destination interface GigabitEthernet1/0/24\n",
        ),
        (
            "iosxe",
            "monitor session 1 type erspan-source\n source interface GigabitEthernet1/0/1 rx\n destination\n",
        ),
        (
            "iosxe",
            "monitor session 1 type erspan-source\n source interface GigabitEthernet1/0/1 rx\n destination\n  erspan-id 1\n  ip address 2001:db8::2\n  origin ip address 192.0.2.3\n",
        ),
        (
            "iosxe",
            "monitor session 1 type erspan-source\n source interface GigabitEthernet1/0/1 rx\n destination\n  erspan-id 1024\n  ip address 192.0.2.2\n  origin ip address 192.0.2.3\n",
        ),
        (
            "nxos",
            "monitor session 2 type erspan-source shut\n source interface ethernet 1/10 rx\n erspan-id 2\n destination ip 192.0.2.2\n",
        ),
        (
            "nxos",
            "monitor erspan origin ip-address 192.0.2.1 global\nmonitor session 2\n source interface ethernet 1/10 rx\n destination interface ethernet 1/10\n",
        ),
        (
            "eos",
            "monitor session M source ethernet 1 rx\nmonitor session M source ethernet 1 rx\nmonitor session M destination ethernet 2\n",
        ),
        ("eos", "monitor session M destination ethernet 2\n"),
        (
            "eos",
            "monitor session M source ethernet 1 rx\nmonitor session M destination ethernet 1\n",
        ),
        ("eos", "monitor session M source ethernet 1 rx ip access-group BAD NAME\n"),
    ],
)
def test_incomplete_or_ambiguous_native_sessions_fail(profile, native):
    with pytest.raises(ConfigError):
        _project(profile, native)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "vyos", "mirror-session": []},
        {
            "profile": "ios",
            "mirror-session": [
                {
                    "id": 1,
                    "kind": "erspan-source",
                    "mirror-source": [],
                    "destination": {"kind": "interface", "interface": "GigabitEthernet1/0/1"},
                }
            ],
        },
        {
            "profile": "nxos",
            "erspan-origin": "192.0.2.1",
            "mirror-session": [
                {
                    "id": 1,
                    "kind": "erspan-source",
                    "mirror-source": [
                        {"kind": "interface", "interface": "Ethernet1/1", "direction": []}
                    ],
                    "erspan-id": 1,
                    "destination": {"kind": "erspan", "address": "192.0.2.2"},
                }
            ],
        },
        {
            "profile": "nxos",
            "mirror-session": [
                {
                    "id": 1,
                    "kind": "local",
                    "mirror-source": [
                        {"kind": "interface", "interface": "Ethernet1/1", "direction": "rx"}
                    ],
                    "destination": {"kind": "cpu", "interface": "bad"},
                }
            ],
        },
        {
            "profile": "eos",
            "mirror-session": [
                {
                    "id": "M",
                    "kind": "local",
                    "mirror-source": [
                        {
                            "kind": "interface",
                            "interface": "Ethernet1",
                            "direction": "rx",
                            "access-list": [],
                        }
                    ],
                    "destination": {"kind": "cpu"},
                }
            ],
        },
        {
            "profile": "iosxe",
            "mirror-session": [
                {
                    "id": 1,
                    "kind": "local",
                    "mirror-source": [{"kind": "vlan", "vlan": 10, "direction": "rx"}],
                    "destination": {"kind": "cpu"},
                }
            ],
        },
        {
            "profile": "iosxe",
            "mirror-session": [
                {
                    "id": 1,
                    "kind": "local",
                    "mirror-source": [
                        {
                            "kind": "interface",
                            "interface": "GigabitEthernet1/0/1",
                            "direction": "rx",
                        }
                    ],
                    "destination": {
                        "kind": "interface",
                        "interface": "GigabitEthernet1/0/2",
                        "encapsulation": "replicate",
                    },
                }
            ],
        },
    ],
)
def test_invalid_typed_mirroring_data_fails_closed(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_unrelated_configuration_is_not_consumed():
    assert _project("nxos", "hostname LAB\n") is None


def test_additional_source_linked_variants_parse_and_render():
    cases = [
        (
            "ios",
            "monitor session 20 source vlan 120 rx\n"
            "monitor session 20 destination interface GigabitEthernet1/0/24\n",
        ),
        (
            "iosxe",
            "monitor session 21 source interface GigabitEthernet1/0/1 rx\n"
            "monitor session 21 source interface GigabitEthernet1/0/2 rx\n"
            "monitor session 21 destination interface GigabitEthernet1/0/24\n",
        ),
        (
            "nxos",
            "monitor session 8 shut\n"
            "monitor session 8\n"
            " source interface ethernet 1/11 rx\n"
            " source interface ethernet 1/12 tx\n"
            " destination interface ethernet 1/30\n",
        ),
        (
            "eos",
            "monitor session LAB-PO source port-channel 10 rx\n"
            "monitor session LAB-PO destination ethernet 20\n",
        ),
        (
            "eos",
            "monitor session LAB-GRE-TX source ethernet 4 tx\n"
            "monitor session LAB-GRE-TX destination tunnel mode gre "
            "source 192.0.2.10 destination 192.0.2.20\n",
        ),
    ]
    for profile, native in cases:
        data = _project(profile, native)
        assert data is not None
        assert _project(profile, render(profile, data)) == data


def test_source_sequences_are_ordered_and_required():
    data = _project(
        "iosxe",
        "monitor session 31 source interface GigabitEthernet1/0/1 rx\n"
        "monitor session 31 source interface GigabitEthernet1/0/2 tx\n"
        "monitor session 31 destination interface GigabitEthernet1/0/24\n",
    )
    assert [source["sequence"] for source in data["mirror-session"][0]["mirror-source"]] == [1, 2]
    reordered = json.loads(json.dumps(data))
    reordered["mirror-session"][0]["mirror-source"][1]["sequence"] = 1
    with pytest.raises(ConfigError):
        validate(reordered)


@pytest.mark.parametrize(
    "egress_destination",
    ["eth3", "eth4"],
)
def test_vyos_both_directions_allow_shared_or_split_destinations(egress_destination):
    native = (
        "set interfaces ethernet eth1 mirror ingress eth3\n"
        f"set interfaces ethernet eth1 mirror egress {egress_destination}\n"
    )
    data = _project("vyos", native)
    assert data == {
        "profile": "vyos",
        "port-mirror": [
            {"interface": "eth1", "direction": "ingress", "destination": "eth3"},
            {
                "interface": "eth1",
                "direction": "egress",
                "destination": egress_destination,
            },
        ],
    }
    assert _project("vyos", render("vyos", data)) == data


@pytest.mark.parametrize(
    "native",
    [
        "set interfaces ethernet eth1 mirror ingress eth3\n"
        "set interfaces ethernet eth1 mirror ingress eth4\n",
        "set interfaces ethernet eth1 mirror ingress eth3\n"
        "set interfaces ethernet eth3 mirror egress eth4\n",
        "set interfaces ethernet eth1 mirror ingress eth1\n",
        "set interfaces ethernet eth1 mirror invalid eth3\n",
        "set interfaces ethernet eth1 mirror ingress\n",
    ],
)
def test_vyos_mirror_conflicts_and_incomplete_paths_fail(native):
    with pytest.raises(ConfigError):
        _project("vyos", native)


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", "monitor session 1 type erspan-source\n"),
        ("iosxe", "monitor session 1 type erspan-destination\n"),
        ("nxos", "monitor session 1 type unknown\n"),
        ("eos", "monitor session LOST source vlan 10\n"),
    ],
)
def test_unmatched_mirror_session_headers_are_not_silently_dropped(profile, native):
    with pytest.raises(ConfigError):
        _project(profile, native)


@pytest.mark.parametrize(
    "data",
    [
        {
            "profile": "vyos",
            "mirror-session": [],
            "port-mirror": [{"interface": "eth1", "direction": "ingress", "destination": "eth3"}],
        },
        {
            "profile": "vyos",
            "port-mirror": [
                {"interface": "eth1", "direction": "ingress", "destination": "ge-0/0/1"}
            ],
        },
        {
            "profile": "vyos",
            "port-mirror": [
                {"interface": "eth1", "direction": "ingress", "destination": "eth3"},
                {"interface": "eth1", "direction": "ingress", "destination": "eth4"},
            ],
        },
        {
            "profile": "vyos",
            "port-mirror": [
                {"interface": "eth1", "direction": "ingress", "destination": "eth3"},
                {"interface": "eth3", "direction": "egress", "destination": "eth4"},
            ],
        },
        {
            "profile": "vyos",
            "port-mirror": [
                {"interface": "eth1", "direction": "ingress", "destination": "eth3"},
                {"interface": "eth1", "direction": "egress", "destination": "eth1"},
            ],
        },
    ],
)
def test_vyos_typed_mirror_data_keeps_profile_and_conflict_guards(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_vyos_typed_mirror_allows_both_directions_to_same_target():
    data = {
        "profile": "vyos",
        "port-mirror": [
            {"interface": "eth1", "direction": "ingress", "destination": "eth3"},
            {"interface": "eth1", "direction": "egress", "destination": "eth3"},
        ],
    }
    assert validate(data) == data
