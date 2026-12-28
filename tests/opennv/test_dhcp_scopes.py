"""Tests for profile-scoped DHCPv4 server scopes."""

import json
from pathlib import Path

import pytest

from opennv_rosetta.dhcp_scopes import PROFILES, Projection, render, validate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]


def project(profile, native):
    projection = Projection(profile)
    for statement in inspect(profile, native).statements:
        projection.consume(statement)
    return projection.data()


def test_profiles_and_existing_research_cases_are_covered():
    assert PROFILES == {"eos", "vyos"}
    for profile in PROFILES:
        cases = [
            case
            for case in json.loads((ROOT / f"fixtures/research/{profile}.json").read_text())
            if case["feature"] == "dhcp-server"
        ]
        assert cases
        for case in cases:
            if profile == "vyos":
                require_valid(case["native"])
            data = project(profile, case["native"])
            assert data is not None, case["id"]
            assert data["profile"] == profile
            assert project(profile, render(profile, data)) == data


@pytest.mark.parametrize("profile", sorted(PROFILES))
def test_handwritten_vectors_match_projection(profile):
    vectors = json.loads((ROOT / "fixtures/typed" / (profile + ".json")).read_text())
    cases = [row for row in vectors if row["id"].startswith("dhcpserver-")]
    assert cases
    for row in cases:
        assert (
            project(profile, row["native"])
            == row["expected"]["opennv-rosetta:device"]["dhcp-scopes"]
        )


@pytest.mark.parametrize(
    "profile,native",
    [
        ("eos", "dhcp server\n"),
        ("eos", "dhcp server\n   subnet 192.0.2.0/24\n      range 192.0.2.10 192.0.2.1\n"),
        (
            "eos",
            "dhcp server\n   subnet 192.0.2.0/24\n      range 192.0.2.1 192.0.2.2\n      random x\n",
        ),
        (
            "vyos",
            "set service dhcp-server shared-network-name LAB subnet 192.0.2.0/24 subnet-id 1\n"
            "set service dhcp-server shared-network-name LAB subnet 192.0.2.0/24 range 1 start 192.0.2.10\n",
        ),
        ("vyos", "set service dhcp-server shared-network-name LAB subnet 192.0.2.0/24 mystery x\n"),
        (
            "vyos",
            "set service dhcp-server shared-network-name LAB subnet 192.0.2.0/24 option unknown x\n",
        ),
    ],
)
def test_incomplete_or_unknown_native_is_rejected(profile, native):
    with pytest.raises(ConfigError):
        project(profile, native)


def test_unrelated_native_is_not_consumed():
    assert project("eos", "hostname lab\n") is None
    assert project("vyos", "set service dhcp-relay server 192.0.2.53\n") is None


@pytest.mark.parametrize(
    "candidate",
    [
        {"profile": "eos", "subnet": []},
        {
            "profile": "eos",
            "subnet": [
                {
                    "prefix": "192.0.2.0/24",
                    "range": [{"start": "192.0.2.10", "stop": "192.0.2.20"}],
                    "default-gateway": "192.0.2.256",
                }
            ],
        },
        {
            "profile": "vyos",
            "shared-network": [
                {
                    "name": "LAB",
                    "subnet": [
                        {
                            "prefix": "192.0.2.0/24",
                            "subnet-id": True,
                            "range": [{"id": 0, "start": "192.0.2.20", "stop": "192.0.2.10"}],
                        }
                    ],
                }
            ],
        },
        {
            "profile": "vyos",
            "shared-network": [
                {
                    "name": "LAB",
                    "subnet": [
                        {
                            "prefix": "192.0.2.0/24",
                            "range": [{"id": 0, "start": "192.0.2.10", "stop": "192.0.2.20"}],
                            "option": [
                                {"position": 1, "name": "default-router", "value": "192.0.2.1"},
                                {"position": 1, "name": "name-server", "value": "192.0.2.53"},
                            ],
                        }
                    ],
                }
            ],
        },
        {
            "profile": "eos",
            "shared-network": [],
        },
        {
            "profile": "eos",
            "global": {"lease": 61},
        },
        {
            "profile": "vyos",
            "shared-network": [
                {
                    "name": "LAB",
                    "authoritative": False,
                    "subnet": [
                        {
                            "prefix": "192.0.2.0/24",
                            "range": [{"id": 1, "start": "192.0.2.10", "stop": "192.0.2.20"}],
                        }
                    ],
                }
            ],
        },
        {
            "profile": "vyos",
            "shared-network": [
                {
                    "name": "LAB",
                    "subnet": [
                        {
                            "prefix": "192.0.2.0/24",
                            "range": [{"id": 1, "start": "192.0.2.10", "stop": "192.0.2.20"}],
                            "default-gateway": "192.0.2.1",
                        }
                    ],
                }
            ],
        },
    ],
)
def test_invalid_typed_candidates_fail_closed(candidate):
    with pytest.raises(ConfigError):
        validate(candidate)


def test_overlapping_ranges_and_subnets_are_rejected():
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "vyos",
                "shared-network": [
                    {
                        "name": "LAB",
                        "subnet": [
                            {
                                "prefix": "192.0.2.0/24",
                                "subnet-id": 1,
                                "range": [
                                    {"id": 1, "start": "192.0.2.10", "stop": "192.0.2.30"},
                                    {"id": 2, "start": "192.0.2.25", "stop": "192.0.2.40"},
                                ],
                            }
                        ],
                    }
                ],
            }
        )
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "eos",
                "subnet": [
                    {
                        "prefix": "192.0.2.0/24",
                        "range": [{"start": "192.0.2.10", "stop": "192.0.2.20"}],
                    },
                    {
                        "prefix": "192.0.2.128/25",
                        "range": [{"start": "192.0.2.130", "stop": "192.0.2.140"}],
                    },
                ],
            }
        )


def test_profile_mismatch_is_rejected():
    data = project(
        "eos", "dhcp server\n   subnet 192.0.2.0/24\n      range 192.0.2.10 192.0.2.20\n"
    )
    with pytest.raises(ConfigError):
        render("vyos", data)
