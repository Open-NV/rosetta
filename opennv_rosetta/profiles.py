"""Profile-bound subtrees with independent statement handlers and renderers."""

import json

from . import (
    active_probes,
    console,
    mpls,
    multicast,
    multichassis,
    qos,
    rip,
    sonic_flex,
    sonic_storm,
    xr_storm,
)
from .model import ConfigError

FEATURES = {
    "sonic-storm-control": sonic_storm,
    "sonic-flex-counters": sonic_flex,
    "qos": qos,
    "active-probes": active_probes,
    "console": console,
    "rip": rip,
    "mpls": mpls,
    # XR multicast consumes the shared L2VPN bridge hierarchy and resolves
    # pending headers before attachment-specific commands are dispatched.
    "multicast": multicast,
    "xr-storm": xr_storm,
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
        elif key == "mpls" and profile in {"ios", "iosxe"}:
            # Enable CEF and forwarding before attachments. Router ID selection
            # belongs after the source loopback declaration.
            commands = module.render(profile, data).splitlines(keepends=True)
            native = (
                "".join(line for line in commands if not line.startswith("mpls ldp router-id "))
                + native
                + "".join(line for line in commands if line.startswith("mpls ldp router-id "))
            )
        else:
            native += module.render(profile, data)
    return native
