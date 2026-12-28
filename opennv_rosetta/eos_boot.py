"""Declarative EOS boot-config controls with local image paths only."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"eos"}

_IMAGE = re.compile(r"(?:flash|usb1|file):/?[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*\.swi")
_SPEEDS = {1200, 2400, 4800, 9600, 19200, 38400, 57600, 115200}


def _image(value: object) -> str:
    if not isinstance(value, str) or not _IMAGE.fullmatch(value):
        raise ConfigError("Expected a local EOS .swi image path")
    if any(part in {".", ".."} for part in value.split(":", 1)[1].split("/")):
        raise ConfigError("EOS image path traversal is unsupported")
    return value


def validate(data: dict) -> None:
    if not isinstance(data, dict) or data.get("profile") != "eos":
        raise ConfigError("EOS boot settings require the EOS profile")
    if set(data) - {"profile", "system-image", "console-speed"}:
        raise ConfigError("Unsupported EOS boot setting")
    if len(data) == 1:
        raise ConfigError("Empty EOS boot projection")
    if "system-image" in data:
        _image(data["system-image"])
    if "console-speed" in data:
        speed = data["console-speed"]
        if type(speed) is not int or speed not in _SPEEDS:
            raise ConfigError("Unsupported EOS console baud rate")


class Projection:
    def __init__(self, platform: str):
        self.platform = platform
        self.image: str | None = None
        self.console_speed: int | None = None

    def consume(self, stmt) -> bool:
        if self.platform != "eos":
            return False
        command = stmt.command
        if stmt.parents:
            if command.startswith(("boot ", "no boot ", "default boot ")):
                raise ConfigError("EOS boot settings must be in global configuration")
            return False
        if command.startswith(("boot ", "no boot ", "default boot ")):
            match = re.fullmatch(r"boot system (\S+)", command)
            if match:
                if self.image is not None:
                    raise ConfigError("Duplicate EOS boot system selection")
                self.image = _image(match[1])
                return True
            match = re.fullmatch(r"boot console speed ([1-9][0-9]{3,5})", command)
            if match:
                if self.console_speed is not None:
                    raise ConfigError("Duplicate EOS boot console speed")
                speed = int(match[1])
                if speed not in _SPEEDS:
                    raise ConfigError("Unsupported EOS console baud rate")
                self.console_speed = speed
                return True
            raise ConfigError("Unsupported or secret-bearing EOS boot command")
        return False

    def data(self) -> dict | None:
        if self.image is None and self.console_speed is None:
            return None
        data = {"profile": "eos"}
        if self.image is not None:
            data["system-image"] = self.image
        if self.console_speed is not None:
            data["console-speed"] = self.console_speed
        validate(data)
        return data


def render(profile: str, data: dict) -> str:
    validate(data)
    if profile != "eos":
        raise ConfigError("EOS boot settings require the EOS profile")
    lines = []
    if "system-image" in data:
        lines.append(f"boot system {data['system-image']}")
    if "console-speed" in data:
        lines.append(f"boot console speed {data['console-speed']}")
    return "\n".join(lines) + "\n"


def parse_boot_config(text: str) -> dict:
    """Parse a restricted boot-config text value without reading or writing a file."""
    if not isinstance(text, str):
        raise ConfigError("boot-config input must be text")
    data = {"profile": "eos"}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.count("=") != 1:
            raise ConfigError("Invalid boot-config assignment")
        key, value = line.split("=", 1)
        if key == "SWI" and "system-image" not in data:
            image = _image(value)
            # boot-config uses the canonical slash after the device name.
            device, path = image.split(":", 1)
            data["system-image"] = device + ":/" + path.lstrip("/")
        elif key == "CONSOLESPEED" and "console-speed" not in data:
            if not re.fullmatch(r"[1-9][0-9]{3,5}", value):
                raise ConfigError("Invalid boot-config console speed")
            data["console-speed"] = int(value)
        else:
            raise ConfigError("Unsupported or secret-bearing boot-config key")
    validate(data)
    return data


def render_boot_config(data: dict) -> str:
    """Render only supported, nonsecret boot-config assignments."""
    validate(data)
    lines = []
    if "system-image" in data:
        device, path = data["system-image"].split(":", 1)
        lines.append(f"SWI={device}:/{path.lstrip('/')}")
    if "console-speed" in data:
        lines.append(f"CONSOLESPEED={data['console-speed']}")
    return "\n".join(lines) + ("\n" if lines else "")
