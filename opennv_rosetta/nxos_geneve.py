"""NX-OS GENEVE hardware controls at global and analytics scope."""

from .model import ConfigError

PROFILES = {"nxos"}
_COMMAND = "geneve enable"


class Projection:
    def __init__(self, platform):
        if platform not in PROFILES:
            raise ConfigError("GENEVE hardware controls require NX-OS")
        self.settings = {"profile": platform}
        self.analytics = False

    def consume(self, statement):
        line, parents = statement.command, statement.parents
        if not parents and line == "analytics":
            if self.analytics:
                raise ConfigError("Repeated analytics section")
            self.analytics = True
            return True
        if line not in {_COMMAND, "no " + _COMMAND}:
            if parents and parents[0] == "analytics":
                raise ConfigError("Unsupported analytics subcommand")
            return False
        if not parents:
            key = "global-enabled"
        elif parents == ("analytics",) and self.analytics:
            key = "analytics-enabled"
        else:
            raise ConfigError("Unexpected GENEVE hardware setting scope")
        if key in self.settings:
            raise ConfigError("Repeated GENEVE hardware setting")
        self.settings[key] = line == _COMMAND
        return True

    def data(self):
        if self.analytics and "analytics-enabled" not in self.settings:
            raise ConfigError("Empty analytics section")
        if len(self.settings) == 1:
            return None
        return validate(self.settings)


def validate(data):
    if (
        not isinstance(data, dict)
        or data.get("profile") != "nxos"
        or len(data) == 1
        or set(data) - {"profile", "global-enabled", "analytics-enabled"}
        or any(type(v) is not bool for k, v in data.items() if k != "profile")
    ):
        raise ConfigError("Invalid NX-OS GENEVE hardware settings")
    return data


def render(platform, data):
    validate(data)
    if platform != "nxos":
        raise ConfigError("Cannot translate NX-OS hardware controls to this platform")
    lines = []
    for key in ("global-enabled", "analytics-enabled"):
        if key not in data:
            continue
        nested = key == "analytics-enabled"
        if nested:
            lines.append("analytics")
        lines.append((" " if nested else "") + ("" if data[key] else "no ") + _COMMAND)
    return "\n".join(lines) + "\n"
