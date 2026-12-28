"""IOS XR MSTP regions, spanning-tree instances and Ethernet interface controls."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"iosxr"}
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,24}")
_REGION = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}")
_PORT = re.compile(
    r"(?:(?i:Bundle-Ether)[1-9][0-9]{0,4}|(?:FastEthernet|GigabitEthernet|TenGigE|HundredGigE)"
    r"[0-9]+(?:/[0-9]+){3})"
)
_HEADER = re.compile(r"spanning-tree mst (\S+)")
_TREE = re.compile(r"instance (0|[1-9][0-9]{0,3})")
_FLAGS = {
    "portfast": "portfast",
    "portfast bpduguard": "bpduguard",
    "guard root": "root-guard",
    "guard topology-change": "topology-change-guard",
}


def _require(condition):
    if not condition:
        raise ConfigError("Invalid or ambiguous IOS XR MSTP configuration")


def _set(row, key, value):
    _require(key not in row)
    row[key] = value


def _number(value, ceiling):
    return type(value) is int and 0 <= value <= ceiling


def _validate_trees(trees):
    _require(isinstance(trees, list) and trees)
    allocated = set()
    ids = set()
    for row in trees:
        _require(
            isinstance(row, dict)
            and not set(row) - {"id", "priority", "vlan-command", "vlan-range"}
        )
        number = row.get("id")
        _require(_number(number, 4094) and number not in ids)
        ids.add(number)
        _require("priority" in row or "vlan-range" in row)
        if "priority" in row:
            _require(_number(row["priority"], 61440) and not row["priority"] % 4096)
        _require(("vlan-command" in row) == ("vlan-range" in row))
        if "vlan-range" not in row:
            continue
        _require(number != 0 and row["vlan-command"] in ("vlan-id", "vlan-ids"))
        ranges = row["vlan-range"]
        _require(isinstance(ranges, list) and 1 <= len(ranges) <= 4)
        for segment in ranges:
            _require(isinstance(segment, dict) and set(segment) in ({"first"}, {"first", "last"}))
            first = segment["first"]
            last = segment.get("last", first)
            _require(_number(first, 4094) and _number(last, 4094) and first > 0)
            _require("last" not in segment or first < last)
            values = range(first, last + 1)
            _require(allocated.isdisjoint(values))
            allocated.update(values)


def validate(data):
    _require(
        isinstance(data, dict)
        and set(data) == {"profile", "xr-mstp-instance"}
        and data["profile"] == "iosxr"
    )
    instances = data["xr-mstp-instance"]
    _require(isinstance(instances, list) and instances)
    names = set()
    for row in instances:
        _require(
            isinstance(row, dict)
            and not set(row)
            - {"instance-name", "region-name", "revision", "mst-tree", "xr-mstp-port"}
        )
        name = row.get("instance-name")
        _require(isinstance(name, str) and _ID.fullmatch(name) and name not in names)
        names.add(name)
        if "region-name" in row:
            _require(isinstance(row["region-name"], str) and _REGION.fullmatch(row["region-name"]))
        if "revision" in row:
            _require(_number(row["revision"], 65535))
        if "mst-tree" in row:
            _validate_trees(row["mst-tree"])
        ports = row.get("xr-mstp-port")
        _require(isinstance(ports, list) and ports)
        seen = set()
        for port in ports:
            _require(
                isinstance(port, dict)
                and "interface-name" in port
                and not set(port) - {"interface-name", *_FLAGS.values()}
            )
            link = port["interface-name"]
            _require(isinstance(link, str) and _PORT.fullmatch(link) and link not in seen)
            _require(not link.lower().startswith("bundle-ether") or link.startswith("Bundle-Ether"))
            seen.add(link)
            _require(all(value is True for key, value in port.items() if key != "interface-name"))
            _require("bpduguard" not in port or "portfast" in port)
            # A bare participating port is part of a region even without guard commands.
            _require(len(port) > 1 or "mst-tree" in row)


class Projection:
    def __init__(self, profile):
        _require(profile == "iosxr")
        self.config = {"profile": profile, "xr-mstp-instance": []}
        self.rows = {}
        self.trees = {}
        self.ports = {}
        self.explicit = set()

    def consume(self, statement):
        line, parents = statement.command, statement.parents
        if not parents:
            if not (header := _HEADER.fullmatch(line)):
                return False
            name = header[1]
            _require(_ID.fullmatch(name) and name not in self.rows)
            row = {"instance-name": name, "xr-mstp-port": []}
            self.rows[name] = row
            self.config["xr-mstp-instance"].append(row)
            return True
        if not (header := _HEADER.fullmatch(parents[0])):
            return False
        name = header[1]
        _require(name in self.rows)
        row = self.rows[name]
        if len(parents) == 1:
            if m := re.fullmatch(r"name (\S+)", line):
                _set(row, "region-name", m[1])
            elif m := re.fullmatch(r"revision (0|[1-9][0-9]{0,4})", line):
                _set(row, "revision", int(m[1]))
            elif m := _TREE.fullmatch(line):
                tree = {"id": int(m[1])}
                _set(self.trees, (*parents, line), tree)
                row.setdefault("mst-tree", []).append(tree)
            elif m := re.fullmatch(r"interface (\S+)", line):
                link = re.sub(r"(?i)^bundle-ether", "Bundle-Ether", m[1])
                port = {"interface-name": link}
                _set(self.ports, (*parents, line), port)
                row["xr-mstp-port"].append(port)
            else:
                _require(False)
        elif parents in self.trees:
            tree = self.trees[parents]
            if m := re.fullmatch(r"priority (0|[1-9][0-9]{0,4})", line):
                _set(tree, "priority", int(m[1]))
            elif m := re.fullmatch(r"(vlan-ids?) (.{1,48})", line):
                _set(tree, "vlan-command", m[1])
                ranges = []
                for token in re.split(r", *", m[2]):
                    pair = re.fullmatch(r"([1-9][0-9]{0,3})(?:-([1-9][0-9]{0,3}))?", token)
                    _require(pair)
                    segment = {"first": int(pair[1])}
                    if pair[2]:
                        segment["last"] = int(pair[2])
                    ranges.append(segment)
                tree["vlan-range"] = ranges
            else:
                _require(False)
        elif parents in self.ports:
            _require(line in _FLAGS and (parents, line) not in self.explicit)
            self.explicit.add((parents, line))
            port = self.ports[parents]
            if line.startswith("portfast"):
                port["portfast"] = True
            port[_FLAGS[line]] = True
        else:
            _require(False)
        return True

    def data(self):
        if not self.rows:
            return None
        validate(self.config)
        return self.config


def render(profile, data):
    _require(profile == "iosxr")
    validate(data)
    lines = []
    for row in data["xr-mstp-instance"]:
        lines.append(f"spanning-tree mst {row['instance-name']}")
        if "region-name" in row:
            lines.append(f" name {row['region-name']}")
        if "revision" in row:
            lines.append(f" revision {row['revision']}")
        for tree in row.get("mst-tree", []):
            lines.append(f" instance {tree['id']}")
            if "priority" in tree:
                lines.append(f"  priority {tree['priority']}")
            if "vlan-range" in tree:
                segments = [
                    str(x["first"]) + (f"-{x['last']}" if "last" in x else "")
                    for x in tree["vlan-range"]
                ]
                lines.append(f"  {tree['vlan-command']} {','.join(segments)}")
        for port in row["xr-mstp-port"]:
            lines.append(f" interface {port['interface-name']}")
            lines.extend("  " + cmd for cmd, key in _FLAGS.items() if port.get(key))
    return "\n".join(lines) + "\n"
