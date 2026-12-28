"""Tests for local cEdge policy fragments, not controller policy objects."""

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.managed_policy import consume, data, lines, review, validate
from opennv_rosetta.native import inspect


def project(native):
    state = {}
    for stmt in inspect("iosxe_sdwan", native).statements:
        consume(state, stmt)
    return data(state)


def test_documented_policer_definition_has_required_values_and_expected_indentation():
    model = project("policy\n policer CAMPUS-IN\n  burst 24000\n  rate 25000000\n  exceed drop")
    assert model == {
        "profile": "iosxe_sdwan",
        "policer": [{"name": "CAMPUS-IN", "burst": 24000, "rate": "25000000", "exceed": "drop"}],
    }
    assert lines(model) == [
        " policer CAMPUS-IN",
        "  burst 24000",
        "  rate 25000000",
        "  exceed drop",
    ]
    assert review(model) == {"iosxe-sdwan-policer-rate-burst-and-interface-review-required"}


def test_local_ipv4_access_list_preserves_omitted_default_and_sorts_sequences():
    model = project(
        "policy\n"
        " access-list LAB-EGRESS\n"
        "  sequence 25\n"
        "   match\n"
        "    destination-ip 198.51.100.50/32\n"
        "   action drop\n"
        "    log\n"
        "  sequence 10\n"
        "   match\n"
        "    source-ip 192.0.2.0/24\n"
        "   action accept\n"
        "    count LAB-ACCEPT"
    )
    acl = model["access-list"][0]
    assert "default-action" not in acl
    assert [seq["number"] for seq in acl["policy-sequence"]] == [10, 25]
    assert lines(model) == [
        " access-list LAB-EGRESS",
        "  sequence 10",
        "   match",
        "    source-ip 192.0.2.0/24",
        "   action accept",
        "    count LAB-ACCEPT",
        "  sequence 25",
        "   match",
        "    destination-ip 198.51.100.50/32",
        "   action drop",
        "    log",
    ]


def test_explicit_default_action_and_policer_reference_are_retained():
    model = project(
        "policy\n"
        " access-list LAB-POLICE\n"
        "  sequence 0\n"
        "   match\n"
        "    source-ip 192.0.2.1/32\n"
        "   action accept\n"
        "    policer CAMPUS-IN\n"
        "  default-action drop\n"
        " policer CAMPUS-IN\n"
        "  rate 8000000\n"
        "  burst 15000\n"
        "  exceed remark"
    )
    assert model["access-list"][0]["default-action"] == "drop"
    assert model["access-list"][0]["policy-sequence"][0]["action"]["policer"] == "CAMPUS-IN"
    assert lines(model)[-1] == "  default-action drop"
    assert review(model) == {
        "iosxe-sdwan-policer-rate-burst-and-interface-review-required",
        "iosxe-sdwan-local-policy-attachment-and-implicit-drop-review-required",
    }


@pytest.mark.parametrize(
    "native",
    [
        "policy\n policer P\n  rate 7\n  burst 15000\n  exceed drop",
        "policy\n policer P\n  rate 8000000\n  burst 14000\n  exceed drop",
        "policy\n policer P\n  rate 8000000\n  burst 15000\n  exceed transmit",
        "policy\n policer P\n  rate 10000000001\n  burst 15000\n  exceed drop",
        "policy\n policer P\n  rate 8000000\n  rate 9000000\n  burst 15000\n  exceed drop",
        "policy\n access-list A\n  sequence 1\n   destination-ip 192.0.2.0/24\n   action drop",
        "policy\n access-list A\n  sequence 1\n   match\n    destination-ip 2001:db8::/32\n   action drop",
        "policy\n access-list A\n  sequence 65536\n   match\n    destination-ip 192.0.2.1/32\n   action drop",
        "policy\n access-list A\n  sequence 1\n   match\n    destination-ip 192.0.2.1/32\n   action drop\n    policer P",
        "policy\n access-list A\n  sequence 1\n   match\n    destination-ip 192.0.2.1/32\n   action accept\n    policer MISSING",
        "policy\n access-list A\n  sequence 1\n   match\n    destination-ip 192.0.2.1/32\n   action accept\n  sequence 1\n   match\n    source-ip 192.0.2.2/32\n   action drop",
    ],
)
def test_incomplete_duplicate_wrongly_nested_and_unresolved_inputs_fail(native):
    with pytest.raises(ConfigError):
        project(native)


def test_controller_policy_families_are_not_consumed():
    state = {}
    for stmt in inspect(
        "iosxe_sdwan", "policy\n data-policy EDGE\n app-route-policy VIDEO"
    ).statements:
        if stmt.parents:
            assert not consume(state, stmt)
    assert data(state) is None


@pytest.mark.parametrize(
    "bad",
    [
        {"profile": "iosxe", "policer": []},
        {
            "profile": "iosxe_sdwan",
            "policer": [{"name": "P", "rate": 0, "burst": 15000, "exceed": "drop"}],
        },
        {
            "profile": "iosxe_sdwan",
            "access-list": [
                {
                    "name": "A",
                    "policy-sequence": [
                        {
                            "number": 1,
                            "match": {"destination-ip": "192.0.2.1/32"},
                            "action": {"type": "accept", "policer": "P"},
                        }
                    ],
                }
            ],
        },
    ],
)
def test_data_model_validation_fails_closed(bad):
    with pytest.raises(ConfigError):
        validate(bad)
