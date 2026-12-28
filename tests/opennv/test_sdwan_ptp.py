from types import SimpleNamespace

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.sdwan_ptp import Projection, render, validate

ROOT = "ptp clock ordinary domain 0"
PORT = "clock-port slave slaveport"


def stmt(command, *parents):
    return SimpleNamespace(command=command, parents=parents)


def test_qualified_clock_and_port_round_trip():
    p = Projection("iosxe_sdwan")
    assert p.consume(stmt(ROOT))
    assert p.consume(stmt(PORT, ROOT))
    assert p.consume(stmt("sync interval -4", ROOT, PORT))
    data = p.data()
    assert data == {
        "profile": "iosxe_sdwan",
        "clock": {
            "mode": "ordinary",
            "domain": 0,
            "port": {"form": "slave slaveport", "sync-interval": -4},
        },
    }
    assert render("iosxe_sdwan", data) == (
        "ptp clock ordinary domain 0\n clock-port slave slaveport\n  sync interval -4\n"
    )


def test_reordered_flat_statements_keep_scope():
    p = Projection("iosxe_sdwan")
    assert p.consume(stmt("sync interval -4", ROOT, PORT))
    assert p.consume(stmt(PORT, ROOT))
    assert p.consume(stmt(ROOT))
    assert p.data()["clock"]["port"] == {"form": "slave slaveport", "sync-interval": -4}


def test_interval_is_optional_and_range_is_bounded():
    p = Projection("iosxe_sdwan")
    for s in (stmt(ROOT), stmt(PORT, ROOT)):
        assert p.consume(s)
    assert p.data()["clock"]["port"] == {"form": "slave slaveport"}
    for interval in range(-6, 5):
        validate(
            {
                "profile": "iosxe_sdwan",
                "clock": {
                    "mode": "ordinary",
                    "domain": 0,
                    "port": {"form": "slave slaveport", "sync-interval": interval},
                },
            }
        )


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos", "iosxr", "eos", "vyos"])
def test_wrong_profile_is_rejected(profile):
    with pytest.raises(ConfigError):
        Projection(profile)


@pytest.mark.parametrize(
    "command,parents",
    [
        ("ptp clock boundary domain 0", ()),
        ("ptp clock transparent domain 0", ()),
        ("ptp clock ordinary domain 1", ()),
        ("ptp clock ordinary domain 0 profile power", ()),
        ("clock-port master masterport", (ROOT,)),
        ("clock-port slave x", ("ptp clock ordinary domain 1",)),
        ("sync interval 5", (ROOT, PORT)),
        ("sync interval -7", (ROOT, PORT)),
        ("sync interval -4", ("ptp clock ordinary domain 0", "clock-port master p")),
        ("sync interval -4", ("ptp clock ordinary domain 0",)),
        ("clock-port slave bad/name", (ROOT,)),
        ("clock-port slave arbitrary", (ROOT,)),
        ("sync interval 01", (ROOT, PORT)),
        ("sync interval -04", (ROOT, PORT)),
        ("sync interval -0", (ROOT, PORT)),
        ("sync interval " + "4" * 5000, (ROOT, PORT)),
    ],
)
def test_unsupported_or_badly_scoped_statements_fail_closed(command, parents):
    with pytest.raises(ConfigError):
        Projection("iosxe_sdwan").consume(stmt(command, *parents))


def test_duplicate_and_conflicting_declarations_are_rejected():
    p = Projection("iosxe_sdwan")
    assert p.consume(stmt(ROOT))
    with pytest.raises(ConfigError):
        p.consume(stmt(ROOT))

    p = Projection("iosxe_sdwan")
    assert p.consume(stmt(ROOT))
    assert p.consume(stmt(PORT, ROOT))
    with pytest.raises(ConfigError):
        p.consume(stmt("clock-port slave other", ROOT))
    assert p.consume(stmt("sync interval -4", ROOT, PORT))
    with pytest.raises(ConfigError):
        p.consume(stmt("sync interval -3", ROOT, PORT))


def test_children_without_complete_parent_model_do_not_project():
    p = Projection("iosxe_sdwan")
    assert not p.consume(stmt("sync interval -4", "unrelated", PORT))
    assert p.data() is None


@pytest.mark.parametrize(
    "data",
    [
        {},
        {
            "profile": "iosxe_sdwan",
            "clock": {"mode": "ordinary", "domain": False, "port": {"form": "slave slaveport"}},
        },
        {
            "profile": "iosxe",
            "clock": {"mode": "ordinary", "domain": 0, "port": {"form": "slave slaveport"}},
        },
        {
            "profile": "iosxe_sdwan",
            "clock": {"mode": "boundary", "domain": 0, "port": {"form": "slave slaveport"}},
        },
        {
            "profile": "iosxe_sdwan",
            "clock": {"mode": "ordinary", "domain": 1, "port": {"form": "slave slaveport"}},
        },
        {
            "profile": "iosxe_sdwan",
            "clock": {"mode": "ordinary", "domain": 0, "port": {"role": "master", "name": "p"}},
        },
        {
            "profile": "iosxe_sdwan",
            "clock": {
                "mode": "ordinary",
                "domain": 0,
                "port": {"form": "slave slaveport", "sync-interval": 5},
            },
        },
        {
            "profile": "iosxe_sdwan",
            "clock": {
                "mode": "ordinary",
                "domain": 0,
                "port": {"role": "slave", "name": "bad/name"},
            },
        },
        {
            "profile": "iosxe_sdwan",
            "clock": {
                "mode": "ordinary",
                "domain": 0,
                "port": {"form": "slave slaveport", "extra": True},
            },
        },
    ],
)
def test_invalid_direct_model_data_is_rejected(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_render_requires_matching_profile():
    data = {
        "profile": "iosxe_sdwan",
        "clock": {"mode": "ordinary", "domain": 0, "port": {"form": "slave slaveport"}},
    }
    with pytest.raises(ConfigError):
        render("iosxe", data)
