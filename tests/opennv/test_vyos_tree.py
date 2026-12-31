"""VyOS hierarchical text, native CLI paths and the two supported data formats."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, inspect, parse, translate
from opennv_rosetta.audit import audit
from opennv_rosetta.cli import main
from opennv_rosetta.render import normalized
from opennv_rosetta.vyos_paths import require_valid
from opennv_rosetta.vyos_tree import render

BASE = Path(__file__).resolve().parents[2]
EXAMPLE = BASE / "examples/vyos-branch.boot"
CAPTURES = BASE / "fixtures/captures/vyos"
TYPED = json.loads((BASE / "fixtures/typed/vyos.json").read_text())
SOURCE = (
    "set interfaces ethernet eth0 description 'Branch WAN'\n"
    "set interfaces ethernet eth0 vif 410 address '198.51.100.2/30'\n"
    "set interfaces ethernet eth0 vif 410 address '2001:db8:410::2/64'\n"
)


def test_block_paths_keep_source_lines_and_original_input():
    text = EXAMPLE.read_text().replace("\n", "\r\n") + "// Release version: example\r\n"
    snapshot = inspect("vyos", text)
    assert snapshot.native() == text
    assert [s.index for s in snapshot.statements] == [3, 5, 6]
    assert [s.fields for s in snapshot.statements] == [
        s.fields for s in inspect("vyos", SOURCE).statements
    ]
    assert require_valid(text).valid
    assert parse("vyos", text) == parse("vyos", SOURCE)
    assert render(parse("vyos", text)) == EXAMPLE.read_text()
    assert check_device("vyos", text, readback=SOURCE).passed_offline_checks
    assert not check_device(
        "vyos", SOURCE, readback=text.replace("410", "411")
    ).passed_offline_checks
    report = audit("vyos", text)
    assert report.accepted and report.stanza_count == 1 and report.statement_count == 3
    assert (report.stanzas[0].start, report.stanzas[0].end) == (3, 6)


@pytest.mark.parametrize("row", TYPED, ids=lambda row: row["id"])
def test_typed_catalog_to_nested_configuration(row):
    original = row["expected"]
    if row["id"] == "vendorapi-explicit-parent":
        # A parent command followed by 'strict' looks identical in tree form
        # to 'strict' alone. Preserve the distinction in command format.
        with pytest.raises(ConfigError, match="information loss"):
            render(original)
        assert translate("vyos", original) == row["native"]
        return
    tree = render(original)
    assert normalized(parse("vyos", tree)) == normalized(original)


def test_multiple_blocks_repeated_values_flags_and_empty_tagged_containers():
    text = """// example
