from types import SimpleNamespace

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.rmon import Projection, render, validate


def stmt(command, parents=()):
    return SimpleNamespace(command=command, parents=parents)


def test_ios_alarm_event_render_round_trip():
    p = Projection("ios")
    assert p.consume(
        stmt(
            "rmon alarm 21 ifEntry.20.1 30 delta rising-threshold 45 2 falling-threshold 5 2 owner LAB"
        )
    )
    assert p.consume(stmt('rmon event 2 log description "Synthetic counter threshold" owner LAB'))
    data = p.data()
    assert data["profile"] == "ios"
    assert render("ios", data) == (
        "rmon alarm 21 ifEntry.20.1 30 delta rising-threshold 45 2 falling-threshold 5 2 owner LAB\n"
        'rmon event 2 log description "Synthetic counter threshold" owner LAB\n'
    )


def test_iosxe_and_nxos_profile_specific_mib_forms():
    iosxe = Projection("iosxe")
    iosxe.consume(
        stmt(
            "rmon alarm 12 ifInOctets.1 60 absolute rising-threshold 800000 5 falling-threshold 100000 5"
        )
    )
    assert iosxe.data()["alarm"][0]["mib-object"] == "ifInOctets.1"
    nxos = Projection("nxos")
    nxos.consume(
        stmt(
            "rmon alarm 20 1.3.6.1.2.1.2.2.1.10.1 60 delta rising-threshold 1000000 1 falling-threshold 0 1"
        )
    )
    assert render("nxos", nxos.data()).startswith("rmon alarm 20 1.3.6.1.2.1.2.2.1.10.1")
    with pytest.raises(ConfigError):
        Projection("nxos").consume(
            stmt("rmon alarm 1 ifInOctets.1 60 delta rising-threshold 4 falling-threshold 0")
        )


@pytest.mark.parametrize(
    "command",
    [
        "rmon alarm 01 ifEntry.20.1 30 delta rising-threshold 45 falling-threshold 5",
        "rmon alarm 1 ifEntry.20.1 30 delta rising-threshold 5 falling-threshold 5",
        "rmon alarm 1 ifEntry.20.1 0 delta rising-threshold 5 falling-threshold 0",
        "rmon alarm 1 ifEntry.20.1 30 delta rising-threshold 5 0 falling-threshold 0",
        'rmon event 2 trap public description "trap enabled"',
        'rmon event 2 log trap public description "mixed event"',
        'rmon event 2 description "not locally logged"',
        "rmon hcalarm 1 1.3.6.1.2.1.1.3.0 30 delta rising-threshold-high 0",
    ],
)
def test_rejects_out_of_scope_or_malformed(command):
    profile = "nxos" if command.startswith("rmon hcalarm") else "ios"
    with pytest.raises(ConfigError):
        Projection(profile).consume(stmt(command))


def test_rejects_nested_and_duplicate_rows():
    p = Projection("ios")
    assert not p.consume(
        stmt(
            "rmon alarm 1 ifEntry.20.1 10 delta rising-threshold 9 falling-threshold 0",
            ("interface Ethernet0/1",),
        )
    )
    p.consume(stmt("rmon alarm 1 ifEntry.20.1 10 delta rising-threshold 9 falling-threshold 0"))
    with pytest.raises(ConfigError):
        p.consume(stmt("rmon alarm 1 ifEntry.20.1 10 delta rising-threshold 9 falling-threshold 0"))
    p.consume(stmt("rmon event 2 log"))
    with pytest.raises(ConfigError):
        p.consume(stmt("rmon event 2 log"))


def test_validate_rejects_bad_typed_shapes_and_profile_mismatch():
    bad = {"profile": "ios", "event": [{"index": 1, "log": False}]}
    with pytest.raises(ConfigError):
        validate(bad)
    data = {
        "profile": "ios",
        "alarm": [
            {
                "index": 1,
                "mib-object": "ifEntry.20.1",
                "interval": 2,
                "sample-type": "delta",
                "rising-threshold": 2,
                "falling-threshold": 0,
            }
        ],
    }
    with pytest.raises(ConfigError):
        render("iosxe", data)


def test_no_empty_projection():
    assert Projection("nxos").data() is None
