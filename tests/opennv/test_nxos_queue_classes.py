"""NX-OS 10.7 queuing class-map parsing and round-trip coverage."""

from __future__ import annotations

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.native import inspect
from opennv_rosetta.qos import Projection, render, validate

NATIVE = """class-map type queuing match-any LAB-QUEUE-VOICE
  match qos-group 5
class-map type queuing match-any LAB-QUEUE-BULK
  match qos-group 2
policy-map type queuing LAB-EGRESS
  class type queuing LAB-QUEUE-VOICE
    bandwidth percent 20
    shape min 100 mbps max 500 mbps
  class type queuing LAB-QUEUE-BULK
    bandwidth percent 30
"""


def project(text: str) -> Projection:
    projection = Projection("nxos")
    unconsumed = [
        statement.command
        for statement in inspect("nxos", text).statements
        if not projection.consume(statement)
    ]
    assert not unconsumed
    return projection


def test_nxos_queuing_class_maps_and_policy_preserve_order():
    projection = project(NATIVE)
    data = projection.data()
    assert data is not None
    validate(data)

    assert data["qos-class-map"] == [
        {
            "name": "LAB-QUEUE-VOICE",
            "map-type": "queuing",
            "match-mode": "match-any",
            "qos-match": [{"kind": "qos-group", "value": "5"}],
        },
        {
            "name": "LAB-QUEUE-BULK",
            "map-type": "queuing",
            "match-mode": "match-any",
            "qos-match": [{"kind": "qos-group", "value": "2"}],
        },
    ]
    assert [row["name"] for row in data["qos-policy-map"][0]["qos-policy-class"]] == [
        "LAB-QUEUE-VOICE",
        "LAB-QUEUE-BULK",
    ]

    rendered = render("nxos", data)
    reparsed = project(rendered).data()
    assert reparsed == data
    assert parse("nxos", translate("nxos", parse("nxos", NATIVE))) == parse("nxos", NATIVE)


@pytest.mark.parametrize(
    "native",
    [
        "class-map type queuing match-any Q\n match qos-group 8\n",
        "class-map type qos match-any Q\n match qos-group 1\n",
        "class-map type queuing match-any Q\n match qos-group -1\n",
        "class-map type queuing Q\n match qos-group 1\n",
    ],
)
def test_invalid_nxos_queue_class_map_forms_fail_closed(native: str):
    with pytest.raises(ConfigError):
        projection = project(native)
        validate(projection.data())


def test_nxos_queuing_class_map_type_cannot_be_used_by_qos_policy():
    native = NATIVE.replace("policy-map type queuing", "policy-map type qos").replace(
        "class type queuing", "class type qos"
    )
    with pytest.raises(ConfigError, match="different class-map type"):
        parse("nxos", native)


@pytest.mark.parametrize("attribute", ["match dscp 5", "match cos 5", "match access-group LAB"])
def test_queue_classes_require_qos_group_matches(attribute):
    with pytest.raises(ConfigError):
        parse("nxos", NATIVE.replace("match qos-group 5", attribute))


def test_queue_class_requires_match_any():
    with pytest.raises(ConfigError):
        parse("nxos", NATIVE.replace("match-any", "match-all"))
