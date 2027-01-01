"""Pin the OpenConfig ACL translation to the C8000V portable lab commands."""

from pathlib import Path

from opennv_rosetta import ROOT, parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2]
SOURCE = BASE / "fixtures/devices/acl/eos.cfg"
PHASES = BASE / "lab/c8000v/acl-portable.psv"
PORT = "GigabitEthernet1"


def phase_rows():
    rows = {}
    for raw in PHASES.read_text(encoding="utf-8").splitlines():
        phase, row_id, parent, command = raw.split("|", 3)
        rows.setdefault(phase, []).append((row_id, parent, command))
    return rows


def native_commands(text):
    """Return all indented commands paired with their exact IOS XE parent."""
    parent = ""
    result = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line == "!":
            continue
        if line.startswith(("ip access-list ", "ipv6 access-list ", "interface ")):
            parent = line
        else:
            result.append((parent, line))
    return result


def target_model(openconfig):
    return from_openconfig(
        openconfig,
        platform="iosxe",
        interface_map={"Ethernet1": PORT},
    )


def test_eos_acl_openconfig_translation_matches_attached_lab_phase_exactly():
    source = parse("eos", SOURCE.read_text(encoding="utf-8"))
    openconfig = to_openconfig(source, platform="eos")
    actual = native_commands(translate("iosxe", target_model(openconfig)))
    expected = [(parent, command) for _, parent, command in phase_rows()["attached"]]

    assert actual == expected
    assert {parent for parent, _ in actual} == {
        "ip access-list extended WEB4",
        "ipv6 access-list WEB6",
        f"interface {PORT}",
    }


def test_detached_and_reapplied_change_only_both_port_bindings():
    source = parse("eos", SOURCE.read_text(encoding="utf-8"))
    openconfig = to_openconfig(source, platform="eos")
    attached = native_commands(translate("iosxe", target_model(openconfig)))

    detached_model = target_model(openconfig)
    (interface,) = detached_model[ROOT]["interfaces"]["interface"]
    interface["config"].pop("access-group")
    detached = native_commands(translate("iosxe", detached_model))
    detached_rows = phase_rows()["detached"]
    expected_detach = [(parent, command) for _, parent, command in detached_rows]
    assert expected_detach == [
        (f"interface {PORT}", "no ip access-group WEB4 in"),
        (f"interface {PORT}", "no ipv6 traffic-filter WEB6 out"),
    ]

    attached_bindings = [
        row
        for row in attached
        if row[0] == f"interface {PORT}"
        and ("access-group" in row[1] or "traffic-filter" in row[1])
    ]
    detached_bindings = [
        row
        for row in detached
        if row[0] == f"interface {PORT}"
        and ("access-group" in row[1] or "traffic-filter" in row[1])
    ]
    assert attached_bindings == [
        (f"interface {PORT}", "ip access-group WEB4 in"),
        (f"interface {PORT}", "ipv6 traffic-filter WEB6 out"),
    ]
    assert detached_bindings == []
    assert [row for row in attached if row not in attached_bindings] == detached

    reapplied = native_commands(translate("iosxe", target_model(openconfig)))
    expected_restore = [(parent, command) for _, parent, command in phase_rows()["reapplied"]]
    assert expected_restore == attached_bindings
    assert reapplied == attached
