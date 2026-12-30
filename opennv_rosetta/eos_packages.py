"""Offline EOS package-repository and disabled KVM declaration projection."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from .model import ConfigError, text_value

PROFILES = {"eos"}
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_HOST = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?")
_IMAGE = re.compile(r"(?:flash|file):/?[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*\.(?:qcow2|img)")


def _fail(message="Invalid EOS package or guest configuration"):
    raise ConfigError(message)


def _name(value):
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        _fail("Invalid EOS repository or virtual-machine name")
    return value


def _url(value):
    if (
        not isinstance(value, str)
        or len(value) > 2048
        or any(ord(c) < 33 or ord(c) > 126 for c in value)
    ):
        _fail("Invalid EOS repository URL")
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError:
        _fail("Invalid EOS repository URL")
    if (
        parsed.scheme != "https"
        or not parsed.netloc
        or parsed.username is not None
        or parsed.password is not None
        or "?" in value
        or "#" in value
        or not value.startswith("https://")
        or "@" in parsed.netloc
        or not re.fullmatch(
            r"[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?(?::[0-9]{1,5})?", parsed.netloc
        )
        or not parsed.hostname
        or not _HOST.fullmatch(parsed.hostname)
        or any(
            not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in parsed.hostname.split(".")
        )
        or (port is not None and not 1 <= port <= 65535)
    ):
        _fail("Only credential-free HTTPS repository URLs are supported")
    if "%" in parsed.path or any(part in {".", ".."} for part in parsed.path.split("/")):
        _fail("EOS repository URL path traversal is unsupported")
    if not re.fullmatch(r"/[A-Za-z0-9._~/-]*", parsed.path):
        _fail("Unsupported character in EOS repository URL path")
    return value


def _image(value):
    if not isinstance(value, str) or not _IMAGE.fullmatch(value):
        _fail("Expected a local EOS QCOW2 or IMG disk image")
    path = value.split(":", 1)[1]
    if path.startswith("//") or any(part in {".", ".."} for part in path.split("/")):
        _fail("EOS disk-image path traversal is unsupported")
    return value


def validate(data):
    if not isinstance(data, dict) or set(data) - {"profile", "repository", "virtual-machine"}:
        _fail("Unsupported EOS package or guest data shape")
    if data.get("profile") != "eos":
        _fail("EOS package and guest data require the EOS profile")
    repositories = data.get("repository", [])
    if not isinstance(repositories, list):
        _fail("EOS repositories must be a list")
    seen_repos = set()
    forms = set()
    for row in repositories:
        if (
            not isinstance(row, dict)
            or set(row) - {"name", "url", "description", "syntax", "type"}
            or "name" not in row
            or ("syntax" in row and row["syntax"] != "nested")
            or ("type" in row and row["type"] != "yum")
            or ("syntax" not in row and ("url" not in row or "type" in row))
        ):
            _fail("Invalid EOS repository record")
        name = _name(row["name"])
        if name in seen_repos:
            _fail("Duplicate EOS package repository")
        seen_repos.add(name)
        forms.add(row.get("syntax"))
        if len(forms) > 1:
            _fail("Do not mix global and nested repository declarations")
        if "url" in row:
            _url(row["url"])
        if "description" in row and (
            not isinstance(row["description"], str)
            or not 1 <= len(row["description"]) <= 240
            or any(ord(c) < 32 or ord(c) > 126 or c == '"' for c in row["description"])
        ):
            _fail("Invalid EOS repository description")
        if "description" in row:
            text_value(row["description"])
    machines = data.get("virtual-machine", [])
    if not isinstance(machines, list):
        _fail("EOS virtual machines must be a list")
    seen_machines = set()
    for row in machines:
        if not isinstance(row, dict) or set(row) != {
            "name",
            "disk-image",
            "image-format",
            "memory-size",
        }:
            _fail("Only a disk-image, format, and memory KVM declaration is modeled")
        name = _name(row["name"])
        if name in seen_machines:
            _fail("Duplicate EOS virtual-machine declaration")
        seen_machines.add(name)
        _image(row["disk-image"])
        if row["image-format"] != "qcow2":
            _fail("Only the documented qcow2 guest image format is supported")
        size = row["memory-size"]
        if (
            not isinstance(size, str)
            or not re.fullmatch(r"[1-9][0-9]{0,12}", size)
            or int(size) > 2**40
        ):
            _fail("EOS guest memory-size must be a positive byte count at most 1 TiB")
    if not repositories and not machines:
        _fail("Empty EOS package projection")
    return data


class Projection:
    """Consume repository declarations and disabled KVM settings only."""

    def __init__(self, platform: str):
        self.platform = platform
        self.repositories = []
        self._repository_names = set()
        self.nested = False
        self.machines = {}

    def consume(self, stmt) -> bool:
        if self.platform != "eos":
            return False
        line, parents = stmt.command, stmt.parents
        if parents and parents[0] == "management package":
            if not self.nested:
                _fail("Missing package configuration header")
            if len(parents) == 1:
                match = re.fullmatch(r"repository (\S+)", line)
                if not match:
                    _fail("Expected a named package repository")
                name = _name(match[1])
                if name in self._repository_names:
                    _fail("Duplicate EOS package repository")
                self._repository_names.add(name)
                self.repositories.append({"name": name, "syntax": "nested"})
                return True
            if (
                len(parents) != 2
                or not self.repositories
                or parents[1] != "repository " + self.repositories[-1]["name"]
            ):
                _fail("Missing or invalid repository parent")
            row = self.repositories[-1]
            key, _, value = line.partition(" ")
            if key not in {"description", "url", "type"} or key in row or not value:
                _fail("Duplicate or unsupported EOS package repository setting")
            row[key] = value
            return True
        if not parents:
            if line == "management package":
                if self.nested or self.repositories:
                    _fail("Repeated or mixed package configuration")
                self.nested = True
                return True
            if line.startswith(
                ("management package repository", "no management package repository")
            ):
                match = re.fullmatch(
                    r'management package repository (\S+)(?: description "([^"\r\n]{1,240})")? type url (\S+)',
                    line,
                )
                if not match or self.nested:
                    _fail("Unsupported or destructive EOS package repository command")
                name, description, url = match.groups()
                name = _name(name)
                if name in self._repository_names:
                    _fail("Duplicate EOS package repository")
                row = {"name": name, "url": _url(url)}
                if description is not None:
                    row["description"] = description
                self._repository_names.add(name)
                self.repositories.append(row)
                return True
            if line.startswith("virtual-machine "):
                match = re.fullmatch(r"virtual-machine (\S+)", line)
                if not match:
                    _fail("Unsupported or destructive EOS virtual-machine command")
                name = _name(match[1])
                if name in self.machines:
                    _fail("Duplicate EOS virtual-machine declaration")
                row = {"name": name}
                self.machines[name] = row
                return True
            if line.startswith(("no virtual-machine", "default virtual-machine")):
                _fail("EOS virtual-machine deletion/default commands are not candidates")
            return False
        if len(parents) == 1 and parents[0].startswith("virtual-machine "):
            match = re.fullmatch(r"virtual-machine (\S+)", parents[0])
            if not match or match[1] not in self.machines:
                _fail("Malformed EOS virtual-machine context")
            row = self.machines[match[1]]
            if line.startswith("disk-image "):
                parsed = re.fullmatch(r"disk-image (\S+) image-format (\S+)", line)
                if not parsed or "disk-image" in row:
                    _fail("Unsupported or duplicate EOS disk-image setting")
                row["disk-image"] = _image(parsed[1])
                row["image-format"] = parsed[2]
                return True
            if line.startswith("memory-size "):
                parsed = re.fullmatch(r"memory-size ([0-9]+)", line)
                if not parsed or "memory-size" in row:
                    _fail("Unsupported or duplicate EOS memory-size setting")
                row["memory-size"] = parsed[1]
                return True
            # The only other commonly actionable command is `enable`; fail closed
            # on every command in this modeled VM context to keep activation out.
            _fail("Unsupported EOS virtual-machine command (activation is forbidden)")
        if parents and parents[0].startswith("virtual-machine "):
            _fail("Unsupported nested EOS virtual-machine configuration")
        return False

    def data(self):
        if self.nested and not self.repositories:
            _fail("Expected at least one named repository")
        if not self.repositories and not self.machines:
            return None
        data = {"profile": "eos"}
        if self.repositories:
            data["repository"] = self.repositories
        if self.machines:
            data["virtual-machine"] = list(self.machines.values())
        validate(data)
        return data


def render(profile: str, data: dict) -> str:
    if profile != "eos":
        _fail("EOS package and guest data require the EOS profile")
    validate(data)
    lines = []
    for row in data.get("repository", []):
        if row.get("syntax") == "nested":
            if not lines:
                lines.append("management package")
            lines.append(f"   repository {row['name']}")
            for key in ("type", "url", "description"):
                if key in row:
                    lines.append(f"      {key} {row[key]}")
            continue
        description = f' description "{row["description"]}"' if "description" in row else ""
        lines.append(
            f"management package repository {row['name']}{description} type url {row['url']}"
        )
    for row in data.get("virtual-machine", []):
        lines.extend(
            (
                f"virtual-machine {row['name']}",
                f"   disk-image {row['disk-image']} image-format {row['image-format']}",
                f"   memory-size {row['memory-size']}",
            )
        )
    return "\n".join(lines) + "\n"