interfaces {
    ethernet eth0 {
        address 192.0.2.2/30
        address 2001:db8:1::2/64
        disable
    }
}
service {
    ntp {
        server 192.0.2.123 {}
        server 192.0.2.124 {
            prefer
        }
    }
}
"""
    model = parse("vyos", text)
    assert check_device("vyos", render(model), readback=text).passed_offline_checks
    assert model[ROOT]["interfaces"]["interface"][0]["config"]["enabled"] is False
    assert model[ROOT]["system"]["config"]["ntp-server"] == ["192.0.2.123", "192.0.2.124"]
    assert audit("vyos", text).stanza_count == 2


def test_literal_punctuation_and_escaped_quotes_stay_in_one_leaf():
    text = r"""interfaces {
    ethernet eth0 {
        description "Branch #1 } \"quoted\" // WAN \\ backup"
    }
}
"""
    (statement,) = inspect("vyos", text).statements
    assert statement.fields[-1] == 'Branch #1 } "quoted" // WAN \\ backup'
    assert inspect("vyos", statement.command).statements[0].fields == statement.fields


def test_vyos_readback_for_tagged_rip_and_ripng():
    commands = (CAPTURES / "wan/running-readback.set").read_text()
    tree = render(parse("vyos", commands))
    assert "vif 410 {" in tree and "rip {" in tree and "ripng {" in tree
    assert check_device("vyos", tree, readback=commands).passed_offline_checks


def test_nonempty_ntp_transport_has_a_presence_node():
    model = parse("vyos", "set service ntp ptp\nset service ntp ptp port 10319\n")
    tree = render(model)
    assert parse("vyos", tree)[ROOT]["system"]["config"] == {
        "ntp-ptp": True,
        "ntp-ptp-port": 10319,
    }


@pytest.mark.parametrize(
    "bad",
    [
        "interfaces {\n",
        "interfaces {\n}\n}",
        "interfaces {\n ethernet {\n }\n}",
        "interfaces {\n ethernet eth0 { description uplink }\n}",
        "interfaces {\n ethernet eth0 {\n address\n }\n}",
        "interfaces {\n ethernet eth0 {\n disable false\n }\n}",
        "interfaces {\n ethernet eth0 {\n disable {\n }\n }\n}",
        "interfaces {\n ethernet eth0 {\n address 192.0.2.1/24\n address 192.0.2.1/24\n }\n}",
        "interfaces {\n ethernet eth0 {}\n ethernet eth0 {}\n}",
        "system {\n host-name leaf\n host-name spine\n}",
        "system {\n host-name leaf\n}\nsystem {\n host-name spine\n}",
        "system {\n host-name leaf\n}\nset system host-name spine",
        "system {\n host-name leaf # comment\n}",
        "system {\n host-name leaf; echo PRIVATE\n}",
        "system {\n host-name leaf extra\n}",
        'system {\n host-name "PRIVATE\n}',
        'system {\n host-name "PRIVATE"suffix\n}',
        'system {\n host-name "PRIVATE\\q"\n}',
        "system {\n unknown PRIVATE\n}",
        "system {\n host-name leaf\u2028}\n",
        "system {\n host-name leaf\r}\n",
        "system {\n host-name leaf\n}\n/* PRIVATE */",
        "system {\n host-name leaf\n}\ndeactivate system",
    ],
)
def test_invalid_and_ambiguous_trees_never_get_partially_accepted(bad):
    with pytest.raises(ConfigError) as caught:
        parse("vyos", bad)
    assert "PRIVATE" not in str(caught.value)
    assert not audit("vyos", bad).accepted


def test_cli_vyos_tree_to_openconfig_to_eos_and_back(tmp_path, monkeypatch, capsys):
    def invoke(*args):
        monkeypatch.setattr(sys, "argv", ["rosetta", *map(str, args)])
        main()
        out, err = capsys.readouterr()
        assert not err
        return out

    document = tmp_path / "branch.json"
    document.write_text(invoke("parse", "vyos", EXAMPLE, "--openconfig"))
    assert set(json.loads(document.read_text())) == {"openconfig-interfaces:interfaces"}
    assert (
        invoke("translate", "vyos", document, "--openconfig", "--vyos-tree") == EXAMPLE.read_text()
    )
    assert invoke("translate", "vyos", document, "--openconfig").startswith("set interfaces ")
    eos = invoke(
        "translate", "eos", document, "--openconfig", "--rename-interface", "eth0=Ethernet1"
    )
    assert eos == (
        "interface Ethernet1\n description Branch WAN\n!\n"
        "interface Ethernet1.410\n encapsulation dot1q vlan 410\n"
        " ip address 198.51.100.2/30\n ipv6 address 2001:db8:410::2/64\n!\n"
    )
    document.write_text(invoke("parse", "vyos", EXAMPLE))
    assert invoke("translate", "vyos", document, "--vyos-tree") == EXAMPLE.read_text()
    with pytest.raises(SystemExit) as exc:
        invoke("translate", "eos", document, "--vyos-tree")
    assert exc.value.code == 2
    assert "requires a VyOS target" in capsys.readouterr().err


@pytest.mark.parametrize(
    "path",
    sorted(CAPTURES.rglob("running-readback.set")),
    ids=lambda path: str(path.parent.relative_to(CAPTURES)),
)
def test_replay_committed_set_readbacks_through_nested_format(path):
    """A previously stored set readback is independent of the new renderer."""
    model = parse("vyos", path.read_text())
    if path.parent.relative_to(CAPTURES).as_posix() in {"services", "bridgepolicy"}:
        # These interleave fields from one match block with its siblings.
        # Never silently regroup the ordered conditions.
        with pytest.raises(ConfigError, match="information loss"):
            render(model)
    else:
        assert normalized(parse("vyos", render(model))) == normalized(model)


def test_unsupported_statement_does_not_disappear_from_audit():
    text = EXAMPLE.read_text() + "system {\n    option {\n        reboot-on-panic\n    }\n}\n"
    result = audit("vyos", text)
    assert not result.accepted
    assert result.stanza_count == 2 and result.unsupported_stanzas == 1
    assert result.stanzas[0].status == "accepted" and result.stanzas[1].start == 12
    with pytest.raises(ConfigError):
        parse("vyos", text)


def test_only_vyos_interprets_braces_and_preserves_original_set_lines():
    with pytest.raises(ConfigError):
        parse("eos", EXAMPLE.read_text())
    source = "# unmodified\nset interfaces ethernet eth0 description 'literal { brace }'\n"
    snapshot = inspect("vyos", source)
    assert snapshot.native() == source
    assert snapshot.statements[0].command == source.splitlines()[1]
    assert snapshot.statements[0].fields[-1] == "literal { brace }"
