"""Strict EOS Ethernet transmit-queue latency ECN projection."""

import re

from .model import ConfigError

PROFILES = {"eos"}
ETH = re.compile(r"Ethernet(?:[0-9]+/)?[0-9]+(?:/[0-9]+)?")


def _bad():
    raise ConfigError("Invalid typed Ethernet transmit-queue ECN configuration")


class Projection:
    def __init__(self, profile):
        if profile not in PROFILES:
            _bad()
        self.profile = profile
        self.queues = {}
        self.headers = set()

    def consume(self, stmt):
        parents = tuple(getattr(stmt, "parents", ()))
        line = stmt.command
        # Only the direct children of an EOS physical Ethernet interface own
        # this feature. Reject stray tx-queue headers so no empty scope vanishes.
        if len(parents) == 1 and parents[0].startswith("interface "):
            iface_match = re.fullmatch(r"interface (\S+)", parents[0])
            queue_match = re.fullmatch(r"tx-queue ([0-7])", line)
            if queue_match:
                if not iface_match or not ETH.fullmatch(iface_match[1]):
                    _bad()
                key = (iface_match[1], int(queue_match[1]))
                if key in self.headers:
                    _bad()
                self.headers.add(key)
                return True
        if line.startswith("tx-queue "):
            _bad()
        if line.startswith("random-detect ecn delay threshold"):
            if (
                len(parents) != 2
                or not (iface_match := re.fullmatch(r"interface (\S+)", parents[0]))
                or not ETH.fullmatch(iface_match[1])
            ):
                _bad()
            queue_match = re.fullmatch(r"tx-queue ([0-7])", parents[1])
            m = re.fullmatch(
                r"random-detect ecn delay threshold ([0-9]+) (milliseconds|microseconds)", line
            )
            if not queue_match or not m:
                _bad()
            value, unit = int(m[1]), m[2]
            if not 1 <= value <= (4294 if unit == "milliseconds" else 4294967):
                _bad()
            key = (iface_match[1], int(queue_match[1]))
            if key not in self.headers or key in self.queues:
                _bad()
            self.queues[key] = {"value": value, "unit": unit}
            return True
        return False

    def data(self):
        if self.headers != set(self.queues):
            _bad()
        if not self.queues:
            return None
        by_port = {}
        for (name, queue), value in sorted(self.queues.items()):
            by_port.setdefault(name, []).append(
                {"id": queue, "ecn-delay": value["value"], "ecn-delay-unit": value["unit"]}
            )
        return {
            "profile": self.profile,
            "interface": [{"name": name, "queue": queues} for name, queues in by_port.items()],
        }


def validate(data):
    if (
        not isinstance(data, dict)
        or set(data) != {"profile", "interface"}
        or data.get("profile") != "eos"
    ):
        _bad()
    if not isinstance(data["interface"], list) or not data["interface"]:
        _bad()
    seen = set()
    for interface in data["interface"]:
        if not isinstance(interface, dict) or set(interface) != {"name", "queue"}:
            _bad()
        name = interface["name"]
        if not isinstance(name, str) or not ETH.fullmatch(name) or name in seen:
            _bad()
        seen.add(name)
        if not isinstance(interface["queue"], list) or not interface["queue"]:
            _bad()
        queues = set()
        for queue in interface["queue"]:
            if not isinstance(queue, dict) or set(queue) != {"id", "ecn-delay", "ecn-delay-unit"}:
                _bad()
            qid = queue["id"]
            value = queue["ecn-delay"]
            unit = queue["ecn-delay-unit"]
            if type(qid) is not int or not 0 <= qid <= 7 or qid in queues:
                _bad()
            if (
                type(value) is not int
                or not isinstance(unit, str)
                or unit not in {"milliseconds", "microseconds"}
            ):
                _bad()
            if not 1 <= value <= (4294 if unit == "milliseconds" else 4294967):
                _bad()
            queues.add(qid)


def render(profile, data):
    validate(data)
    if profile != "eos":
        _bad()
    return ""


def interface_commands(profile, data):
    validate(data)
    if profile != "eos":
        _bad()
    return {
        interface["name"]: [
            f"tx-queue {queue['id']}\n  random-detect ecn delay threshold {queue['ecn-delay']} {queue['ecn-delay-unit']}"
            for queue in sorted(interface["queue"], key=lambda item: item["id"])
        ]
        for interface in sorted(data["interface"], key=lambda item: item["name"])
    }
