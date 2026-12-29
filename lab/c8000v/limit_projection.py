"""Reconstruct only the exact global IOS XE lines identified by the fixed probe."""

from opennv_rosetta import ConfigError

from . import replay_tuning

# Alternatives must correspond to the exact lines classified in the Expect runner.
# They are not a list of defaults to apply to other models or releases.
OPTIONS = {
    "192.0.2.19": {"implicit-default": "180", "explicit-default": "180 75"},
    "192.0.2.20": {"implicit-default": "180", "explicit-default": "180 75"},
    "192.0.2.21": {
        "implicit-default": "190 warning-only",
        "explicit-default": "190 75 warning-only",
    },
    "192.0.2.22": {"alternate-threshold": "200 85 restart 7"},
    "192.0.2.23": {
        "implicit-default": "210 discard-extra",
        "explicit-default": "210 75 discard-extra",
    },
}


def project(capture: bytes, *, initial: bytes | None = None) -> str:
    """Reconstruct the last scan, rejecting conflicts with a supplied earlier scan.

    A command missing from the earlier scan may become visible. A confirmed
    spelling must stay the same, and ambiguity in either scan blocks replay.
    """
    results = replay_tuning.verify(capture, mode="limitdefaults")
    if initial is not None:
        early = replay_tuning.verify(initial, mode="limitdefaults")
        if early["commands"] != results["commands"]:
            raise ConfigError("The two scans have different command outcomes")
        for before, after in zip(early["readbacks"], results["readbacks"], strict=True):
            if before != "not-present" and before != after:
                raise ConfigError("The earlier threshold scan conflicts with the final scan")
    lines = []
    for candidate, command, state in zip(
        replay_tuning.LIMITDEFAULTS_EXPECTED, results["commands"], results["readbacks"], strict=True
    ):
        if command != "accepted":
            raise ConfigError("Cannot reconstruct a rejected or unverified command")
        left, marker, _ = candidate.partition(" maximum-prefix ")
        if not marker:
            if state != "matched":
                raise ConfigError("An exact process or neighbor line was not confirmed")
            lines.append(candidate)
            continue
        address = left.split()[1]
        value = OPTIONS[address].get(state)
        if value is None:
            raise ConfigError("No unique threshold spelling was confirmed")
        lines.append(left + marker + value)
    return "\n".join(lines) + "\n"
