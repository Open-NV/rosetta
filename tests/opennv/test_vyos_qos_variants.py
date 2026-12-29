"""Independent and boundary tests for documented VyOS QoS policy variants."""

import pytest

from opennv_rosetta import ConfigError, parse, translate
from tools.vyos_qos_vectors import vectors


def test_independent_qos_vectors_match_projection():
    for vector in vectors("vyos", lambda name, native, **expected: (name, native, expected)):
        _, native, expected = vector
        assert parse("vyos", native) == {"opennv-rosetta:device": expected}
        assert parse("vyos", translate("vyos", parse("vyos", native))) == {
            "opennv-rosetta:device": expected
        }


@pytest.mark.parametrize(
    "native",
    [
        "set qos policy fair-queue SFQ\nset qos interface eth4 egress SFQ\n",
        "set qos policy fair-queue SFQ queue-limit 1\nset qos interface eth4 egress SFQ\n",
        "set qos policy fair-queue SFQ hash-interval 2147483647\nset qos interface eth4 egress SFQ\n",
        "set qos policy priority-queue P default queue-type drop-tail\n"
        "set qos policy priority-queue P class 7 match CONTROL ip dscp CS7\n"
        "set qos policy priority-queue P class 7 queue-type random-detect\n"
        "set qos interface eth0 egress P\n",
    ],
)
def test_documented_qos_variants_round_trip(native):
    model = parse("vyos", native)
    assert parse("vyos", translate("vyos", model)) == model


@pytest.mark.parametrize(
    "native",
    [
        "set qos policy fair-queue SFQ queue-limit 128\n",
        "set qos policy fair-queue SFQ hash-interval 2147483648\n",
        "set qos policy priority-queue P class 8 match CONTROL ip dscp EF\n"
        "set qos policy priority-queue P class 8 queue-type priority\n"
        "set qos interface eth0 egress P\n",
        "set qos policy cake C rtt 100ms\n",
        "set qos policy cake C flow-isolation nat\n",
    ],
)
def test_unsupported_or_out_of_range_variants_stay_rejected(native):
    with pytest.raises(ConfigError):
        parse("vyos", native)
