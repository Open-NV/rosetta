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


def check_render(case, output):
    # A complete match is required. Never export unrecognized command text.
    lines = [
        " ".join(row.split())
        for row in output.splitlines()
        if row.strip() and not row.lstrip().startswith("!")
    ]
    spec = SPEC["cases"][case]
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


def summarize(cache):
    results = {}
    for case in SPEC["cases"]:
        path = cache / f"{case}.ospf"
        if not path.is_file() or (cache / f"{case}.error").exists():
            results[case] = {"status": "render-failed"}
            continue
        results[case] = check_render(case, path.read_text())
    report = {
        "revision": SPEC["revision"],
        "command": "sonic-cfggen -d -T /tmp/ospfd -t /tmp/ospfd/ospfd.conf.j2",
        "cases": results,
    }
    with (cache / "ospf-render.json").open("x") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    failed = sum(r["status"] != "match" for r in results.values())
    print(f"Compared {len(results)} OSPF template outputs. {failed} require review.")
    return 1 if failed else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "summarize"))
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    if args.mode == "prepare":
        prepare(args.cache)
        (args.cache / "ospf-ids").write_text("\n".join(SPEC["cases"]) + "\n")
    else:
        raise SystemExit(summarize(args.cache))
