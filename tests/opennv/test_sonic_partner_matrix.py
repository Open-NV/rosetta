"""Generate offline controls from both fixed partner policies and compare the live readbacks."""

import hashlib
import json
from itertools import product
from pathlib import Path

from lab.sonic.rip.partner import guest
from opennv_rosetta.frr_rip import parse_frr_rip, render_frr_rip
from opennv_rosetta.model import ConfigError


def sweep():
    base = Path(__file__).resolve().parents[2]
    root = base / "lab/sonic/rip/partner"
    captures = base / "fixtures/captures/sonic/rip/partner"
    cases = [(root / f"partner-{name}.cfg").read_text() for name in "ab"]
    running = [(captures / f"partner-{name}.cfg").read_text() for name in "ab"]
    lists = [s.splitlines()[:4] for s in cases]
    first, second = ("router rip" + cases[0].split("router rip", 1)[1]).split("!\n")
    ports = ["Ethernet0", "eth0.341", "PortChannel5", "bond4.4094"]
    models = set()
    digest = hashlib.sha256()
    summary = dict(
        inputs=0,
        crlf=0,
        unsupported_rejected=0,
        dangling_rejected=0,
        capture_matches=0,
        capture_mismatches=0,
    )
    # Each list independently chooses A or B and permit or deny.
    for choices in product(range(4), repeat=4):
        entries = [
            lists[n % 2][i].replace("permit", "deny" if n >= 2 else "permit")
            for i, n in enumerate(choices)
        ]
        for port, explicit, reverse in product(ports, [True, False], [False, True]):
            text = (
                "\n".join(entries)
                + "\n"
                + "!\n".join((second, first) if reverse else (first, second))
            )
            text = text.replace("Ethernet0", port)
            if not explicit:
                text = text.replace(" timers basic 5 40 20\n", "")
            model = parse_frr_rip(text)
            assert len(model.prefix_lists) == 4
            assert tuple(s.kind for s in model.protocols) == (
                ("ripng", "rip") if reverse else ("rip", "ripng")
            )
            assert all(s.timers == ((5, 40, 20) if explicit else None) for s in model.protocols)
            for i, entry in enumerate(model.prefix_lists):
                native = entries[i].split()
                assert (entry.family, entry.name) == (("ipv4" if i < 2 else "ipv6"), native[2])
                (route,) = entry.entries
                assert (route.sequence, route.action, route.prefix) == (10, native[5], native[6])
            for section in model.protocols:
                assert section.networks == (port, "Ethernet4")
                assert [(f.interface, f.direction, f.prefix_list) for f in section.filters] == [
                    (port, "in", "PARTNER-IN"),
                    (port, "out", "PARTNER-OUT"),
                ]
            canonical = render_frr_rip(model)
            assert model not in models
            models.add(model)
            assert parse_frr_rip(canonical) == model
            digest.update(canonical.encode("ascii") + b"\0")
            summary["inputs"] += 1
            assert parse_frr_rip(text.replace("\n", "\r\n")) == model
            summary["crlf"] += 1
            for field, bad in [
                ("unsupported_rejected", text + " unsupported-policy\n"),
                (
                    "dangling_rejected",
                    text.replace("prefix PARTNER-IN in ", "prefix ABSENT in ", 1),
                ),
            ]:
                try:
                    parse_frr_rip(bad)
                except ConfigError:
                    summary[field] += 1
                else:
                    raise AssertionError((field, choices, port, explicit, reverse))
            for index, readback in enumerate(running):
                expected = choices == (index,) * 4 and port == ports[0] and explicit
                try:
                    captured = guest.project(readback, text)
                except ValueError:
                    assert not expected
                    summary["capture_mismatches"] += 1
                else:
                    assert expected and captured == readback
                    summary["capture_matches"] += 1
    summary.update(unique_models=len(models), canonical_sha256=digest.hexdigest(), live=False)
    return summary


def test_independent_partner_policies_and_stale_readbacks():
    report = sweep()
    # For each capture, only the same input and reversed protocol order match.
    assert report == {
        "inputs": 4096,
        "unique_models": 4096,
        "crlf": 4096,
        "unsupported_rejected": 4096,
        "dangling_rejected": 4096,
        "capture_matches": 4,
        "capture_mismatches": 8188,
        "canonical_sha256": "2b2e8af015b68db964a9f1a0ca3e6c6dc166eedfe2ba6d1c0d1b00401b7c8dda",
        "live": False,
    }


if __name__ == "__main__":
    print(json.dumps(sweep(), indent=2))
