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
PROFILES = ("ios", "iosxe", "iosxr", "vyos", "nxos", "eos")


@cache
def endpoint(profile, tagged, left, peer):
    """Keep the source dialect and assign independent local and remote prefixes."""
    suffix = "-tagged" if tagged else ""
    if profile == "eos":
        folder = ROOT / "docs/examples/extranet-eos"
        agreement = folder / f"agreement{suffix}.json"
        source = folder / f"eos{suffix}.cfg"
    elif profile == "nxos":
        folder = ROOT / "docs/examples/extranet-nxos"
        agreement = folder / f"agreement{suffix}.json"
        source = folder / f"right{suffix}.cfg"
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
    if profile == "eos":
        export = export.replace(".0/24", ".1/32")
    if end["export"] != [export]:
        native = (
            native.replace("198.51.100.", "SWAP.")
            .replace("203.0.113.", "198.51.100.")
            .replace("SWAP.", "203.0.113.")
        )
    if peer == "eos":
        target = "203.0.113.0/24" if left else "198.51.100.0/24"
        native = native.replace(target, target.replace(".0/24", ".1/32"))
    address = "192.0.2.1" if left else "192.0.2.2"
    native = native.replace(end["address"].split("/")[0], address)
    if left:
        # The extra filtered LAN in the untagged VyOS examples must stay local.
        native = native.replace("198.19.0.", "198.19.1.")
    return {**end, "address": address + "/30", "export": [export]}, native


def changes(profile, tagged, left, text, peer_prefix):
    """Mutate one partner only while keeping the independent agreement fixed."""
    yield "unagreed-import", text.replace(peer_prefix, "198.18.10.0/24")
    if profile == "nxos":
        # IPv4 RIP on NX-OS does not offer a version-1 mode.
        yield "inactive-process", text.replace("feature rip\n", "")
    elif profile == "eos":
        yield "inactive-process", text.removesuffix(" no shutdown\n") + " shutdown\n"
        yield "short-expiry", text.replace("timers 30 180", "timers 30 5")
        yield "slow-updates", text.replace("timers 30 180", "timers 61 180")
    else:
        yield (
            "wrong-version",
            text.replace("receive version 2", "receive version 1").replace(
                "receive version '2'", "receive version '1'"
            ),
        )
    yield (
        "missing-import-map" if profile == "eos" else "missing-lan-guard",
        "".join(
            line
            for line in text.splitlines(keepends=True)
            if "route-policy BLOCK in" not in line
            and "distribute-list in route-map" not in line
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
        left, ltext = endpoint(a, tagged, True, b)
        right, rtext = endpoint(b, tagged, False, a)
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
            (import_prefix,) = (right if side == "left" else left)["export"]
            for change, modified in changes(profile, tagged, side == "left", text, import_prefix):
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


def point_to_point(profile, tagged, left, peer):
    end, native = endpoint(profile, tagged, left, peer)
    original = end["address"].split("/")[0]
    local = "192.0.2.10" if left else "192.0.2.11"
    candidate = native.replace(original + "/30", local + "/31").replace(
        original + " 255.255.255.252", local + " 255.255.255.254"
    )
    if profile in {"vyos", "eos"}:
        candidate = candidate.replace("192.0.2.0/30", "192.0.2.10/31")
    assert candidate != native
    return {**end, "address": local + "/31"}, candidate


@pytest.mark.parametrize("a,b,tagged", tuple(product(PROFILES, PROFILES, (False, True))))
def test_point_to_point_ethernet_masks_and_duplicate_endpoint(a, b, tagged):
    left, ltext = point_to_point(a, tagged, True, b)
    right, rtext = point_to_point(b, tagged, False, a)
    agreement = json.dumps({"left": left, "right": right})
    result = check_extranet(agreement, ltext, rtext)
    assert result.passed_agreement_checks and not result.issues
    for replacement in ("192.0.2.10", "192.0.2.12"):
        modified = rtext.replace("192.0.2.11", replacement)
        assert modified != rtext
        failure = check_extranet(agreement, ltext, modified)
        assert not failure.passed_agreement_checks and any(
            c.startswith("right-") for c in failure.issues
        )


def sonic_endpoint(tagged, point_link, left, peer):
    folder = ROOT / "docs/examples/extranet-sonic"
    suffix = "-tagged" if tagged else ""
    end = json.loads((folder / f"agreement{suffix}.json").read_text())["right"]
    db = (folder / f"config_db{suffix}.json").read_text()
    frr = (folder / f"frr{suffix}.conf").read_text()
    if left:
        end["export"] = ["198.51.100.0/24"]
        db = db.replace("203.0.113.1/24", "198.51.100.1/24")
        frr = (
            frr.replace("198.51.100.", "SWAP.")
            .replace("203.0.113.", "198.51.100.")
            .replace("SWAP.", "203.0.113.")
        )
    if peer == "eos":
        prefix = "203.0.113.0/24" if left else "198.51.100.0/24"
        frr = frr.replace(prefix, prefix.replace(".0/24", ".1/32"))
    if point_link:
        addr = "192.0.2.10/31" if left else "192.0.2.11/31"
    else:
        addr = "192.0.2.1/30" if left else "192.0.2.2/30"
    return {**end, "address": addr}, db.replace(end["address"], addr), frr


@pytest.mark.parametrize(
    "peer,tagged,point_link", tuple(product((*PROFILES, "sonic"), (False, True), (False, True)))
)
def test_sonic_split_configuration_in_both_directions(peer, tagged, point_link):
    right, rtext, rfrr = sonic_endpoint(tagged, point_link, False, peer)
    if peer == "sonic":
        left, ltext, lfrr = sonic_endpoint(tagged, point_link, True, "sonic")
    else:
        factory = point_to_point if point_link else endpoint
        left, ltext = factory(peer, tagged, True, "sonic")
        lfrr = None
    agreement = json.dumps({"left": left, "right": right})
    forward = check_extranet(agreement, ltext, rtext, left_frr=lfrr, right_frr=rfrr)
    reverse = check_extranet(
        json.dumps({"left": right, "right": left}), rtext, ltext, left_frr=rfrr, right_frr=lfrr
    )
    assert forward.passed_agreement_checks, forward.issues
    assert reverse.passed_agreement_checks, reverse.issues
    for invalid in (left["address"], "192.0.2.13/31" if point_link else "192.0.2.5/30"):
        data = rtext.replace(right["address"], invalid)
        assert data != rtext
        result = check_extranet(agreement, ltext, data, left_frr=lfrr, right_frr=rfrr)
        assert (
            not result.passed_agreement_checks
            and "right-handoff-address-or-port-mismatch" in result.issues
        )
    broken = rfrr.replace("in Ethernet4", "out Ethernet4")
    assert broken != rfrr
    result = check_extranet(agreement, ltext, rtext, left_frr=lfrr, right_frr=broken)
    assert not result.passed_agreement_checks and all(i.startswith("right-") for i in result.issues)
