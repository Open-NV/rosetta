"""Bounded EOS management file-system mappings for documented NFS targets."""

from __future__ import annotations

import re

from .model import ConfigError
from .native import Statement

PROFILE = "eos"
PROFILES = {PROFILE}
KINDS = {"crash", "file", "flash"}
_PATH_PART = re.compile(r"[A-Za-z0-9_.-]{1,64}", re.ASCII)


def _fail(message="Invalid or unsupported EOS management file-system mapping"):
    raise ConfigError(message) from None


def _directory(value):
    if not isinstance(value, str) or not value.startswith("/") or len(value) > 255:
        _fail("NFS directory must be an explicit absolute path")
    parts = value.split("/")[1:]
    if not parts or any(
        part in ("", ".", "..") or not _PATH_PART.fullmatch(part) for part in parts
    ):
        _fail("NFS directory contains an unsupported or ambiguous path component")
    return value


def validate(data):
    if not isinstance(data, dict) or set(data) != {"profile", "nfs"} or data["profile"] != PROFILE:
        _fail("Expected one EOS NFS file-system mapping profile")
    nfs = data["nfs"]
    if not isinstance(nfs, dict) or not nfs or set(nfs) - KINDS:
        _fail("Expected at least one documented NFS target kind")
    for kind, target in nfs.items():
        if not isinstance(target, dict) or set(target) not in (
            {"directory"},
            {"directory-reference"},
        ):
            _fail("Each NFS target needs one explicit directory or unresolved reference")
        if "directory" in target:
            _directory(target["directory"])
        elif target["directory-reference"] != "unresolved":
            _fail("Only the explicit unresolved directory reference is modeled")
    return data


class Projection:
    """Consume only EOS management file-systems NFS target declarations."""

    def __init__(self, profile=PROFILE):
        if profile != PROFILE:
            _fail("EOS file-system profile mismatch")
        self.seen_header = False
        self.targets = {}

    def _target(self, line):
        words = line.split()
        if not words or words[0] != "nfs":
            _fail("Only documented NFS crash, file, or flash target declarations are modeled")
        index = 1
        found = {}
        while index < len(words):
            token = words[index]
            if token not in {"crash:", "file:", "flash:"}:
                _fail("Only documented NFS crash, file, or flash targets are modeled")
            kind = token[:-1]
            if kind in self.targets or kind in found:
                _fail("Duplicate EOS NFS target declaration")
            index += 1
            if index < len(words) and words[index] not in {"crash:", "file:", "flash:"}:
                found[kind] = {"directory": words[index]}
                index += 1
            else:
                found[kind] = {"directory-reference": "unresolved"}
        if not found:
            _fail("Expected at least one NFS target")
        self.targets.update(found)

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement):
            return False
        line, parents = statement.command, statement.parents
        if not parents and line == "management file-systems":
            if self.seen_header:
                _fail("Duplicate management file-systems header")
            self.seen_header = True
            return True
        if not parents and line.startswith("management file-systems nfs "):
            if self.seen_header:
                _fail("Do not mix inline and nested management file-systems declarations")
            self.seen_header = True
            self._target(line[len("management file-systems ") :])
            return True
        if parents == ("management file-systems",):
            self._target(line)
            return True
        if parents and parents[0] == "management file-systems":
            _fail("Unsupported nested management file-systems command")
        return False

    def data(self):
        if not self.seen_header and not self.targets:
            return None
        if not self.targets:
            _fail("management file-systems header has no NFS target")
        result = {"profile": PROFILE, "nfs": dict(self.targets)}
        validate(result)
        return result


def render(profile, data):
    if profile != PROFILE:
        _fail("EOS file-system profile mismatch")
    validate(data)
    lines = ["management file-systems"]
    for kind in ("crash", "file", "flash"):
        if kind not in data["nfs"]:
            continue
        target = data["nfs"][kind]
        value = target.get("directory")
        if value is None:
            lines.append(f" nfs {kind}:")
        else:
            lines.append(f" nfs {kind}: {value}")
    return "\n".join(lines) + "\n"
