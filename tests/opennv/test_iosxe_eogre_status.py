"""Synthetic IOS XE status checks, separate from capture evidence."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, cli
from opennv_rosetta.iosxe_eogre_status import check

SAMPLES = Path(__file__).parents[2] / "fixtures/supplements/iosxe-eogre-status"
ROUTER = (SAMPLES / "router.cfg").read_text()
V4, NAMED, V6 = [(SAMPLES / f"tunnel{i}.txt").read_text() for i in (120, 125, 128)]


@pytest.mark.parametrize("detail", [V4, NAMED, V6, V4.replace("\n", "\r\n")])
def test_match_is_scoped_to_reported_fields(detail):
    assert check(ROUTER, detail) == {
        "consistent": True,
        "issues": [],
        "forwarding_proven": False,
        "unverified": ["peer-reachability", "ethernet-frame-forwarding"],
    }


@pytest.mark.parametrize(
    "changed,code",
    [
        (V4.replace("Tunnel120", "Tunnel190"), "tunnel-id-mismatch"),
        (V4.replace("is up,", "is administratively down,"), "interface-not-up"),
        (V4.replace("protocol is up", "protocol is down"), "interface-not-up"),
        (V4.replace(", line protocol is up", ""), "line-protocol-unverified"),
        (V4.replace("GRE/IP", "GRE/IPv6"), "mode-mismatch"),
        (V4.replace("Key 0x11", "Key 0x12"), "key-mismatch"),
        (V6.replace("Key 0x19", "Key 0x20"), "key-mismatch"),
        (V6.replace("  Key 0x19, sequencing disabled\n", ""), "key-unverified"),
        (V4.replace("Vlan-id 120", "Vlan-id 121"), "vlan-mismatch"),
        (V4.replace("2.9/30", "2.10/30"), "address-mismatch"),
        (V6.replace("::18", "::19"), "source-mismatch"),
        (NAMED.replace("100.2", "100.3"), "source-mismatch"),
        (NAMED.replace("0000.0125", "0000.0127"), "mac-mismatch"),
        (NAMED.replace("  Tunnel MAC address 0200.0000.0125\n", ""), "mac-unverified"),
    ],
)
def test_explicit_drift_or_missing_fields_fail_without_disclosing_values(changed, code):
    result = check(ROUTER, changed)
    assert not result["consistent"] and code in result["issues"]
    assert "198.51." not in str(result) and "2001:" not in str(result)


def test_dhcp_and_unresolved_sources_require_independent_checks():
    for raw, detail, issue in [
        (
            ROUTER.replace("198.51.100.10 255.255.255.255", "198.51.100.11 255.255.255.255"),
            V4,
            "source-interface-unverified",
        ),
        (
            ROUTER.replace("ip address 192.0.2.9 255.255.255.252", "ip address dhcp"),
            V4,
            "dhcp-address-unverified",
        ),
        (
            ROUTER.replace("interface Loopback2", "interface Loopback3"),
            NAMED,
            "source-interface-unverified",
        ),
        (
            ROUTER.replace("interface Tunnel120\n", "interface Tunnel120\n shutdown\n"),
            V4,
            "configured-shutdown",
        ),
    ]:
        result = check(raw, detail)
        assert issue in result["issues"] and not result["consistent"]


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "\t \n",
        "\n" * 65537,
        V4 + "\r",
        V4 + V6,
        V4 + "Tunnel888 is incomplete",
        V4 + "\x1b[K",
        V4 + "Tunnel source 198.51.100.11",
        V4 + "Key 0x11, sequencing disabled",
        V4 + "Tunnel Vlan-id hidden",
        V4 + "Tunnel protocol/transport GRE/IP",
        V4.replace("Ethernet-GRE/IP", "GRE/IP"),
        V4.replace("100.10", "100.300"),
        V4.replace("0x11", "0x111111111"),
        V4 + "Hardware is Tunnel",
    ],
)
def test_ambiguous_or_malformed_samples_are_rejected(bad):
    with pytest.raises(ConfigError):
        check(ROUTER, bad)


@pytest.mark.parametrize(
    "detail,exit_code", [(V4, 0), (V6.replace("0x19", "0x21"), 1), ("private-data", 2)]
)
def test_cli_exit_codes(monkeypatch, capsys, tmp_path, detail, exit_code):
    status = tmp_path / "report.txt"
    status.write_text(detail)
    monkeypatch.setattr(
        sys,
        "argv",
        ["rosetta", "check-iosxe-eogre", str(SAMPLES / "router.cfg"), "--status", str(status)],
    )
    if exit_code:
        with pytest.raises(SystemExit) as error:
            cli.main()
        assert error.value.code == exit_code
    else:
        cli.main()
    out, err = capsys.readouterr()
    assert "private-data" not in out + err
    if exit_code != 2:
        assert json.loads(out)["consistent"] is (exit_code == 0)
