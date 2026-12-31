"""Check actual IOS XE display order, incomplete reads and address withdrawal."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.c8000v.secondary_report import observations, replay
from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2]
OUT = BASE / "fixtures/captures/iosxe/c8000v-secondary"
RAW = (OUT / "observations.txt").read_bytes()
READS = observations(RAW.decode("ascii"))
FULL = [
    "primary-2",
    "two-secondary-2",
    "relay-2",
    "swapped-1",
    "restored-1",
    "restored-2",
    "cleared-2",
]


def test_routing_and_partial_config_evidence_stay_separate():
    meta = json.loads((OUT / "provenance.json").read_bytes())
    assert meta["removed"] and meta["resources"]["network"] == "none"
    assert meta["image_sha512"] in (BASE / "lab/c8000v/run.sh").read_text()
    assert meta["artifact_sha256"]["observations.txt"] == hashlib.sha256(RAW).hexdigest()
    assert len(READS) == 14
    assert [phase for phase, text in READS.items() if text is not None] == FULL
    assert READS["restored-1"] == READS["restored-2"] == READS["two-secondary-2"]
    with pytest.raises(ValueError, match="incomplete"):
        replay(RAW.decode("ascii"))
    with pytest.raises(ValueError, match="connected routes"):
        observations(RAW.decode("ascii").replace("|198.51.100.192/27", "|192.0.2.0/27", 1))


@pytest.mark.parametrize("phase", FULL)
def test_complete_selections_keep_the_address_roles_and_helpers(phase):
    native = READS[phase]
    model = parse("iosxe", native)
    rendered = translate("iosxe", model)
    assert check_device("iosxe", native, readback=rendered).passed_offline_checks
    assert parse("iosxe", rendered) == model
    actual = {
        p["name"]: p["config"].get("address", []) for p in model[ROOT]["interfaces"]["interface"]
    }
    plain = ["198.51.100.193/27", "192.0.2.161/27", "203.0.113.33/27"]
    tagged = ["203.0.113.161/27", "198.51.100.65/27", "192.0.2.33/27"]
    if phase == "swapped-1":
        plain = [plain[2], plain[0], plain[1]]
        tagged = [tagged[2], tagged[0], tagged[1]]
    length = {"primary-2": 1, "cleared-2": 0}.get(phase, 3)
    assert actual == {"GigabitEthernet1": plain[:length], "GigabitEthernet2.17": tagged[:length]}
    assert (" ip helper-address 198.18.0.10\n" in rendered) == (phase == "relay-2")
    assert ("ip dhcp smart-relay\n" in rendered) == (phase == "relay-2")
    assert (" no ip address\n" in rendered) == (phase == "cleared-2")
    if phase in {"cleared-2", "relay-2"}:
        with pytest.raises(ConfigError, match="OpenConfig"):
            to_openconfig(model, platform="iosxe")
        return
    data = to_openconfig(model, platform="iosxe")
    assert from_openconfig(data, platform="iosxe") == model


@pytest.mark.parametrize("profile", ["ios", "iosxe", "iosxe_sdwan"])
def test_secondary_display_order_preserves_ipv6_and_requires_one_primary_per_port(profile):
    port = "interface GigabitEthernet1\n"
    a = " ip address 192.0.2.1 255.255.255.0 secondary\n"
    b = " ip address 198.51.100.1 255.255.255.0 secondary\n"
    primary = " ip address 203.0.113.1 255.255.255.0\n"
    v6 = " ipv6 address 2001:db8::1/64\n"
    after = parse(profile, port + a + v6 + b + primary)
    assert after == parse(profile, port + primary + v6 + a + b)
    assert after == parse(profile, port + a + v6 + primary + b)
    for bad in (
        a,
        a + b,
        a + primary + primary,
        a + primary + a,
        a + "interface GigabitEthernet2\n" + primary,
    ):
        with pytest.raises(ConfigError):
            parse(profile, port + bad)


@pytest.mark.parametrize(
    "other",
    [
        "ip address dhcp",
        "ip address 192.0.2.1 255.255.255.0",
        "no ip address",
        "switchport mode access",
    ],
)
def test_explicit_clear_cannot_coexist_with_other_ipv4_assignments_or_switching(other):
    with pytest.raises(ConfigError):
        parse("iosxe", f"interface GigabitEthernet1\n no ip address\n {other}\n")
