"""SONiC PORT_STORM_CONTROL rates retain their native kilobits per second."""

import re

from .model import ConfigError

PROFILES = {"sonic"}
TABLE = "PORT_STORM_CONTROL"
KINDS = {"broadcast", "unknown-unicast", "unknown-multicast"}


def _require(ok):
    if not ok:
        raise ConfigError("Invalid SONiC storm-control row")


class Projection:
    def __init__(self, platform):
        _require(platform == "sonic")
        self.rows = []

    def consume(self, stmt):
        if stmt.parents != (TABLE,):
            return False
        port, separator, category = stmt.command.partition("|")
        _require(separator and set(stmt.fields) == {"kbps"})
        rate = stmt.fields["kbps"]
        _require(isinstance(rate, str) and re.fullmatch("0|[1-9][0-9]{0,8}", rate))
        self.rows.append({"interface": port, "traffic-type": category, "rate-kbps": int(rate)})
        return True

    def data(self):
        if self.rows:
            return {"profile": "sonic", "storm-limit": self.rows}
        return None


def validate(data):
    _require(data["profile"] == "sonic" and data.get("storm-limit"))
    for row in data["storm-limit"]:
        _require(re.fullmatch(r"Ethernet[0-9]+", row["interface"]))
        _require(row["traffic-type"] in KINDS and 0 <= row["rate-kbps"] <= 100000000)


def config_db(data):
    validate(data)
    return {
        TABLE: {
            row["interface"] + "|" + row["traffic-type"]: {"kbps": str(row["rate-kbps"])}
            for row in data["storm-limit"]
        }
    }
