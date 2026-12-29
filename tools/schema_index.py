"""Index upstream configuration surfaces. Run only for intentional source refreshes."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from pyang import context, error, repository

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".lab-cache/sources"
OUT = ROOT / "inventory/schema"
CISCO = ("YangModels/yang", "2827d0dae8946b7e3248cd4fc1db63e672229215")
# Each path is relative to the pinned commit, never a floating branch.
SOURCES = {
    "iosxe": (*CISCO, "vendor/cisco/xe/17151", "Cisco-IOS-XE-*.yang"),
    "iosxe_sdwan": (*CISCO, "vendor/cisco/xe/cedge/1721", "Cisco-IOS-XE-*.yang"),
    "iosxr": (*CISCO, "vendor/cisco/xr/2421", "Cisco-IOS-XR-*-cfg.yang"),
    "nxos": (*CISCO, "vendor/cisco/nx/10.4-4", "Cisco-NX-OS-device.yang"),
    "sonic": (
        "sonic-net/sonic-buildimage",
        "07b0b1a0c25ee58a97959932c46ac11afcce4982",
        "src/sonic-yang-models/yang-models",
        "sonic-*.yang",
    ),
    "eos": (
        "aristanetworks/yang",
        "86a18e7a72a3250c9052a4c7be641b27906e3a30",
        "EOS-4.35.0F",
        "pathreport.csv",
    ),
    "vyos": (
        "vyos/vyos-1x",
        "879ddc3b32f6bc39e50c897b29afe77f919a80dd",
        "interface-definitions",
        "*.xml.in",
    ),
}


def checkout(platform):
    repo, sha, folder, glob = SOURCES[platform]
    checkout = CACHE / repo.replace("/", "-")
    checkout.parent.mkdir(exist_ok=True, parents=True)

    def git(*args):
        return subprocess.check_output(["git", "-C", str(checkout), *args], text=True).strip()

    if not checkout.exists():
        checkout.mkdir()
        git("init", "-q")
        git("remote", "add", "origin", f"https://github.com/{repo}.git")
        git("config", "remote.origin.promisor", "true")
        git("config", "remote.origin.partialclonefilter", "blob:none")
        git("fetch", "--depth=1", "--filter=blob:none", "origin", sha)
        paths = sorted(
            {
                "/"
                + d
                + ("/" if g == "*.xml.in" else "/" + g if g == "pathreport.csv" else "/*.yang")
                for r, s, d, g in SOURCES.values()
                if r == repo and s == sha
            }
        )
        git("sparse-checkout", "set", "--no-cone", *paths)
        git("checkout", "--detach", sha)
    if git("rev-parse", "HEAD") != sha or git("status", "--porcelain"):
        raise ValueError(f"Expected a clean {repo} at {sha} in {checkout}")
    base = checkout / folder
    if not list(base.glob(glob)):
        raise ValueError(f"Missing {base}/{glob}")
    return base


def vyos(base, enums=None):
    @lru_cache(None)
    def expand(name):
        path = (base / name).resolve()
        if not path.is_relative_to(base):
            raise ValueError(f"Unexpected include {name}")
        return re.sub(r"#include\s+<([^>]+)>", lambda m: expand(m[1]), path.read_text())

    def walk(xml, parts):
        for node in xml:
            if node.tag not in {"node", "tagNode", "leafNode"}:
                continue
            current = parts + [node.attrib["name"]]
            if node.tag == "tagNode":
                current.append("{key}")
            if node.tag == "leafNode":
                kind = (
                    "flag"
                    if node.find("properties/valueless") is not None
                    else "multi"
                    if node.find("properties/multi") is not None
                    else "value"
                )
                if enums is not None:
                    # An alternation of literal tokens is a finite value set.
                    # Never interpret an upstream expression as executable code.
                    path = "/".join(current)
                    constraints = node.findall("properties/constraint")
                    options = None
                    if len(constraints) == 1 and len(constraints[0]) == 1:
                        pattern = constraints[0].findtext("regex", "").strip()
                        if re.fullmatch(r"\([a-zA-Z0-9_-]+(?:\|[a-zA-Z0-9_-]+)+\)", pattern):
                            options = set(pattern[1:-1].split("|"))
                    if path not in enums:
                        enums[path] = options
                    elif options is None:
                        enums[path] = None
                    elif enums[path] is not None:
                        enums[path].update(options)
                yield "/".join(current), kind
            for children in node.findall("children"):
                yield from walk(children, current)

    for src in sorted(base.glob("*.xml.in")):
        if src.name == "xml-component-version.xml.in":
            continue
        for path, kind in walk(ET.fromstring(expand(src.name)), []):
            yield src.name, path, kind


def eos(base):
    with (base / "pathreport.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            if row["ACCESS"] == "read+write":
                yield "pathreport.csv", row["PATH"], row["BUILT-IN-TYPE"] or row["NODE"]


def yang(base, platform, diagnostics):
    ctx = context.Context(repository.FileRepository(str(base), use_env=False))
    ctx.lax_xpath_checks = True
    modules = []
    for src in sorted(base.glob(SOURCES[platform][3])):
        if re.search(r"-(oper|events|rpc|actions|deviation)(-.*)?\.yang$", src.name):
            continue
        model = ctx.add_module(src.name, src.read_text())
        if model is None:
            raise ValueError(src.name)
        if model.keyword == "module":
            modules.append(model)
    ctx.validate()
    diagnostics.update(tag for _, tag, _ in ctx.errors if error.is_error(error.err_level(tag)))

    def walk(node, parts):
        for child in getattr(node, "i_children", []):
            if child.keyword in {"choice", "case"}:
                yield from walk(child, parts)
                continue
            if (
                child.keyword not in {"container", "list", "leaf", "leaf-list"}
                or not child.i_config
            ):
                continue
            path = parts + [child.arg]
            if child.keyword in {"leaf", "leaf-list"}:
                typ = child.search_one("type")
                yield Path(child.pos.ref).name, "/".join(path), typ.arg if typ else child.keyword
            else:
                yield from walk(child, path)

    for mod in modules:
        yield from walk(mod, [])


def write_vyos_paths(groups, enums):
    """Package paths, value arities and unambiguous finite choices for offline checks."""
    trie = {}
    for entries in groups.values():
        for path, kind in entries:
            node = trie
            for token in path.split("/"):
                node = node.setdefault("children", {}).setdefault(token, {})
            node["arity"] = sorted(set(node.get("arity", [])) | {kind})
            if enums.get(path):
                options = enums[path] - {"wireless", "wlan", "wwan"}
                if not options:
                    raise ValueError(f"No in-scope literal choices for {path}")
                node["choices"] = sorted(options)
    repo, revision, _, _ = SOURCES["vyos"]
    payload = {
        "provenance": {
            "index": "pinned extracted interface-definition path index",
            "index_row_count": sum(map(len, groups.values())),
            "model": repo,
            "revision": revision,
            "source_facts": [
                "configuration path tokens",
                "dynamic key positions",
                "leaf arity category",
                "literal alternatives from single regex constraints",
            ],
        },
        "trie": trie,
    }
    (ROOT / "opennv_rosetta/yang/vyos-paths.json").write_text(
        json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n"
    )


# Vendor modules may define an excluded medium even when a particular
# descendant has a generic name. Filter both the origin and each path before
# grouping, sampling, hashing or bundling the VyOS path checker.
_EXCLUDED_MEDIA = re.compile(
    r"(?:^|[-_./:])(?:pppoe|ppp|pagp|frame[-_]?relay|atm|hdlc|isdn|sonet|"
    r"cellular|dialer|multilink|hssi|[asv]?dsl(?:line|[12](?:plus|line)?)?|"
    r"shdsl|wwan|dot11radio|pptp)(?=$|[-_./:])",
    re.IGNORECASE,
)


def in_ethernet_scope(source: str, path: str) -> bool:
    if _EXCLUDED_MEDIA.search(source) or _EXCLUDED_MEDIA.search(path):
        return False
    # VyOS L2TP remote access carries PPP sessions. Preserve the distinct
    # Ethernet pseudowire interface definitions for L2TPv3.
    if source == "vpn_l2tp.xml.in" or path.startswith("vpn/l2tp/"):
        return False
    # The IOS XE interface alternatives are case-sensitive. Preserve console
    # control, certificate serial numbers and unrelated uses of "async".
    if source in {"Cisco-IOS-XE-serial.yang", "Cisco-IOS-XR-ciscosonetmib-cfg.yang"}:
        return False
    if {"Serial", "Serial-subinterface", "Async", "BRI", "POS", "E1", "T1"}.intersection(
        path.split("/")
    ):
        return False
    return not (
        path.startswith(("system/wireless/", "interfaces/wireless/"))
        or path.endswith("/interfaces/wireless")
    )


def index(platform, full=False):
    base = checkout(platform)
    repo, sha, folder, _ = SOURCES[platform]
    diagnostics = Counter()
    enums = {}
    rows = (
        vyos(base, enums)
        if platform == "vyos"
        else eos(base)
        if platform == "eos"
        else yang(base, platform, diagnostics)
    )
    groups = defaultdict(set)
    OUT.mkdir(parents=True, exist_ok=True)
    for source, path, kind in rows:
        if not in_ethernet_scope(source, path):
            continue
        parts = path.split("/")
        depth = (
            3
            if platform == "eos"
            else 2
            if platform in {"nxos", "iosxe", "iosxe_sdwan", "sonic", "vyos"}
            else 1
        )
        groups[source, "/".join(parts[:depth])].add((path, kind))
    if not groups:
        raise ValueError(f"No config paths found for {platform}")
    if platform == "vyos":
        write_vyos_paths(groups, enums)
    with (OUT / f"{platform}.csv").open("w", newline="") as fp:
        w = csv.writer(fp, lineterminator="\n")
        w.writerow(("source", "branch", "paths", "sample_path", "path_set_sha256"))
        for (source, branch), entries in sorted(groups.items()):
            lines = sorted(f"{path}\t{kind}\n" for path, kind in entries)
            digest = hashlib.sha256("".join(lines).encode()).hexdigest()
            w.writerow((source, branch, len(entries), min(entries)[0], digest))
    if full:
        with (CACHE / f"{platform}-paths.tsv").open("w") as fp:
            for (source, _), entries in sorted(groups.items()):
                for path, kind in sorted(entries):
                    fp.write(f"{source}\t{path}\t{kind}\n")
    record = {
        "platform": platform,
        "source": f"https://github.com/{repo}/tree/{sha}/{folder}",
        "branches": len(groups),
        "paths": sum(map(len, groups.values())),
        "source_files_contributing": len({src for src, _ in groups}),
        "pyang_error_counts": dict(sorted(diagnostics.items())),
    }
    (OUT / f"{platform}.json").write_text(json.dumps(record, indent=2) + "\n")
    print(record, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platforms", nargs="*")
    parser.add_argument(
        "--full",
        action="store_true",
        help="Also emit ignored per-leaf TSV files under .lab-cache/sources",
    )
    args = parser.parse_args()
    for platform in args.platforms or SOURCES:
        if platform not in SOURCES:
            parser.error(platform)
        # Bound peak memory by releasing the full schema tree after each platform.
        if len(args.platforms) == 1:
            index(platform, args.full)
        else:
            subprocess.run(
                [sys.executable, __file__, platform, *(["--full"] if args.full else [])], check=True
            )
