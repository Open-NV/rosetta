"""IOS XR Ethernet flow points, bridge attachments and Ethernet pseudowires."""

import ipaddress
import re

from .model import ConfigError

PROFILES = {"iosxr"}
PHYSICAL = re.compile(
    r"(?:GigabitEthernet|TenGigE|FortyGigE|HundredGigE|FourHundredGigE)[0-9]+(?:/[0-9]+){3}"
)
PORT = re.compile(
    r"(?:(?:GigabitEthernet|TenGigE|FortyGigE|HundredGigE|FourHundredGigE)"
    r"[0-9]+(?:/[0-9]+){3}|Bundle-Ether[1-9][0-9]{0,4})\.(?:0|[1-9][0-9]{0,8})"
)
NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,31}")


def require(ok):
    if not ok:
        raise ConfigError("Invalid or ambiguous IOS XR Ethernet service")


def consume(config, line):
    """Handle L2-specific encapsulation before ordinary routed subinterface syntax."""
    efp = config["xr-efp"]
    if line == "encapsulation untagged":
        require("match" not in efp)
        efp["match"] = "untagged"
    elif tags := re.fullmatch(
        r"encapsulation dot1q ([1-9][0-9]{0,3})(?:-([1-9][0-9]{0,3})| second-dot1q ([1-9][0-9]{0,3}))?",
        line,
    ):
        require("match" not in efp)
        efp.update({"match": "dot1q", "outer-id": int(tags[1])})
        if tags[2]:
            efp["outer-end"] = int(tags[2])
        if tags[3]:
            efp["inner-id"] = int(tags[3])
    elif pop := re.fullmatch(r"rewrite ingress tag pop ([12]) symmetric", line):
        require("pop" not in efp and efp.get("match") == "dot1q")
        efp["pop"] = int(pop[1])
    elif line.startswith(("encapsulation ", "rewrite ", "dot1q ")):
        require(False)
    else:
        return False
    return True


def lines(efp):
    if efp["match"] == "untagged":
        return [" encapsulation untagged"]
    value = f" encapsulation dot1q {efp['outer-id']}"
    if "outer-end" in efp:
        value += f"-{efp['outer-end']}"
    if "inner-id" in efp:
        value += f" second-dot1q {efp['inner-id']}"
    result = [value]
    if "pop" in efp:
        result.append(f" rewrite ingress tag pop {efp['pop']} symmetric")
    return result


def validate_cfm(rows, oam):
    local = {item["name"] for item in oam.get("oam-port", []) if oam.get("profile") == "iosxr"}
    physical = set()
    for row in rows:
        cfg = row["config"]
        if "xr-l2transport" in cfg:
            require(PHYSICAL.fullmatch(row["name"]) and cfg["xr-l2transport"] is True)
            require(not set(cfg) - {"name", "xr-l2transport", "description", "mtu", "enabled"})
            physical.add(row["name"])
    require(physical == local)


def validate_interfaces(rows, services):
    efps = set()
    matches = {}
    for row in rows:
        name, cfg = row["name"], row["config"]
        if "xr-efp" not in cfg:
            continue
        require(
            PORT.fullmatch(name)
            and not set(cfg) - {"name", "xr-efp", "description", "mtu", "enabled"}
        )
        efps.add(name)
        parent = name.rsplit(".", 1)[0]
        efp = cfg["xr-efp"]
        if efp["match"] == "untagged":
            require(set(efp) == {"match"})
            start, end, inner = 0, 0, None
        else:
            require("outer-id" in efp)
            start = efp["outer-id"]
            end = efp.get("outer-end", start)
            inner = efp.get("inner-id")
            if "outer-end" in efp:
                require(end > start and inner is None and "pop" not in efp)
            if efp.get("pop") == 2:
                require(inner is not None)
        matches.setdefault(parent, []).append((start, end, inner))
    # A range or single-tag rule can shadow a more specific QinQ match.
    # Sort by outer tag and reject overlaps without expanding VLAN ranges.
    for group in matches.values():
        prior_end = -1
        inner_ids = set()
        for start, end, inner in sorted(group, key=lambda entry: entry[0]):
            if start > prior_end:
                inner_ids.clear()
            else:
                require(
                    start == end == prior_end
                    and inner is not None
                    and None not in inner_ids
                    and inner not in inner_ids
                )
            prior_end = end
            inner_ids.add(inner)
    for attachment in services.get("ethernet-service", []):
        require(attachment["interface"] in efps)


