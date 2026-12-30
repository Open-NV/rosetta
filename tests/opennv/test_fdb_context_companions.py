"""Static FDB fragments need their referenced VLAN and Layer 2 port context."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

BASE = Path(__file__).resolve().parents[2]

CASES = [
    (
        "ios",
        "ios-static-bridge-fdb",
        "ios-static-fdb-fragment-access",
        "ios-static-fdb-fragment-trunk",
        100,
        "GigabitEthernet0/1",
        "0200.0000.0010",
    ),
    (
        "iosxe",
        "iosxe-static-fdb-entry",
        "iosxe-static-fdb-fragment-access",
        "iosxe-static-fdb-fragment-trunk",
        100,
        "GigabitEthernet1/0/1",
        "0200.0000.0010",
    ),
    (
        "nxos",
        "nxos-static-mac-entry",
        "nxos-static-fdb-fragment-access",
        "nxos-static-fdb-fragment-trunk",
        120,
        "Ethernet1/14",
        "0200.0000.0120",
    ),
]


def record(platform, case_id):
    rows = json.loads((BASE / f"fixtures/research/{platform}.json").read_text(encoding="utf-8"))
    (row,) = (row for row in rows if row["id"] == case_id)
    return row


@pytest.mark.parametrize("platform,original,access_id,trunk_id,vlan,port,mac", CASES)
@pytest.mark.parametrize("mode", ["access", "trunk"])
def test_static_fdb_fragment_companion_promotes_with_exact_entry(
    platform, original, access_id, trunk_id, vlan, port, mac, mode
):
    source = record(platform, original)["native"]
    companion = record(platform, access_id if mode == "access" else trunk_id)
    native = companion["native"]

    # The companion keeps the original static command byte for byte.
    assert source in native
    with pytest.raises(ConfigError):
        parse(platform, source)

    model = parse(platform, native)
    rendered = translate(platform, model)
    assert parse(platform, rendered) == model
    audit = check_device(platform, native, readback=rendered)
    assert audit.comparison in {"identical", "equivalent-model"}
    assert not audit.candidate.unresolved and not audit.readback.unresolved
    (entry,) = model[ROOT]["static-fdb"]["entry"]
    assert entry == {"vlan": vlan, "interface": port, "mac-address": mac}
    if mode == "access":
        assert f"switchport mode access\n switchport access vlan {vlan}\n" in native
    else:
        assert f"switchport mode trunk\n switchport trunk allowed vlan {vlan}\n" in native


@pytest.mark.parametrize("platform,original,access_id,trunk_id,vlan,port,mac", CASES)
@pytest.mark.parametrize(
    "broken_context",
    [
        lambda vlan, port: f"vlan {vlan}\n!\n",
        lambda vlan, port: f"vlan {vlan}\n!\ninterface {port}\n switchport\n",
        lambda vlan, port: (
            f"vlan {vlan}\n!\ninterface {port}\n switchport\n switchport mode access\n switchport access vlan {vlan + 1}\n!\n"
        ),
        lambda vlan, port: (
            f"vlan {vlan}\n!\ninterface {port}\n switchport\n switchport mode trunk\n switchport trunk allowed vlan {vlan + 1}\n!\n"
        ),
    ],
)
def test_static_fdb_context_is_required_and_must_match(
    platform, original, access_id, trunk_id, vlan, port, mac, broken_context
):
    source = record(platform, original)["native"]
    native = broken_context(vlan, port) + source
    with pytest.raises(ConfigError):
        parse(platform, native)
