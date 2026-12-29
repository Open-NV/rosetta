"""Offline multi-peer MED checks for the installed Rosetta wheel.

Run from the source root. No configuration is sent to a lab.
The default uses 128 synthetic neighbors from the documentation address block.
Each neighbor gets a dedicated export policy. Tests use the same builder with a smaller peer count.
"""

import argparse
import hashlib
import json
from pathlib import Path

from opennv_rosetta import ROOT, check_device, parse, translate
from opennv_rosetta.references import check_references

SOURCE = Path(__file__).resolve().parents[1] / "fixtures/devices/route-metrics"
DEFAULT_COUNT = 128
PROFILES = ("ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "eos", "sonic", "vyos")


def peer(i):
    return f"192.0.2.{i + 1}"


def name(i):
    return f"EXPORT-{i:04d}"


def metric(i):
    return 65535 + 13 * i


def cap(i):
    return 200 + 7 * i


def input_for(p, count, change="", *, prefix_limits=False):
    """Clone the profile-specific example, preserving address-family and VRF boundaries."""
    if type(count) is not int or not 2 <= count <= 253:
        raise ValueError("Expected 2 to 253 IPv4 neighbors")
    mutations = (
        {"", "cap", "swap-caps", "swap"} if prefix_limits else {"", "med", "swap", "unresolved"}
    )
    if change not in mutations:
        raise ValueError("Unknown mutation")
    directory = SOURCE.with_name("prefix-limits") if prefix_limits else SOURCE
    native = (directory / (p + {"sonic": ".json", "vyos": ".set"}.get(p, ".cfg"))).read_text()
    ids = range(1, count + 1)

    def expand(fragment, i, binding=False):
        j = i
        if binding:
            if change == "swap":
                j = {1: count, count: 1}.get(i, i)
            if change == "unresolved" and i == count:
                j = count + 1
        text = fragment.replace("192.0.2.2", peer(i)).replace("LAB-EXPORT", name(j))
        if prefix_limits and binding:
            owner = {1: count, count: 1}.get(i, i) if change == "swap-caps" else i
            budget = cap(owner) + int(change == "cap" and i == count)
            text = (
                text.replace("maximum-prefix 200", f"maximum-prefix {budget}")
                .replace("maximum-routes 200", f"maximum-routes {budget}")
                .replace('"max_prefix_limit": "200"', f'"max_prefix_limit": "{budget}"')
            )
        amount = str(metric(i) + int(change == "med" and i == count))
        return (
            text.replace("set metric 75", "set metric " + amount)
            .replace("set med 75", "set med " + amount)
            .replace('"set_med": "75"', '"set_med": "' + amount + '"')
        )

    if p == "sonic":
        data = json.loads(native)
        for table, fields in data.items():
            if table != "BGP_GLOBALS":
                data[table] = {
                    key: row
                    for i in ids
                    for key, row in json.loads(
                        expand(json.dumps(fields), i, table == "BGP_NEIGHBOR_AF")
                    ).items()
                }
        return json.dumps(data)
    if p == "vyos":
        marker = "set protocols bgp system-as 64512\n"
    elif p == "iosxe_sdwan":
        marker = "router bgp 64512\n address-family ipv4 vrf 10\n"
    else:
        marker = "router bgp 64512\n"
    defs, attached = native.split(marker)
    head = ""
    if p == "iosxe_sdwan":
        head, tail = defs.split("ip prefix-list ", 1)
        defs = "ip prefix-list " + tail
    combined = head + "".join(expand(defs, i) for i in ids) + marker
    if p == "iosxe":
        pre, family = attached.split(" address-family ipv4 unicast\n")
        actions, close = family.split(" exit-address-family\n")
        assert not close
        return (
            combined
            + "".join(expand(pre, i) for i in ids)
            + " address-family ipv4 unicast\n"
            + "".join(expand(actions, i, True) for i in ids)
            + " exit-address-family\n"
        )
    return combined + "".join(expand(attached, i, True) for i in ids)


def projection(p, root):
    if p == "sonic":
        values = {
            r["name"]: r["sonic-actions"]["med"]
            for r in root["sonic-redistribution"]["route-map-statement"]
        }
        policy = {r["address"]: r["route-map-out"] for r in root["sonic-bgp"]["session-family"]}
        return values, policy
    defs = root["routing-policy"]
    bgp = root["routing"]["bgp"]
    if p == "iosxr":
        values = {r["name"]: r["set-med"]["value"] for r in defs["route-policy"]}
    else:
        values = {r["name"]: r["statement"][0]["set-metric"]["value"] for r in defs["route-map"]}
    if p == "vyos":
        policy = {
            r["address"]: r["vyos-af-policy"][0]["name"]
            for r in root["vyos-bgp-policy"]["neighbor"]
        }
    elif p == "iosxe":
        policy = {r["address"]: r["config"]["route-map-out"] for r in bgp["afi-safi"][0]["peer"]}
    elif p == "iosxe_sdwan":
        assert bgp["vrf-afi-safi"][0]["vrf"] == "10"
        policy = {
            r["address"]: r["config"]["route-map-out"] for r in bgp["vrf-afi-safi"][0]["neighbor"]
        }
    elif p in ("ios", "eos"):
        policy = {
            r["address"]: r["config"]["peer-controls"]["route-map-out"] for r in bgp["neighbor"]
        }
    else:
        key = "route-policy-out" if p == "iosxr" else "route-map-out"
        policy = {r["address"]: r["neighbor-afi-safi"][0]["config"][key] for r in bgp["neighbor"]}
    return values, policy


def verify(p, count=DEFAULT_COUNT):
    """Catch changes even if both attachments still have valid named targets."""
    base = input_for(p, count)
    model = parse(p, base)
    assert not check_references(model)
    assert model == parse(p, translate(p, model))
    values, bindings = projection(p, model[ROOT])
    assert values == {name(i): metric(i) for i in range(1, count + 1)}
    assert bindings == {peer(i): name(i) for i in range(1, count + 1)}
    digests = {"base": hashlib.sha256(base.encode()).hexdigest()}
    for mode in ("swap", "unresolved", "med"):
        new = input_for(p, count, mode)
        changed = parse(p, new)
        assert len(check_references(changed)) == int(mode == "unresolved")
        amounts, targets = projection(p, changed[ROOT])
        expect_values, expect_bindings = values.copy(), bindings.copy()
        if mode == "med":
            expect_values[name(count)] += 1
        elif mode == "swap":
            expect_bindings[peer(1)], expect_bindings[peer(count)] = name(count), name(1)
        else:
            expect_bindings[peer(count)] = name(count + 1)
        assert amounts == expect_values and targets == expect_bindings
        assert check_device(p, base, readback=new).comparison == "different"
        digests[mode] = hashlib.sha256(new.encode()).hexdigest()
    assert len(set(digests.values())) == 4
    return dict(
        profile=p, neighbors=len(bindings), policies=len(values), detected=3, sha256=digests
    )


def verify_limits(p, count=DEFAULT_COUNT):
    """Verify a peer-by-peer budget, including a swap that preserves all totals."""
    base = input_for(p, count, prefix_limits=True)
    model = parse(p, base)
    assert not check_references(model)
    assert model == parse(p, translate(p, model))
    values, bindings = projection(p, model[ROOT])
    assert values == {name(i): metric(i) for i in range(1, count + 1)}
    assert bindings == {peer(i): name(i) for i in range(1, count + 1)}
    expected = {peer(i): cap(i) for i in range(1, count + 1)}
    assert limits(p, model[ROOT]) == expected
    digests = {"base": hashlib.sha256(base.encode()).hexdigest()}
    for mutation in ("cap", "swap-caps", "swap"):
        text = input_for(p, count, mutation, prefix_limits=True)
        changed = parse(p, text)
        assert not check_references(changed)
        assert changed == parse(p, translate(p, changed))
        # The two end peers still have valid named export targets in all cases.
        amounts, targets = projection(p, changed[ROOT])
        expect_targets = bindings.copy()
        expect_caps = expected.copy()
        if mutation == "cap":
            expect_caps[peer(count)] += 1
        elif mutation == "swap-caps":
            expect_caps[peer(1)], expect_caps[peer(count)] = cap(count), cap(1)
        else:
            expect_targets[peer(1)], expect_targets[peer(count)] = name(count), name(1)
        assert amounts == values and targets == expect_targets
        assert limits(p, changed[ROOT]) == expect_caps
        assert check_device(p, base, readback=text).comparison == "different"
        digests[mutation] = hashlib.sha256(text.encode()).hexdigest()
    assert len(set(digests.values())) == 4
    return dict(
        profile=p,
        neighbors=count,
        policies=len(values),
        limits=len(expected),
        detected=3,
        sha256=digests,
    )


def limits(p, root):
    """Read receive limits from the expected native scope only."""
    bgp = root["routing"]["bgp"]
    if p == "sonic":
        rows = root["sonic-bgp"]["session-family"]
        assert all(
            r["vrf"] == "default"
            and r["family"] == "ipv4-unicast"
            and r["restart-seconds"] == 300
            and r["warning-only"] is False
            for r in rows
        )
        return {r["address"]: r["maximum-prefix"] for r in rows}
    if p in ("iosxe", "iosxe_sdwan"):
        (family,) = bgp["afi-safi" if p == "iosxe" else "vrf-afi-safi"]
        assert family["name"] == "ipv4-unicast"
        if p == "iosxe_sdwan":
            assert family["vrf"] == "10"
        rows = family["peer" if p == "iosxe" else "neighbor"]
    else:
        rows = bgp["neighbor"]
    result = {}
    for row in rows:
        target = row
        if p in ("nxos", "iosxr", "vyos"):
            (target,) = row["neighbor-afi-safi"]
            assert target["name"] == "ipv4-unicast"
        opts = target["config"]["peer-controls"]
        assert opts["profile"] == p
        if p == "vyos":
            assert opts["maximum-prefix-out"] == 40
        else:
            assert opts["threshold-percent"] == 90
            if p in ("nxos", "iosxr", "iosxe"):
                assert opts["discard-excess"] is True
            elif p == "eos":
                assert opts["warning-only"] is True
            else:
                assert opts["restart-minutes"] == 5
        result[row["address"]] = opts["maximum-prefix"]
    return result


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without Python optimization to enable the checks")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--prefix-limits",
        action="store_true",
        help="Check independent receive limits and policy bindings",
    )
    check = verify_limits if parser.parse_args().prefix_limits else verify
    print(
        json.dumps({"scope": "synthetic offline", "rows": [check(p) for p in PROFILES]}, indent=2)
    )
