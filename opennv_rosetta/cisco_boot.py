"""Strict local IOS, autonomous IOS XE, and NX-OS boot-variable subset."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"ios", "iosxe", "nxos"}
KEY = "cisco-boot"
_LOCAL = re.compile(r"(flash0|bootflash): *(.+)")


def _require(condition: bool, message: str = "Invalid or unsupported Cisco boot variable") -> None:
    if not condition:
        raise ConfigError(message)


def _local_path(profile: str, value: object) -> str:
    _require(isinstance(value, str), "Cisco boot variable must use a local flash filesystem path")
    match = _LOCAL.fullmatch(value)
    _require(match is not None, "Cisco boot variable must use a local flash filesystem path")
    filesystem, relative = match.groups()
    expected_fs = {"ios": "flash0", "iosxe": "bootflash", "nxos": "bootflash"}[profile]
    _require(filesystem == expected_fs, "Boot filesystem does not match the selected Cisco profile")
    segments = relative.split("/")
    _require(
        all(
            segment not in {"", ".", ".."} and re.fullmatch(r"[A-Za-z0-9_.-]+", segment)
            for segment in segments
        ),
        "Invalid local boot image path",
    )
    image = segments[-1]
    _require(len(image) > 4, "Expected a local image name")
    if profile == "ios":
        _require(image.lower().endswith(".bin"), "IOS boot variable must name a .bin image")
    elif profile == "iosxe":
        _require(
            image.lower().endswith(".bin") or image == "packages.conf",
            "IOS XE boot variable must name a .bin image or packages.conf",
        )
    else:
        _require(image.lower().endswith(".bin"), "NX-OS boot variable must name a .bin image")
    return filesystem + ":" + relative


_SCOPES = {"unspecified": "", "both": " sup-1 sup-2", "sup-1": " sup-1", "sup-2": " sup-2"}


def _register_scope(seen, scope):
    _require(isinstance(scope, str) and scope in _SCOPES)
    targets = {"sup-1", "sup-2"} if scope in {"both", "unspecified"} else {scope}
    _require(seen.isdisjoint(targets), "Overlapping NX-OS boot supervisor selection")
    seen.update(targets)


class Projection:
    def __init__(self, profile: str):
        _require(
            isinstance(profile, str) and profile in PROFILES,
            "Cisco boot variables require IOS, autonomous IOS XE, or NX-OS",
        )
        self.profile = profile
        self.entries: list[dict] = []
        self.supervisors = set()
        self._seen: set[tuple[str | None, str]] = set()

    def consume(self, statement) -> bool:
        command, parents = statement.command, statement.parents
        if parents:
            return False
        if self.profile in {"ios", "iosxe"}:
            if not command.startswith("boot system"):
                return False
            match = re.fullmatch(r"boot system ((?:flash0|bootflash): *\S+)", command)
            _require(
                match is not None, "Only one local image path is supported per boot system line"
            )
            path = _local_path(self.profile, match[1])
            key = (None, path)
            _require(key not in self._seen, "Repeated Cisco boot image declaration")
            self._seen.add(key)
            self.entries.append({"order": len(self.entries) + 1, "path": path})
            return True
        if not command.startswith("boot nxos"):
            return False
        match = re.fullmatch(r"boot nxos (\S+)( sup-1 sup-2| sup-[12])?", command)
        _require(match is not None, "Unsupported NX-OS supervisor scope")
        path = _local_path(self.profile, match[1])
        supervisor = next(key for key, value in _SCOPES.items() if value == (match[2] or ""))
        _register_scope(self.supervisors, supervisor)
        self.entries.append(
            {
                "order": len(self.entries) + 1,
                "path": path,
                "supervisor": supervisor,
            }
        )
        return True

    def data(self) -> dict | None:
        if not self.entries:
            return None
        data = {"profile": self.profile, "boot-entry": list(self.entries)}
        validate(data)
        return data


def validate(data: dict) -> None:
    _require(
        isinstance(data, dict)
        and set(data) == {"profile", "boot-entry"}
        and isinstance(data["profile"], str)
        and data["profile"] in PROFILES
        and isinstance(data["boot-entry"], list)
        and bool(data["boot-entry"]),
    )
    seen_path_scope = set()
    seen_supervisor = set()
    for expected_order, row in enumerate(data["boot-entry"], 1):
        _require(isinstance(row, dict))
        expected_fields = {"order", "path"}
        if data["profile"] == "nxos":
            expected_fields.add("supervisor")
        _require(
            set(row) == expected_fields
            and type(row["order"]) is int
            and row["order"] == expected_order,
            "Boot entries must retain their ordered sequence",
        )
        path = _local_path(data["profile"], row["path"])
        _require(path == row["path"] and expected_order <= 65535)
        supervisor = row.get("supervisor")
        if data["profile"] == "nxos":
            _register_scope(seen_supervisor, supervisor)
        else:
            _require(
                "supervisor" not in row,
                "IOS and IOS XE boot entries do not use NX-OS supervisor scope",
            )
        scope_key = (supervisor, path)
        _require(scope_key not in seen_path_scope, "Repeated boot image declaration")
        seen_path_scope.add(scope_key)


def render(profile: str, data: dict) -> str:
    validate(data)
    _require(profile == data["profile"], "Cisco boot data requires its source profile")
    lines = []
    for row in data["boot-entry"]:
        if profile in {"ios", "iosxe"}:
            path = row["path"]
            if profile == "ios":
                filesystem, image = path.split(":", 1)
                lines.append(f"boot system {filesystem}: {image}\n")
            else:
                lines.append(f"boot system {path}\n")
        else:
            lines.append(f"boot nxos {row['path']}{_SCOPES[row['supervisor']]}\n")
    return "".join(lines)
