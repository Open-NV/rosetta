"""Check pinned upstream OSPF template output separately from CONFIG_DB readback."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

SPEC = json.loads(Path(__file__).with_name("ospf-templates.json").read_text())
PREFIX = "https://raw.githubusercontent.com/sonic-net/sonic-buildimage"


def prepare(cache):
    """Fetch the fixed, reviewed upstream templates before starting a guest."""
    target = cache / "ospfd"
    target.mkdir(mode=0o700)
    revision = SPEC["revision"]
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Expected pinned commit")
    for name, digest in SPEC["templates"].items():
        if not re.fullmatch(r"ospfd\.conf(?:\.db\.[a-z_]+)?\.j2", name):
            raise ValueError("Unexpected template name")
        url = f"{PREFIX}/{revision}/src/sonic-frr-mgmt-framework/templates/ospfd/{name}"
        data = subprocess.run(
            ["curl", "--proto", "=https", "-fsS", "--max-time", "30", "--retry", "2", url],
            capture_output=True,
            timeout=100,
            check=True,
        ).stdout
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Upstream template did not match pinned hash")
        (target / name).write_bytes(data)


def check_render(case, output, *, portable=False):
    # A complete match is required. Never export unrecognized command text.
    lines = [
        " ".join(row.split())
        for row in output.splitlines()
        if row.strip() and not row.lstrip().startswith("!")
    ]
    spec = SPEC["portable_cases" if portable else "cases"][case]
    known = set(spec["expected"])
    if spec.get("hazard") == "passive-presence":
        known.add("passive-interface default")
    if set(lines) - known:
        return {"status": "unrecognized", "line_count": len(lines)}
    expected = spec["expected"]

    def sections(sequence):
        sections = {}
        for line in sequence:
            if line.startswith("router ospf vrf "):
                if line in sections:
                    return None
                sections[line] = []
                block = sections[line]
            elif sections:
                block.append(line)
            else:
                return None
        return sections

    match = lines == expected
    if spec.get("hazard") == "vrf-scope":
        # Redis does not guarantee router iteration order. Keep commands
        # within each instance in the observed order and retain duplicates.
        match = sections(lines) == sections(expected)
    return {"status": "match" if match else "mismatch", "lines": lines}


def scope_render(expected, output):
    """Allow reviewed examples only. Canonicalize independent router blocks, never their bodies."""
    lines = [
        " ".join(row.split())
        for row in output.splitlines()
        if row.strip() and not row.lstrip().startswith("!")
    ]
    routers = expected["routers"]
    boundary = 2 * len(routers)
    actual = [lines[i : i + 2] for i in range(0, boundary, 2)]
    if sorted(actual) != sorted(routers) or lines[boundary:] != expected["interface"]:
        return {"status": "unrecognized", "line_count": len(lines)}
    return {"status": "recognized", "routers": actual, "interface": lines[boundary:]}


def compare_scope(cache):
    """Treat identical output for distinct inputs as a qualification failure."""
    pairs = {}
    for kind, cases in SPEC["scope_pairs"].items():
        if len(cases) != 2:
            raise ValueError("Expected a pair of inputs")
        results = {}
        for case, expected in cases.items():
            path = cache / f"{case}.ospf"
            if not path.is_file() or (cache / f"{case}.error").exists():
                results[case] = {"status": "render-failed"}
            else:
                results[case] = scope_render(expected, path.read_text())
        status = "unverified"
        if all(r["status"] == "recognized" for r in results.values()):
            left, right = results.values()
            if sorted(left["routers"]) == sorted(right["routers"]):
                status = (
                    "indistinguishable" if left["interface"] == right["interface"] else "distinct"
                )
        pairs[kind] = {"status": status, "cases": results}
    return {
        "revision": SPEC["revision"],
        "command": "sonic-cfggen -d -T /tmp/ospfd -t /tmp/ospfd/ospfd.conf.j2",
        "pairs": pairs,
    }


def summarize(cache, *, portable=False):
    results = {}
    for case in SPEC["portable_cases" if portable else "cases"]:
        path = cache / f"{case}.ospf"
        if not path.is_file() or (cache / f"{case}.error").exists():
            results[case] = {"status": "render-failed"}
            continue
        results[case] = check_render(case, path.read_text(), portable=portable)
    report = {
        "revision": SPEC["revision"],
        "command": "sonic-cfggen -d -T /tmp/ospfd -t /tmp/ospfd/ospfd.conf.j2",
        "cases": results,
    }
    filename = "ospf-portable-render.json" if portable else "ospf-render.json"
    with (cache / filename).open("x") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    failed = sum(r["status"] != "match" for r in results.values())
    print(f"Compared {len(results)} OSPF template outputs. {failed} require review.")
    return 1 if failed else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "summarize"))
    parser.add_argument("cache", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--scope", action="store_true")
    group.add_argument("--portable", action="store_true")
    args = parser.parse_args()
    if args.mode == "prepare":
        prepare(args.cache)
        ids = (
            [case for pair in SPEC["scope_pairs"].values() for case in pair]
            if args.scope
            else SPEC["portable_cases" if args.portable else "cases"]
        )
        (args.cache / "ospf-ids").write_text("\n".join(ids) + "\n")
    elif args.scope:
        result = compare_scope(args.cache)
        with (args.cache / "ospf-scope.json").open("x") as handle:
            json.dump(result, handle, indent=2)
            handle.write("\n")
        for kind, pair in result["pairs"].items():
            print(kind, pair["status"])
        raise SystemExit(
            int(any(pair["status"] != "distinct" for pair in result["pairs"].values()))
        )
    else:
        raise SystemExit(summarize(args.cache, portable=args.portable))
