"""Passive non-handoff RIP ports must reject received routes explicitly."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, parse
from opennv_rosetta.extranet import check_extranet

REPO = Path(__file__).parents[2]


def _pairs():
    classic = REPO / "fixtures/devices/extranet"
    yield (
        "classic-untagged",
        (classic / "agreement.json").read_text(),
        (classic / "ios.cfg").read_text(),
        (classic / "iosxe.cfg").read_text(),
    )
    tagged = classic / "tagged"
    yield (
        "classic-tagged",
        (tagged / "agreement.json").read_text(),
        (tagged / "ios.cfg").read_text(),
        (tagged / "iosxe.cfg").read_text(),
    )
    vyos = REPO / "docs/examples/extranet-vyos"
    vyos_config = (vyos / "vyos.set").read_text()
    ios_vyos = vyos_config.replace(
        "set interfaces ethernet eth2 address '198.51.100.1/24'",
        "set interfaces ethernet eth2 address '203.0.113.1/24'",
    )
    ios_vyos = (
        ios_vyos.replace(
            "set policy prefix-list PARTNER-IN rule 10 prefix '203.0.113.0/24'",
            "set policy prefix-list PARTNER-IN rule 10 prefix '198.51.100.0/24'",
        )
        .replace(
            "set policy prefix-list PARTNER-OUT rule 10 prefix '198.51.100.0/24'",
            "set policy prefix-list PARTNER-OUT rule 10 prefix '203.0.113.0/24'",
        )
        .replace(
            "set protocols rip network '198.51.100.0/24'",
            "set protocols rip network '203.0.113.0/24'",
        )
    )
    ios_vyos_agreement = json.dumps(
        {
            "left": {
                "platform": "ios",
                "interface": "GigabitEthernet0/1",
                "address": "192.0.2.1/30",
                "export": ["198.51.100.0/24"],
            },
            "right": {
                "platform": "vyos",
                "interface": "eth0",
                "address": "192.0.2.2/30",
                "export": ["203.0.113.0/24"],
            },
        }
    )
    yield (
        "ios-vyos-untagged",
        ios_vyos_agreement,
        (classic / "ios.cfg").read_text(),
        ios_vyos,
    )
    for name, directory in (
        ("vyos-untagged", REPO / "docs/examples/extranet-vyos"),
        ("vyos-tagged", REPO / "docs/examples/extranet-vyos-tagged"),
    ):
        yield (
            name,
            (directory / "agreement.json").read_text(),
            (directory / "iosxe.cfg").read_text(),
            (directory / "vyos.set").read_text(),
        )
    tagged_vyos = REPO / "docs/examples/extranet-vyos-tagged"
    tagged_agreement = json.loads(
        (REPO / "fixtures/devices/extranet/tagged/agreement.json").read_text()
    )
    tagged_agreement["right"] = {
        "platform": "vyos",
        "interface": "eth0.217",
        "address": "192.0.2.2/30",
        "export": ["203.0.113.0/24"],
        "vlan": 217,
    }
    tagged_vyos_config = (tagged_vyos / "vyos.set").read_text()
    tagged_vyos_config = (
        tagged_vyos_config.replace(
            "set interfaces ethernet eth2 address '198.51.100.1/24'",
            "set interfaces ethernet eth2 address '203.0.113.1/24'",
        )
        .replace(
            "set policy prefix-list PARTNER-IN rule 10 prefix '203.0.113.0/24'",
            "set policy prefix-list PARTNER-IN rule 10 prefix '198.51.100.0/24'",
        )
        .replace(
            "set policy prefix-list PARTNER-OUT rule 10 prefix '198.51.100.0/24'",
            "set policy prefix-list PARTNER-OUT rule 10 prefix '203.0.113.0/24'",
        )
        .replace(
            "set protocols rip network '198.51.100.0/24'",
            "set protocols rip network '203.0.113.0/24'",
        )
    )
    yield (
        "ios-vyos-tagged",
        json.dumps(tagged_agreement),
        (REPO / "fixtures/devices/extranet/tagged/ios.cfg").read_text(),
        tagged_vyos_config,
    )


PAIRS = tuple(_pairs())


def _passive_lan_ports(agreement_text, platform, native):
    agreement = json.loads(agreement_text)
    partner = next(side for side in agreement.values() if side["platform"] == platform)
    model = parse(platform, native)[ROOT]
    parent = partner["interface"].split(".", 1)[0] if "vlan" in partner else None
    return tuple(
        row["name"]
        for row in model["interfaces"]["interface"]
        if row["name"] not in {partner["interface"], parent}
    )


def _check(name, agreement, left, right):
    result = check_extranet(agreement, left, right)
    assert not result.passed_agreement_checks, name
    assert result.issues, name


@pytest.mark.parametrize("name,agreement,left,right", PAIRS, ids=[row[0] for row in PAIRS])
def test_every_supported_pair_passes_with_local_receive_deny_filters(name, agreement, left, right):
    result = check_extranet(agreement, left, right)
    assert result.passed_agreement_checks, (name, result.issues)

    data = json.loads(agreement)
    for platform, native in ((data["left"]["platform"], left), (data["right"]["platform"], right)):
        if platform not in {"ios", "iosxe", "vyos"}:
            continue
        ports = _passive_lan_ports(agreement, platform, native)
        assert ports, (name, platform)
        for port in ports:
            if platform == "vyos":
                expected = (
                    f"set protocols rip distribute-list interface {port} "
                    "prefix-list in 'RIP-LOCAL-BLOCK'"
                )
            else:
                expected = f"distribute-list prefix RIP-LOCAL-BLOCK in {port}"
            assert expected in native, (name, platform, port)


@pytest.mark.parametrize("name,agreement,left,right", PAIRS, ids=[row[0] for row in PAIRS])
@pytest.mark.parametrize("target_side", ["left", "right"])
def test_removing_any_passive_lan_receive_filter_fails(name, agreement, left, right, target_side):
    data = json.loads(agreement)
    candidates = {"left": left, "right": right}
    platform = data[target_side]["platform"]
    if platform not in {"ios", "iosxe", "vyos"}:
        pytest.skip("This matrix side is the IOS XE or VyOS side only")
    ports = _passive_lan_ports(agreement, platform, candidates[target_side])
    assert ports, (name, target_side)
    for port in ports:
        if platform == "vyos":
            line = (
                f"set protocols rip distribute-list interface {port} "
                "prefix-list in 'RIP-LOCAL-BLOCK'\n"
            )
        else:
            line = f" distribute-list prefix RIP-LOCAL-BLOCK in {port}\n"
        assert line in candidates[target_side], (name, target_side, port)
        candidates[target_side] = candidates[target_side].replace(line, "", 1)
        _check(
            (name, target_side, port),
            agreement,
            candidates["left"],
            candidates["right"],
        )


@pytest.mark.parametrize("name,agreement,left,right", PAIRS, ids=[row[0] for row in PAIRS])
@pytest.mark.parametrize("target_side", ["left", "right"])
@pytest.mark.parametrize(
    "mutation",
    ["permit", "wrong-prefix", "partial-deny", "extra-permit", "wrong-interface", "missing-list"],
)
def test_local_receive_filter_drift_fails(name, agreement, left, right, target_side, mutation):
    data = json.loads(agreement)
    candidates = {"left": left, "right": right}
    platform = data[target_side]["platform"]
    if platform not in {"ios", "iosxe", "vyos"}:
        pytest.skip("This matrix side is the IOS XE or VyOS side only")
    ports = _passive_lan_ports(agreement, platform, candidates[target_side])
    assert ports, (name, target_side)
    port = ports[0]
    text = candidates[target_side]

    if platform == "vyos":
        command = (
            f"set protocols rip distribute-list interface {port} prefix-list in 'RIP-LOCAL-BLOCK'"
        )
        if mutation == "wrong-interface":
            partner = data[target_side]["interface"]
            text = text.replace(command, command.replace(port, partner), 1)
        elif mutation == "missing-list":
            text = text.replace("set policy prefix-list RIP-LOCAL-BLOCK ", "", 1)
        elif mutation == "permit":
            text = text.replace(
                "set policy prefix-list RIP-LOCAL-BLOCK rule 5 action 'deny'",
                "set policy prefix-list RIP-LOCAL-BLOCK rule 5 action 'permit'",
                1,
            )
        elif mutation == "wrong-prefix":
            text = text.replace(
                "set policy prefix-list RIP-LOCAL-BLOCK rule 5 prefix '0.0.0.0/0'",
                "set policy prefix-list RIP-LOCAL-BLOCK rule 5 prefix '203.0.113.0/24'",
                1,
            )
        elif mutation == "partial-deny":
            text = text.replace(
                "set policy prefix-list RIP-LOCAL-BLOCK rule 5 le '32'",
                "set policy prefix-list RIP-LOCAL-BLOCK rule 5 le '31'",
                1,
            )
        elif mutation == "extra-permit":
            text += (
                "set policy prefix-list RIP-LOCAL-BLOCK rule 10 action 'permit'\n"
                "set policy prefix-list RIP-LOCAL-BLOCK rule 10 prefix '10.0.0.0/8'\n"
            )
    else:
        command = f" distribute-list prefix RIP-LOCAL-BLOCK in {port}"
        if mutation == "wrong-interface":
            partner = data[target_side]["interface"]
            text = text.replace(command, command.replace(port, partner), 1)
        elif mutation == "missing-list":
            text = text.replace(
                "ip prefix-list RIP-LOCAL-BLOCK seq 5 deny 0.0.0.0/0 le 32\n",
                "",
                1,
            )
        elif mutation == "permit":
            text = text.replace(
                "ip prefix-list RIP-LOCAL-BLOCK seq 5 deny 0.0.0.0/0 le 32",
                "ip prefix-list RIP-LOCAL-BLOCK seq 5 permit 0.0.0.0/0 le 32",
                1,
            )
        elif mutation == "wrong-prefix":
            text = text.replace(
                "ip prefix-list RIP-LOCAL-BLOCK seq 5 deny 0.0.0.0/0 le 32",
                "ip prefix-list RIP-LOCAL-BLOCK seq 5 deny 203.0.113.0/24",
                1,
            )
        elif mutation == "partial-deny":
            text = text.replace(
                "ip prefix-list RIP-LOCAL-BLOCK seq 5 deny 0.0.0.0/0 le 32",
                "ip prefix-list RIP-LOCAL-BLOCK seq 5 deny 0.0.0.0/0 le 31",
                1,
            )
        elif mutation == "extra-permit":
            text += "ip prefix-list RIP-LOCAL-BLOCK seq 10 permit 10.0.0.0/8\n"
    assert command in candidates[target_side] or mutation != "wrong-interface"
    candidates[target_side] = text
    _check((name, target_side, mutation), agreement, candidates["left"], candidates["right"])


@pytest.mark.parametrize("name,agreement,left,right", PAIRS, ids=[row[0] for row in PAIRS])
@pytest.mark.parametrize("target_side", ["left", "right"])
def test_duplicate_or_conflicting_shared_deny_definitions_fail(
    name, agreement, left, right, target_side
):
    data = json.loads(agreement)
    candidates = {"left": left, "right": right}
    platform = data[target_side]["platform"]
    if platform not in {"ios", "iosxe", "vyos"}:
        pytest.skip("This matrix side is the IOS XE or VyOS side only")
    if platform == "vyos":
        conflict = (
            "set policy prefix-list RIP-LOCAL-BLOCK rule 10 action 'permit'\n"
            "set policy prefix-list RIP-LOCAL-BLOCK rule 10 prefix '0.0.0.0/0'\n"
            "set policy prefix-list RIP-LOCAL-BLOCK rule 10 le '32'\n"
        )
    else:
        conflict = "ip prefix-list RIP-LOCAL-BLOCK seq 10 permit 0.0.0.0/0 le 32\n"
    candidates[target_side] += conflict
    _check((name, target_side), agreement, candidates["left"], candidates["right"])
