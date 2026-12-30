"""Combine offline fragments with their dependencies, with explicit review for new services."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.references import check_references


@pytest.mark.parametrize("port", ["HundredGigE0/0/0/4", "TenGigE0/0/0/1"])
@pytest.mark.parametrize(
    "global_state,local_state", [(True, True), (False, False), (True, False), (False, True)]
)
def test_xr_cdp_separates_activation_from_advertisement(port, global_state, local_state):
    source = ("cdp" if global_state else "no cdp") + "\ncdp timer 20\ncdp holdtime 80\n"
    source += "interface " + port + ("\n cdp\n" if local_state else "\n no cdp\n")
    doc = parse("iosxr", source)
    cfg = doc[ROOT]["system"]["config"]
    assert cfg == {"cdp-enabled": global_state, "cdp-timer": 20, "cdp-holdtime": 80}
    assert doc[ROOT]["interfaces"]["interface"][0]["config"]["cdp-enabled"] is local_state
    assert translate("iosxr", doc) == source + "!\n"
    verdict = check_device("iosxr", source).candidate
    assert ("xr-cdp-global-activation-review-required" in verdict.issues) == (
        local_state and not global_state
    )


@pytest.mark.parametrize(
    "source",
    [
        "interface Ethernet1\n cdp",
        "interface TenGigE0/0/0/0.310\n cdp",
        "cdp run",
        "cdp enable",
        "cdp timer 254\ncdp holdtime 254",
        "cdp timer 04",
        "cdp timer 80\ncdp holdtime 60",
        "cdp holdtime 9",
        "cdp advertise-v2",
        "interface TenGigE0/0/0/2\n cdp enable",
        "interface TenGigE0/0/0/2\n cdp timer 40",
    ],
)
def test_cdp_invalid_xr_input(source):
    with pytest.raises(ConfigError):
        parse("iosxr", source)


def test_cdp_override_does_not_invalidate_holdtime():
    with pytest.raises(ConfigError):
        merge(parse("iosxr", "cdp timer 100"), parse("iosxr", "cdp holdtime 90"))


def test_nexus_ssh_client_preserves_omitted_and_explicit_vrf():
    commands = """ip ssh source-interface loopback1
ip ssh source-interface mgmt0 vrf management
ip ssh source-interface Ethernet1/1 vrf BLUE
"""
    source = (
        commands
        + """vrf context BLUE
interface mgmt0
 vrf member management
interface loopback1
 ip address 192.0.2.23/32
interface Ethernet1/1
 no switchport
 vrf member BLUE
 ip address 198.51.100.23/24
