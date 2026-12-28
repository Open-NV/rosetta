"""Check both Ethernet handoff types for every ordered RIPv2 partner pair.

The endpoints reuse the checked-in synthetic configurations. These comparisons
exercise the offline checker only. They do not run or simulate a routing peer.
"""

import json
from functools import cache
from itertools import product
from pathlib import Path

import pytest

from opennv_rosetta.extranet import check_extranet

ROOT = Path(__file__).parents[2]
PROFILES = ("ios", "iosxe", "iosxr", "vyos", "nxos")


@cache
def endpoint(profile, tagged, left):
    """Keep the source dialect and assign independent local and remote prefixes."""
    suffix = "-tagged" if tagged else ""
    if profile == "nxos":
        folder = ROOT / "docs/examples/extranet-nxos"
        agreement = folder / "agreement.json"
        source = folder / "right.cfg"
    elif profile == "iosxr":
        folder = ROOT / "docs/examples/extranet-xr"
        agreement = folder / f"agreement{suffix}.json"
        source = folder / f"iosxr{suffix}.cfg"
    elif profile == "vyos":
        folder = ROOT / f"docs/examples/extranet-vyos{suffix}"
        agreement = folder / "agreement.json"
        source = folder / "vyos.set"
    else:
        folder = ROOT / "fixtures/devices/extranet"
        if tagged:
            folder /= "tagged"
        agreement = folder / "agreement.json"
        source = folder / f"{profile}.cfg"

    end = json.loads(agreement.read_text())["left" if profile == "ios" else "right"]
    assert end["platform"] == profile
    native = source.read_text()
    export = "198.51.100.0/24" if left else "203.0.113.0/24"
    if end["export"] != [export]:
        native = (
            native.replace("198.51.100.", "SWAP.")
            .replace("203.0.113.", "198.51.100.")
            .replace("SWAP.", "203.0.113.")
        )
    address = "192.0.2.1" if left else "192.0.2.2"
    native = native.replace(end["address"].split("/")[0], address)
    if left:
        # The extra filtered LAN in the untagged VyOS examples must stay local.
        native = native.replace("198.19.0.", "198.19.1.")
    return {**end, "address": address + "/30", "export": [export]}, native


def changes(profile, tagged, left, text):
    """Mutate one partner only while keeping the independent agreement fixed."""
    peer_prefix = "203.0.113.0/24" if left else "198.51.100.0/24"
    yield "unagreed-import", text.replace(peer_prefix, "198.18.10.0/24")
    if profile == "nxos":
        # IPv4 RIP on NX-OS does not offer a version-1 mode.
        yield "inactive-process", text.replace("feature rip\n", "")
    else:
        yield (
            "wrong-version",
            text.replace("receive version 2", "receive version 1").replace(
                "receive version '2'", "receive version '1'"
            ),
        )
    yield (
        "missing-lan-guard",
        "".join(
            line
            for line in text.splitlines(keepends=True)
            if "route-policy BLOCK in" not in line
            and "ip rip route-filter prefix-list RIP-LOCAL-BLOCK in" not in line
            and not ("distribute-list" in line and "RIP-LOCAL-BLOCK" in line)
        ),
    )
    yield "unknown-command", text.rstrip() + "\nunsupported-extranet-command\n"
    yield "wrong-transit", text.replace("192.0.2.1" if left else "192.0.2.2", "192.0.2.5")
    if tagged:
        yield "wrong-tag", text.replace("217", "218")
    if profile == "vyos":
        yield "short-expiry", text.replace("timeout '180'", "timeout '5'")
        yield "slow-updates", text.replace("update '30'", "update '61'")


def cases():
    for a, b, tagged in product(PROFILES, PROFILES, (False, True)):
        if tagged and "nxos" in (a, b):
            continue
        left, ltext = endpoint(a, tagged, True)
        right, rtext = endpoint(b, tagged, False)
        agreement = json.dumps({"left": left, "right": right})
        name = f"{a}-{b}-" + ("vlan217" if tagged else "untagged")
        yield pytest.param(agreement, ltext, rtext, None, id=f"{name}-original")
        yield pytest.param(
            agreement,
            ltext.replace("\n", "\r\n"),
            rtext.replace("\n", "\r\n"),
            None,
            id=f"{name}-crlf",
        )
        for side, profile, text in [("left", a, ltext), ("right", b, rtext)]:
            for change, modified in changes(profile, tagged, side == "left", text):
                assert modified.strip() != text.strip(), (name, side, change)
                sender = (modified, rtext) if side == "left" else (ltext, modified)
                # A slow sender puts the other router's timeout at risk.
                affected = side
                if change == "slow-updates":
                    affected = "right" if side == "left" else "left"
                yield pytest.param(agreement, *sender, affected, id=f"{name}-{side}-{change}")


@pytest.mark.parametrize("agreement,left,right,affected", tuple(cases()))
def test_ethernet_rip_partner_pair(agreement, left, right, affected):
    result = check_extranet(agreement, left, right)
    if affected is None:
        assert result.passed_agreement_checks and not result.issues
    else:
        assert not result.passed_agreement_checks
        assert any(code.startswith(affected + "-") for code in result.issues), result.issues
