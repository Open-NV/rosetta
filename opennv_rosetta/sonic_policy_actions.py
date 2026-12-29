"""Common CONFIG_DB set actions for stand-alone and declared SONiC maps."""

from .bgp_filters import community
from .model import ConfigError
from .policy import decimal, store

NATIVE = {"set_local_pref", "set_med", "set_community_inline"}


def consume(row, fields):
    if "set_local_pref" in fields:
        store(row, "local-preference", decimal(fields["set_local_pref"], 4294967295))
    if "set_med" in fields or "set_community_inline" in fields:
        actions = {"profile": "sonic"}
        if "set_med" in fields:
            actions["med"] = decimal(fields["set_med"], 4294967295)
        if "set_community_inline" in fields:
            values = fields["set_community_inline"]
            if (
                not isinstance(values, list)
                or not values
                or any(not isinstance(value, str) for value in values)
            ):
                raise ConfigError("Expected nonempty SONiC inline community list")
            actions["community-inline"] = [community(value) for value in values]
        store(row, "sonic-actions", actions)


def validate(row):
    if row.get("action") == "deny" and {"local-preference", "sonic-actions"}.intersection(row):
        raise ConfigError("Deny with set actions is outside this profile")
    if "local-preference" in row and (
        type(row["local-preference"]) is not int or not 0 <= row["local-preference"] <= 4294967295
    ):
        raise ConfigError("Invalid SONiC local preference")
    if "sonic-actions" not in row:
        return
    actions = row["sonic-actions"]
    if not isinstance(actions, dict) or actions.get("profile") != "sonic":
        raise ConfigError("SONiC route-map actions require the SONiC profile")
    if set(actions) - {"profile", "med", "community-inline"} or len(actions) == 1:
        raise ConfigError("Unsupported or empty SONiC route-map actions")
    if "med" in actions and (
        type(actions["med"]) is not int or not 0 <= actions["med"] <= 4294967295
    ):
        raise ConfigError("Route-map MED is outside the supported range")
    if "community-inline" in actions:
        values = actions["community-inline"]
        if not isinstance(values, list) or not values:
            raise ConfigError("Inline SONiC communities must be a nonempty ordered list")
        for value in values:
            if not isinstance(value, str):
                raise ConfigError("Invalid inline SONiC community")
            community(value)
        if len(set(values)) != len(values):
            raise ConfigError("Duplicate inline SONiC community")


def render(row):
    validate(row)
    fields = {}
    if "local-preference" in row:
        fields["set_local_pref"] = str(row["local-preference"])
    if "sonic-actions" in row:
        actions = row["sonic-actions"]
        if actions["profile"] != "sonic":
            raise ConfigError("SONiC route map action profile mismatch")
        if "med" in actions:
            fields["set_med"] = str(actions["med"])
        if "community-inline" in actions:
            fields["set_community_inline"] = list(actions["community-inline"])
    return fields
