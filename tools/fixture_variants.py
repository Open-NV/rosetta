"""Deterministic transport and presentation mutations of stored native inputs."""

from __future__ import annotations

import argparse
import json
import shlex
import sys
from pathlib import Path

from opennv_rosetta import PLATFORMS

ROOT = Path(__file__).resolve().parents[1] / "fixtures"


def cases():
    """Use checked-in expectations. Do not derive an oracle via the parser under test."""
    for profile in PLATFORMS:
        for source, baseline in (
            ("typed", None),
            ("research", "baseline"),
            ("hardware", "hardware-baseline"),
        ):
            inputs = json.loads((ROOT / source / (profile + ".json")).read_text())
            frozen = (
                json.loads((ROOT / baseline / (profile + ".json")).read_text())
                if baseline
                else None
            )
            for record in inputs:
                identifier = record["id"]
                expected = record["expected"] if frozen is None else frozen[identifier]["typed"]
                if expected is not None:
                    yield profile, source, identifier, record["native"], expected


def _presentations(profile, text):
    """Preserve values and the order of every CLI command and JSON array."""
    if profile == "sonic":
        payload = json.loads(text)
        yield "compact-json", json.dumps(payload, ensure_ascii=True, separators=(",", ":"))

        # CONFIG_DB tables and keyed rows are JSON objects. Array order is significant.
        def reverse(value):
            if isinstance(value, dict):
                return {k: reverse(v) for k, v in reversed(value.items())}
            if isinstance(value, list):
                return [reverse(v) for v in value]
            return value

        yield "reordered-json", json.dumps(reverse(payload), ensure_ascii=False, indent=4) + "\r\n"
        return
    lines = text.splitlines()
    yield "crlf", "\r\n".join(lines) + "\r\n"
    if profile == "vyos":
        # Requote tokens exactly once, preserving spaces and apostrophes inside values.
        yield (
            "shell-quoting",
            "\n".join(
                shlex.join(shlex.split(line, comments=False))
                if line.strip() and not line.lstrip().startswith("#")
                else line
                for line in lines
            ),
        )
        return
    # A banner is opaque data. Never reinterpret its indentation or lines as commands.
    if any(line.lstrip().startswith("banner ") for line in lines):
        yield "banner-framing", "\n" + "\n".join(lines)
    else:
        yield (
            "expanded-indent",
            "\n".join(" " * (len(line) - len(line.lstrip(" "))) + line for line in lines),
        )


def variants(profile, text):
    """Always emit two distinct presentations, even for preformatted inputs."""
    seen = {text}
    for style, native in _presentations(profile, text):
        if native in seen:
            if profile == "sonic":
                style = "json-spacing"
                native = json.dumps(json.loads(text), ensure_ascii=True)
            elif profile == "vyos":
                style = "leading-comment"
                native = "# synthetic partner edge\n" + native
            else:
                style = "cli-separator"
                native = "!\n" + native
            while native in seen:
                native = "\n" + native
        seen.add(native)
        yield style, native


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=PLATFORMS)
    parser.add_argument("collection", choices=["typed", "research", "hardware"])
    parser.add_argument("case_id")
    parser.add_argument("variant", nargs="?", help="Omit to list available variants")
    args = parser.parse_args()
    for profile, source, key, text, _ in cases():
        if (profile, source, key) != (args.platform, args.collection, args.case_id):
            continue
        options = dict(variants(profile, text))
        if args.variant is None:
            print(*options, sep="\n")
        elif args.variant in options:
            sys.stdout.buffer.write(options[args.variant].encode("utf-8"))
        else:
            parser.error("Unknown presentation for the selected case")
        return
    parser.error("Unknown case or no frozen typed result")


if __name__ == "__main__":
    main()
