"""Compare a complete EOS L2 forwarding detail table with configured selectors."""

import re
from collections import Counter

from . import eos_l2_forwarding
from .model import ROOT, ConfigError
from .parsers import parse

_BASE = frozenset(("bfd", "e-lmi", "isis", "lacp", "lldp", "macsec", "pause", "stp"))
_PORT = re.compile(r"(?:Ethernet|Et)([1-9][0-9]*(?:/(?:0|[1-9][0-9]*)){0,2}(?:\.[1-9][0-9]*)?)")
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,31}")


def _require(condition):
    if not condition:
        raise ConfigError("Expected a complete EOS L2 protocol forwarding detail table")


def read_table(text):
    """Require both tag columns for every protocol, including unused protocols."""
    _require(isinstance(text, str) and len(text) <= 65536 and text.isascii())
    _require(not re.search(r"[^\t\r\n -~]|\r(?!\n)", text))
    lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    _require(len(lines) >= 6)
    _require(lines[0] == "Tagging Types: T: tagged U: untagged")
    _require(lines[1] == "Actions: F: forward")
    _require(lines[2].count("BFD RFC-7130") == 1)
    protocols = lines[2].replace("BFD RFC-7130", "BFD").lower().split()
    _require(set(protocols) == _BASE and len(protocols) == len(_BASE))
    _require(lines[3].split() == ["Interface", "Profile"] + ["T", "U"] * len(protocols))
    _require(re.fullmatch(r"[- ]+", lines[4]) and lines[4].count("-") >= len(protocols) * 2)
    found = {}
    for line in lines[5:]:
        fields = line.split()
        _require(len(fields) == len(protocols) * 2 + 2)
        name, profile, *flags = fields
        match = _PORT.fullmatch(name)
        _require(match and _NAME.fullmatch(profile) and set(flags) <= {"F", "-"})
        interface = "Ethernet" + match[1]
        _require(interface not in found)
        found[interface] = (
            profile,
            {
                (protocol, tag)
                for i, protocol in enumerate(protocols)
                for j, tag in enumerate(("tagged", "untagged"))
                if flags[2 * i + j] == "F"
            },
        )
    return found


def _selectors(row):
    expected = set()
    for item in ({"protocol": "macsec", **row["macsec-frame"]}, *row.get("companion-frame", ())):
        _require(item["action"] == "forward")
        tags = ("tagged", "untagged") if item["tagging"] == "all" else (item["tagging"],)
        expected.update((item["protocol"], tag) for tag in tags)
    return expected


def check(config, detail):
    """Report differences without echoing interface names, profile names or input text."""
    data = parse("eos", config)[ROOT].get("eos-l2-forwarding")
    if not data:
        raise ConfigError("Expected EOS forwarding profiles with Ethernet bindings")
    definitions, bindings = eos_l2_forwarding.collections(data)
    targets = {item["name"]: _selectors(item) for item in definitions}
    requested = {row["interface"]: row["profile"] for row in bindings}
    observed = read_table(detail)
    differences = Counter()
    for port in requested.keys() - observed.keys():
        differences["missing-port"] += 1
    for port in observed.keys() - requested.keys():
        differences["unexpected-port"] += 1
    for port in requested.keys() & observed.keys():
        profile, selected = observed[port]
        name = requested[port]
        if profile != name:
            differences["different-profile"] += 1
        for protocol, tag in targets[name] - selected:
            differences[f"missing-{protocol}-{tag}"] += 1
        for protocol, tag in selected - targets[name]:
            differences[f"unexpected-{protocol}-{tag}"] += 1
    return {
        "matches": not differences,
        "expected_ports": len(requested),
        "observed_ports": len(observed),
        "differences": dict(sorted(differences.items())),
        "unverified": ["physical-frame-forwarding", "macsec-encryption", "tcam-allocation"],
    }
