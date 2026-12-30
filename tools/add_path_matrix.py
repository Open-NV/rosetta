"""Enumerate autonomous XE Add-Path settings offline, including incomplete intent.

The product of parser choices deliberately includes ineffective settings.
No router, peer or validation of an operational advertisement is implied.
"""

from __future__ import annotations

import hashlib
import json
from itertools import product

from opennv_rosetta import ROOT, parse, translate
from opennv_rosetta.bgp_paths import iosxe_add_path_review

FAMILIES = (("ipv4", "192.0.2.8"), ("ipv6", "2001:db8:8::8"))
ROLES = ((), ("send",), ("receive",), ("send", "receive"))
METHODS = tuple(product((False, True), (None, 2, 3), (False, True)))


def methods(triple, prefix):
    all_paths, number, group = triple
    fields = {}
    if number is not None:
        fields[prefix + "-best"] = number
    if group:
        fields[prefix + "-group-best"] = True
    if all_paths:
        fields[prefix + "-all"] = True
    return fields


def tokens(triple):
    all_paths, number, group = triple
    return " ".join(
        option
        for option in (
            "all" if all_paths else "",
            f"best {number}" if number else "",
            "group-best" if group else "",
        )
        if option
    )


def exercise(family, roles, peer_roles, choose, advertise):
    af, address = family
    lines = [
        "router bgp 64512",
        f" neighbor {address} remote-as 64513",
        f" address-family {af} unicast",
        f"  neighbor {address} activate",
    ]
    for command, options in (
        ("bgp additional-paths", " ".join(roles)),
        ("bgp additional-paths select", tokens(choose)),
        (f"neighbor {address} additional-paths", " ".join(peer_roles)),
        (f"neighbor {address} advertise additional-paths", tokens(advertise)),
    ):
        if options:
            lines.append(f"  {command} {options}")
    native = "\n".join([*lines, " exit-address-family", ""])
    model = parse("iosxe", native)
    (row,) = model[ROOT]["routing"]["bgp"]["afi-safi"]
    (peer,) = row["peer"]
    expected = {**dict.fromkeys(roles, True), **methods(choose, "select")}
    if expected:
        expected["profile"] = "iosxe"
    individual = {**dict.fromkeys(peer_roles, True), **methods(advertise, "advertise")}
    if (
        row["name"] != af + "-unicast"
        or peer["address"] != address
        or row.get("path-selection", {}) != expected
        or peer["config"].get("iosxe-add-paths", {}) != individual
    ):
        raise ValueError("Add-Path scope or value changed")
    # Independent oracle over the generation parameters. A capability
    # command on the peer replaces the family roles for that peer.
    expected_issues = set()
    if roles or peer_roles or any(advertise):
        expected_issues.add("iosxe-add-path-negotiation-and-advertisement-review-required")
    if roles and peer_roles and roles != peer_roles:
        expected_issues.add("iosxe-add-path-peer-capability-override")
    if any(advertise) and "send" not in (peer_roles or roles):
        expected_issues.add("iosxe-add-path-advertisement-without-explicit-send")
    if any(
        (wanted or 0) > (selected or 0) for wanted, selected in zip(advertise, choose, strict=True)
    ):
        expected_issues.add("iosxe-add-path-advertisement-outside-selection")
    if iosxe_add_path_review(row) != expected_issues:
        raise ValueError("Add-Path review changed")
    rendered = translate("iosxe", model)
    if parse("iosxe", rendered) != model:
        raise ValueError("Add-Path round trip changed the model")
    return native, rendered


def sweep():
    seen = set()
    inputs = hashlib.sha256()
    for params in product(FAMILIES, ROLES, ROLES, METHODS, METHODS):
        source, rendered = exercise(*params)
        inputs.update(source.encode("ascii"))
        inputs.update(b"\0")
        key = hashlib.sha256(rendered.encode("ascii")).digest()
        if key in seen:
            raise ValueError("Two input combinations generated one rendering")
        seen.add(key)
    return {"distinct_round_trips": len(seen), "input_sha256": inputs.hexdigest()}


if __name__ == "__main__":
    print(json.dumps(sweep(), indent=2))