def validate(data):
    require(data.get("profile") == "iosxr" and data.get("ethernet-service"))
    ports, peers, circuits = set(), set(), set()
    for row in data["ethernet-service"]:
        name = row["interface"]
        require(PORT.fullmatch(name) and name not in ports)
        ports.add(name)
        require(NAME.fullmatch(row["group"]) and NAME.fullmatch(row["name"]))
        if row["kind"] == "bridge":
            require("neighbor" not in row and "pw-id" not in row)
            continue
        require("neighbor" in row and "pw-id" in row)
        try:
            peer = ipaddress.IPv4Address(row["neighbor"])
        except ValueError as exc:
            raise ConfigError("Invalid Ethernet pseudowire peer") from exc
        require(
            not (peer.is_multicast or peer.is_unspecified or peer.is_loopback or peer.is_reserved)
        )
        endpoint = (peer, row["pw-id"])
        circuit = (row["group"], row["name"])
        require(endpoint not in peers and circuit not in circuits)
        peers.add(endpoint)
        circuits.add(circuit)


class Projection:
    """The multicast handler dispatches the common l2vpn and bridge headings."""

    def __init__(self, profile):
        require(profile == "iosxr")
        self.circuits = {}
        self.bridges = []
        self.group = None

    def consume(self, statement):
        parents, line = statement.parents, statement.command
        if not parents or parents[0] != "l2vpn":
            return False
        if (
            len(parents) == 3
            and parents[1].startswith("bridge group ")
            and parents[2].startswith("bridge-domain ")
        ):
            if line.startswith("interface ") and PORT.fullmatch(line[10:]):
                self.bridges.append(
                    {
                        "kind": "bridge",
                        "group": parents[1][13:],
                        "name": parents[2][14:],
                        "interface": line[10:],
                    }
                )
                return True
            return False
        if len(parents) == 1 and line.startswith("xconnect group "):
            require(self.group is None)
            self.group = line
            return True
        if (
            len(parents) == 2
            and parents[1].startswith("xconnect group ")
            and line.startswith("p2p ")
        ):
            require(self.group in (None, parents[1]))
            self.group = None
            key = (*parents, line)
            require(key not in self.circuits)
            self.circuits[key] = {
                "kind": "pseudowire",
                "group": parents[1].removeprefix("xconnect group "),
                "name": line[4:],
            }
            return True
        if parents not in self.circuits:
            return False
        row = self.circuits[parents]
        if line.startswith("interface "):
            require("interface" not in row)
            row["interface"] = line[10:]
        elif neighbor := re.fullmatch(r"neighbor (\S+) pw-id ([1-9][0-9]{0,9})", line):
            require("neighbor" not in row)
            row.update({"neighbor": neighbor[1], "pw-id": int(neighbor[2])})
        else:
            require(False)
        return True

    def data(self):
        require(self.group is None)
        services = self.bridges + list(self.circuits.values())
        if services:
            return {"profile": "iosxr", "ethernet-service": services}
        return None


def render(profile, data):
    require(profile == "iosxr")
    output = ["l2vpn"]
    for row in data["ethernet-service"]:
        if row["kind"] == "bridge":
            output.extend([f" bridge group {row['group']}", f"  bridge-domain {row['name']}"])
        else:
            output.extend([f" xconnect group {row['group']}", f"  p2p {row['name']}"])
        output.append(f"   interface {row['interface']}")
        if "neighbor" in row:
            output.append(f"   neighbor {row['neighbor']} pw-id {row['pw-id']}")
    return "\n".join(output) + "\n"
