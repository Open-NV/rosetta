"""Profile-bound Ethernet descriptor counts in VyOS set commands."""

import re

from .model import ConfigError

PROFILES = {"vyos"}


class Projection:
    def __init__(self, profile):
        if profile not in PROFILES:
            raise ConfigError("VyOS ring settings require the VyOS profile")
        self.rows = {}

    def consume(self, statement):
        fields = statement.fields
        if (
            len(fields) != 7
            or fields[:3] != ("set", "interfaces", "ethernet")
            or fields[4] != "ring-buffer"
        ):
            return False
        name, direction, value = fields[3], fields[5], fields[6]
        if direction not in ("rx", "tx") or not re.fullmatch(r"[0-9]{2,5}", value):
            raise ConfigError("Invalid VyOS ring direction or size")
        row = self.rows.setdefault(name, {"interface": name})
        if direction in row:
            raise ConfigError("Duplicate ring direction")
        row[direction] = int(value)
        return True

    def data(self):
        if not self.rows:
            return None
        return {"profile": "vyos", "vyos-ring-buffer": list(self.rows.values())}


def validate(data: dict) -> None:
    if (
        not isinstance(data, dict)
        or set(data) != {"profile", "vyos-ring-buffer"}
        or data.get("profile") != "vyos"
        or not isinstance(data.get("vyos-ring-buffer"), list)
        or not data["vyos-ring-buffer"]
    ):
        raise ConfigError("Invalid VyOS ring data")
    seen = set()
    for row in data["vyos-ring-buffer"]:
        if not isinstance(row, dict) or set(row) not in (
            {"interface", "rx"},
            {"interface", "tx"},
            {"interface", "rx", "tx"},
        ):
            raise ConfigError("Invalid Ethernet ring row")
        if not isinstance(row["interface"], str) or not re.fullmatch(
            r"eth[0-9]+", row["interface"]
        ):
            raise ConfigError("Invalid Ethernet interface")
        for direction in ("rx", "tx"):
            if direction in row and (
                type(row[direction]) is not int or not 80 <= row[direction] <= 16384
            ):
                raise ConfigError("Invalid ring size")
        if row["interface"] in seen:
            raise ConfigError("Duplicate ring interface")
        seen.add(row["interface"])


def render(profile, data: dict) -> str:
    if profile != "vyos":
        raise ConfigError("VyOS ring settings require the VyOS profile")
    validate(data)
    lines = []
    for row in data["vyos-ring-buffer"]:
        for direction in ("rx", "tx"):
            if direction in row:
                lines.append(
                    f"set interfaces ethernet {row['interface']} ring-buffer "
                    f"{direction} {row[direction]}"
                )
    return "\n".join(lines) + "\n"