"""
    )
    doc = parse("nxos", source)
    cfg = doc[ROOT]["system"]["config"]
    assert cfg["nxos-ssh-source-interface"] == "loopback1"
    assert cfg["nxos-ssh-vrf-source"] == [
        {"source-interface": "mgmt0", "vrf": "management"},
        {"source-interface": "Ethernet1/1", "vrf": "BLUE"},
    ]
    assert check_references(doc, implicit_vrfs=("management",)) == ()
    assert {x.code for x in check_references(parse("nxos", commands))} == {
        "nxos-ssh-source-interface",
        "nxos-ssh-vrf-interface",
        "nxos-ssh-source-vrf",
    }
    text = translate("nxos", doc)
    assert text.startswith(commands) and parse("nxos", text) == doc
    assert merge(doc, doc) == doc
    with pytest.raises(ConfigError):
        merge(parse("nxos", commands.replace("loopback1", "loopback2")), doc)
    for profile in ("ios", "iosxe", "iosxe_sdwan", "iosxr", "sonic", "vyos", "eos"):
        with pytest.raises(ConfigError):
            translate(profile, doc)
    cfg["nxos-ssh-vrf-source"][0]["source-interface"] = "Ethernet1/0"
    with pytest.raises(ConfigError):
        validate(doc)


@pytest.mark.parametrize(
    "operand",
    [
        "mgmt0 vrf",
        "mgmt0 vrf all",
        "Loopback1024",
        "Ethernet1",
        "Vlan4095",
        "Vlan0",
        "mgmt0 vrf BLUE\nip ssh source-interface loopback1 vrf BLUE",
        "mgmt0\nip ssh source-interface Ethernet1/1",
        "mgmt1",
        "Ethernet0/0",
        "mgmt0 vrf BLUE extra",
        "Ethernet1/1 vrf ../foo",
        "Serial0/0",
    ],
)
def test_nexus_rejects_invalid_bindings(operand):
    with pytest.raises(ConfigError):
        parse("nxos", "ip ssh source-interface " + operand)


@pytest.mark.parametrize(
    "platform,source,reason",
    [
        ("ios", "ip scp server enable", "file-service-exposure-and-authorization-review-required"),
        ("nxos", "feature scp-server", "file-service-exposure-and-authorization-review-required"),
        ("nxos", "ip ssh source-interface mgmt0", "ssh-source-address-and-vrf-review-required"),
        (
            "iosxe",
            "archive\n path flash:/backup\n maximum 8",
            "configuration-history-storage-and-access-review-required",
        ),
        (
            "ios",
            'event manager applet UP\n event syslog pattern "ABCD"\n action 1 syslog msg "Check port"',
            "eem-syslog-matching-and-feedback-review-required",
        ),
        (
            "iosxr",
            "interface Bundle-Ether42\n bfd mode ietf\n bfd address-family ipv4 fast-detect",
            "xr-bfd-member-links-timers-and-peer-review-required",
        ),
        (
            "vyos",
            "set service tftp-server directory /config/bootfiles\nset service tftp-server listen-address 192.0.2.1",
            "file-service-exposure-and-authorization-review-required",
        ),
    ],
)
def test_exact_readback_still_requires_review(platform, source, reason):
    result = check_device(platform, source, readback=source)
    assert result.comparison == "identical"
    assert reason in result.candidate.issues
    assert not result.passed_offline_checks


@pytest.mark.parametrize(
    ("platform", "case_id", "issue", "complement"),
    [
        *[
            (
                "iosxe_sdwan",
                "iosxe-sdwan-ospfv3-ipv6-" + suffix,
                "interface-ospfv3-process",
                f"router ospfv3 {pid}\n router-id 192.0.2.{pid}\n",
            )
            for pid, suffix in enumerate(
                ("interface-timers", "broadcast-priority", "retransmit"), 1
            )
        ],
        (
            "vyos",
            "vyos-tftp-vrf-ipv6-port",
            "tftp-vrf",
            "set vrf name MGMT table 1001\nset interfaces ethernet eth0 vrf MGMT\nset interfaces ethernet eth0 address 2001:db8::1/64\n",
        ),
        (
            "iosxr",
            "iosxr-file-source-if",
            "tftp-source-interface",
            "interface HundredGigE0/0/0/3\n ipv4 address 192.0.2.1 255.255.255.252\n!\n",
        ),
        (
            "nxos",
            "nxos-ssh-source-management",
            "nxos-ssh-source-interface",
            "interface mgmt0\n ip address 192.0.2.1/24\n",
        ),
        (
            "nxos",
            "nxos-ssh-client-mgmt-vrf",
            "interface-vrf",
            "vrf context management\n",
        ),
    ],
)
def test_references_resolve_only_after_assembly(platform, case_id, issue, complement):
    import json
    from pathlib import Path

    cases = json.loads(
        (Path(__file__).parents[2] / "fixtures" / "research" / f"{platform}.json").read_text()
    )
    native = next(row["native"] for row in cases if row["id"] == case_id)
    fragment = parse(platform, native)
    assert [r.code for r in check_references(fragment)] == [issue]
    assembled = merge(fragment, parse(platform, complement))
    assert not check_references(assembled)
    assert parse(platform, translate(platform, assembled)) == assembled


@pytest.mark.parametrize("seconds", [1, 45, 60, 120])
def test_iosxe_ssh_authentication_timer_is_independent_of_version(seconds):
    command = f"ip ssh time-out {seconds}\n"
    doc = parse("iosxe", command)
    assert doc[ROOT]["system"]["config"] == {"iosxe-ssh-timeout-seconds": seconds}
    assert translate("iosxe", doc) == command
    combined = parse("iosxe", command + "ip ssh version 2\n")
    assert translate("iosxe", combined) == "ip ssh version 2\n" + command
    assert parse("iosxe", translate("iosxe", combined)) == combined


@pytest.mark.parametrize(
    "suffix", ["0", "-1", "01", "121", "true", "1.0", "45 2", "45\nip ssh time-out 60"]
)
def test_iosxe_ssh_invalid_timeout(suffix):
    with pytest.raises(ConfigError):
        parse("iosxe", f"ip ssh time-out {suffix}\n")


@pytest.mark.parametrize("value", [0, 121, True, "45"])
def test_iosxe_ssh_invalid_model(value):
    with pytest.raises(ConfigError):
        validate({ROOT: {"system": {"config": {"iosxe-ssh-timeout-seconds": value}}}})


@pytest.mark.parametrize(
    "platform", ["ios", "iosxe_sdwan", "iosxr", "nxos", "eos", "sonic", "vyos"]
)
def test_iosxe_timer_does_not_silently_transfer_to_another_os(platform):
    with pytest.raises(ConfigError):
        translate(platform, parse("iosxe", "ip ssh time-out 45\n"))
