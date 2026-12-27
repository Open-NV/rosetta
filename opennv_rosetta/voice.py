"""Cisco VoIP dial peers and keyed codec priorities. No SIP registration or credentials."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .model import ConfigError, ip, text_value

PROFILES = {"ios", "iosxe", "iosxe_sdwan"}
PEER = re.compile(r"dial-peer voice ([1-9][0-9]{0,9}) voip")
CODECS = re.compile(r"voice class codec ([1-9][0-9]{0,4})")


@dataclass
class Projection:
    peers: dict = field(default_factory=dict)
    codecs: dict = field(default_factory=dict)

    def cli(self, profile, statement):
        if profile not in PROFILES or len(statement.parents) > 1:
            return False
        line = statement.command
        header = (statement.parents or (line,))[0]
        match = PEER.fullmatch(header)
        peer = bool(match)
        if not match and not (match := CODECS.fullmatch(header)):
            return False
        entries = self.peers if peer else self.codecs
        tag = int(match[1])
        if not statement.parents:
            if tag in entries:
                raise ConfigError("Repeated voice stanza")
            entries[tag] = {"tag": tag}
            return True
        row = entries[tag]
        if not peer:
            match = re.fullmatch(r"codec preference ([1-9][0-9]?) ([a-z0-9-]+)", line)
            if not match:
                raise ConfigError("Unsupported codec preference")
            row.setdefault("codec-priority", []).append({"rank": int(match[1]), "codec": match[2]})
            return True
        config = row.setdefault("config", {})
        if match := re.fullmatch(r"description (.+)", line):
            values = {"description": match[1]}
        elif match := re.fullmatch(r"destination-pattern (\S+)", line):
            values = {"destination-pattern": match[1]}
        elif match := re.fullmatch(r"voice-class codec ([1-9][0-9]{0,4})", line):
            values = {"codec-class-tag": int(match[1])}
        elif line == "session protocol sipv2":
            values = {"session-protocol": "sipv2"}
        elif profile == "iosxe_sdwan" and (
            match := re.fullmatch(r"session protocol sipv2 target ipv4:(\S+)", line)
        ):
            values = {"session-protocol": "sipv2", "target-ipv4": match[1]}
        elif profile != "iosxe_sdwan" and (
            match := re.fullmatch(r"session target ipv4:(\S+)", line)
        ):
            values = {"target-ipv4": match[1]}
        else:
            raise ConfigError("Unsupported dial peer setting")
        if values.keys() & config.keys():
            raise ConfigError("Repeated dial peer setting")
        config.update(values)
        return True

    def data(self, profile):
        if not (self.peers or self.codecs):
            return None
        data = {"profile": profile}
        if self.codecs:
            data["codec-class"] = list(self.codecs.values())
        if self.peers:
            data["dial-peer"] = list(self.peers.values())
        return data


def validate(data):
    classes = {c["tag"] for c in data.get("codec-class", [])}
    if not classes and not data.get("dial-peer"):
        raise ConfigError("Empty voice configuration")
    for row in data.get("codec-class", []):
        priorities = row["codec-priority"]
        if len({item["codec"] for item in priorities}) != len(priorities):
            raise ConfigError("Repeated codec in preference list")
    for row in data.get("dial-peer", []):
        config = row.get("config")
        if not config:
            raise ConfigError("Empty voice dial peer")
        if "codec-class-tag" in config and config["codec-class-tag"] not in classes:
            raise ConfigError("Codec class must be defined in this candidate")
        if "description" in config:
            text_value(config["description"])
        if "target-ipv4" in config:
            target = config["target-ipv4"]
            if ip(target, family=4) != target or config.get("session-protocol") != "sipv2":
                raise ConfigError("An IPv4 SIP destination requires explicit SIPv2")


def render(profile, data):
    if data["profile"] != profile:
        raise ConfigError("Voice configuration requires the source profile")
    lines = []
    for row in data.get("codec-class", []):
        lines.append(f"voice class codec {row['tag']}")
        for option in sorted(row["codec-priority"], key=lambda item: item["rank"]):
            lines.append(f" codec preference {option['rank']} {option['codec']}")
        lines.append("!")
    for row in data.get("dial-peer", []):
        lines.append(f"dial-peer voice {row['tag']} voip")
        config = row["config"]
        for key in ("description", "destination-pattern"):
            if key in config:
                lines.append(f" {key} {config[key]}")
        if "session-protocol" in config:
            lines.append(" session protocol sipv2")
            if "target-ipv4" in config:
                target = " target ipv4:" + config["target-ipv4"]
                if profile == "iosxe_sdwan":
                    lines[-1] += target
                else:
                    lines.append(" session" + target)
        if "codec-class-tag" in config:
            lines.append(f" voice-class codec {config['codec-class-tag']}")
        lines.append("!")
    return "\n".join(lines) + "\n"
