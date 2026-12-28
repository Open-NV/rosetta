"""Profile-bound subtrees with independent statement handlers and renderers."""

import json

from . import (
    console,
    multicast,
    multichassis,
    qos,
    rip,
    sonic_flex,
)
from .model import ConfigError

FEATURES = {
    "sonic-flex-counters": sonic_flex,
    "qos": qos,
    "console": console,
    "rip": rip,
    "multicast": multicast,
    "multi-chassis": multichassis,
}


def projections(platform):
    return {
        key: module.Projection(platform)
        for key, module in FEATURES.items()
        if platform in module.PROFILES
    }


def validate(device):
    for key, module in FEATURES.items():
        if key in device:
            module.validate(device[key])


def render(profile, device, native):
    for key, module in FEATURES.items():
        if key not in device:
            continue
        data = device[key]
        if data["profile"] != profile:
            raise ConfigError("Profile-bound configuration cannot change platforms")
        if profile == "sonic":
            tables = json.loads(native)
            for table, rows in module.config_db(data).items():
                if table in tables:
                    raise ConfigError("Duplicate SONiC table in profile renderers")
                tables[table] = rows
            native = json.dumps(tables, indent=2, ensure_ascii=False) + "\n"
        else:
            native += module.render(profile, data)
    return native
