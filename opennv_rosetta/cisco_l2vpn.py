"""Classic IOS and autonomous IOS XE Ethernet MPLS pseudowires and static VPLS."""

import re
from ipaddress import IPv4Address

from .model import ConfigError, ip

PROFILES = {"ios", "iosxe"}
IFACE = re.compile(
    r"(?:GigabitEthernet|FastEthernet|TenGigabitEthernet|TwentyFiveGigE|HundredGigE)[0-9]+(?:/[0-9]+)*(?:\.[0-9]+)?"
)
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}")


class Projection:
    def __init__(self, profile):
        self.profile = profile
        self.xconnect = {}
        self.vfi = {}
        self.pseudowire_class = {}
        self.bridge_domains = {}

    def consume(self, statement):
        line, parents = statement.command, statement.parents
        if not parents and (m := re.fullmatch(r"pseudowire-class ([A-Za-z0-9_-]{1,32})", line)):
            if m[1] in self.pseudowire_class:
                raise ConfigError("Duplicate pseudowire class")
            self.pseudowire_class[m[1]] = {"name": m[1]}
            return True
        if len(parents) == 1 and (
            m := re.fullmatch(r"pseudowire-class ([A-Za-z0-9_-]{1,32})", parents[0])
        ):
            row = self.pseudowire_class.get(m[1])
            if row is None:
                raise ConfigError("Pseudowire class child has no declared class")
            if line == "encapsulation mpls" and "encapsulation" not in row:
                row["encapsulation"] = "mpls"
                return True
            if line.startswith("encapsulation "):
                raise ConfigError("Unsupported or duplicate pseudowire encapsulation")
        if len(parents) == 1 and parents[0].startswith("interface "):
            name = parents[0][10:]
            if m := re.fullmatch(r"xconnect ([0-9.]+) ([1-9][0-9]{0,9}) encapsulation mpls", line):
                if not IFACE.fullmatch(name) or name in self.xconnect:
                    raise ConfigError("Invalid or duplicate Ethernet pseudowire attachment")
                peer = ip(m[1], family=4)
                vcid = int(m[2])
                if vcid > 4294967295:
                    raise ConfigError("Invalid pseudowire VC ID")
                self.xconnect[name] = {"interface": name, "peer": peer, "vc-id": vcid}
                return True
            if m := re.fullmatch(
                r"xconnect ([0-9.]+) ([1-9][0-9]{0,9}) pw-class ([A-Za-z0-9_-]{1,32})", line
            ):
                if not IFACE.fullmatch(name) or name in self.xconnect:
                    raise ConfigError("Invalid or duplicate Ethernet pseudowire attachment")
                self.xconnect[name] = {
                    "interface": name,
                    "peer": ip(m[1], family=4),
                    "vc-id": int(m[2]),
                    "pw-class": m[3],
                }
                return True
            if line.startswith("xconnect "):
                raise ConfigError("Unsupported or malformed Ethernet xconnect")
        if not parents and (m := re.fullmatch(r"l2 vfi ([A-Za-z0-9_-]{1,32}) manual", line)):
            if m[1] in self.vfi:
                raise ConfigError("Duplicate VFI")
            self.vfi[m[1]] = {"name": m[1], "peers": []}
            return True
        if not parents and (m := re.fullmatch(r"bridge-domain ([1-9][0-9]{0,3})", line)):
            if m[1] in self.bridge_domains:
                raise ConfigError("Duplicate bridge-domain")
            self.bridge_domains[m[1]] = {"id": int(m[1])}
            return True
        if len(parents) == 1 and (
            m := re.fullmatch(r"bridge-domain ([1-9][0-9]{0,3})", parents[0])
        ):
            row = self.bridge_domains.get(m[1])
            member = re.fullmatch(r"member vfi ([A-Za-z0-9_-]{1,32})", line)
            if row is not None and member:
                if "vfi" in row:
                    raise ConfigError("Duplicate bridge-domain VFI member")
                row["vfi"] = member[1]
                return True
            attachment = re.fullmatch(r"member (\S+) service-instance ([1-9][0-9]{0,3})", line)
            if row is not None and attachment and IFACE.fullmatch(attachment[1]):
                item = {"interface": attachment[1], "service-instance": int(attachment[2])}
                members = row.setdefault("members", [])
                if item in members:
                    raise ConfigError("Duplicate bridge-domain attachment")
                members.append(item)
                return True
        if len(parents) == 1 and (
            m := re.fullmatch(r"l2 vfi ([A-Za-z0-9_-]{1,32}) manual", parents[0])
        ):
            row = self.vfi.get(m[1])
            if row is None:
                raise ConfigError("VFI child has no declared VFI")
            if m2 := re.fullmatch(r"vpn id ([1-9][0-9]{0,9})", line):
                if "vpn-id" in row:
                    raise ConfigError("Duplicate VFI VPN ID")
                row["vpn-id"] = int(m2[1])
                return True
            if m2 := re.fullmatch(r"bridge-domain ([1-9][0-9]{0,3})", line):
                if "bridge-domain-id" in row:
                    raise ConfigError("Duplicate VFI bridge-domain binding")
                row["bridge-domain-id"] = int(m2[1])
                return True
            peer = re.fullmatch(
                r"neighbor ([0-9.]+)(?: ([1-9][0-9]{0,9}))? encapsulation mpls", line
            )
            if peer:
                addr = ip(peer[1], family=4)
                vcid = int(peer[2]) if peer[2] else None
                if vcid is not None and vcid > 4294967295:
                    raise ConfigError("Invalid VFI peer VC ID")
                if any(x["address"] == addr for x in row["peers"]):
                    raise ConfigError("Duplicate VFI peer")
                row["peers"].append({"address": addr, **({"vc-id": vcid} if vcid else {})})
                return True
            if line.startswith(("vpn id ", "neighbor ")):
                raise ConfigError("Unsupported or malformed VFI command")
        if (
            line.startswith("l2 vfi ")
            or line.startswith("bridge-domain ")
            or line.startswith("member vfi ")
        ):
            return False
        return False

    def data(self):
        if (
            not self.xconnect
            and not self.vfi
            and not self.pseudowire_class
            and not self.bridge_domains
        ):
            return None
        return {
            "profile": self.profile,
            **({"xconnect": list(self.xconnect.values())} if self.xconnect else {}),
            **({"vfi": list(self.vfi.values())} if self.vfi else {}),
            **(
                {"pseudowire-class": list(self.pseudowire_class.values())}
                if self.pseudowire_class
                else {}
            ),
            **(
                {"bridge-attachment": list(self.bridge_domains.values())}
                if self.bridge_domains
                else {}
            ),
        }


def validate(data):
    if data["profile"] not in PROFILES:
        raise ConfigError("Classic IOS/IOS XE pseudowire profile required")
    collections = ("xconnect", "vfi", "pseudowire-class", "bridge-attachment")
    if not any(data.get(key) for key in collections):
        raise ConfigError("Empty L2VPN service")
    if any(key in data and not data[key] for key in collections):
        raise ConfigError("Omit empty L2VPN service lists")
    used = set()
    vfi_domains = {}
    domain_vfis = {}

    def bind_vfi(name, domain):
        if (name in vfi_domains and vfi_domains[name] != domain) or (
            domain in domain_vfis and domain_vfis[domain] != name
        ):
            raise ConfigError("Conflicting VFI bridge-domain binding")
        vfi_domains[name] = domain
        domain_vfis[domain] = name

    def register(address, vc):
        host = IPv4Address(ip(address, family=4))
        if (
            host.is_loopback
            or host.is_multicast
            or host.is_unspecified
            or host.is_reserved
            or (address, vc) in used
        ):
            raise ConfigError("Invalid or repeated L2VPN peer and VC ID")
        used.add((address, vc))

    for row in data.get("xconnect", []):
        register(row["peer"], row["vc-id"])
        if not IFACE.fullmatch(row["interface"]):
            raise ConfigError("Unsupported Ethernet pseudowire interface")
        ip(row["peer"], family=4)
        if not 1 <= row["vc-id"] <= 4294967295:
            raise ConfigError("Invalid pseudowire VC ID")
        classes = {item["name"] for item in data.get("pseudowire-class", [])}
        if "pw-class" in row and row["pw-class"] not in classes:
            raise ConfigError("Xconnect references an undefined pseudowire class")
    for row in data.get("pseudowire-class", []):
        if not NAME.fullmatch(row["name"]) or row.get("encapsulation") != "mpls":
            raise ConfigError("Pseudowire class requires MPLS encapsulation")
    for row in data.get("vfi", []):
        if not NAME.fullmatch(row["name"]) or not 1 <= row["vpn-id"] <= 4294967295:
            raise ConfigError("Invalid static VFI identity")
        if not row["peers"]:
            raise ConfigError("Static VFI requires at least one peer")
        if "bridge-domain-id" in row:
            if not 1 <= row["bridge-domain-id"] <= 4094:
                raise ConfigError("Invalid VFI bridge-domain binding")
            bind_vfi(row["name"], row["bridge-domain-id"])
        for peer in row["peers"]:
            register(peer["address"], peer.get("vc-id", row["vpn-id"]))
            if "vc-id" in peer and not 1 <= peer["vc-id"] <= 4294967295:
                raise ConfigError("Invalid VFI peer VC ID")
    vfi_names = {row["name"] for row in data.get("vfi", [])}
    wired = set()
    for row in data.get("bridge-attachment", []):
        if not (row.get("vfi") or row.get("members")):
            raise ConfigError("Expected a VFI or service instance in a bridge domain")
        if "members" in row and not row["members"]:
            raise ConfigError("Omit an empty bridge-domain member list")
        if "vfi" in row:
            bind_vfi(row["vfi"], row["id"])
        for member in row.get("members", []):
            key = (member["interface"].casefold(), member["service-instance"])
            if key in wired:
                raise ConfigError("Service instance attached to multiple bridge domains")
            wired.add(key)
        if not 1 <= row["id"] <= 4094 or ("vfi" in row and row["vfi"] not in vfi_names):
            raise ConfigError("Bridge domain references an undefined VFI")
        for member in row.get("members", []):
            if (
                not IFACE.fullmatch(member["interface"])
                or not 1 <= member["service-instance"] <= 4094
            ):
                raise ConfigError("Invalid bridge-domain service instance")


def _interface_key(name):
    aliases = {"gi": "gigabitethernet", "te": "tengigabitethernet", "fa": "fastethernet"}
    return re.sub(r"^(gi|te|fa)(?=[0-9])", lambda match: aliases[match[1]], name.casefold())


def validate_device(data, device):
    ports = {
        row["name"]: row["config"] for row in device.get("interfaces", {}).get("interface", [])
    }
    subinterface_parents = {_interface_key(name).partition(".")[0] for name in ports if "." in name}
    efp_parents = {
        _interface_key(row["interface"])
        for row in device.get("ethernet-services", {}).get("service-instance", [])
    }
    for row in data.get("xconnect", []):
        name = row["interface"]
        if name not in ports:
            raise ConfigError("Pseudowire attachment requires a declared interface")
        if "." not in name and _interface_key(name) in subinterface_parents | efp_parents:
            raise ConfigError(
                "Port-mode Ethernet xconnect cannot share subinterfaces or service instances"
            )
        if (
            ports[name].get("routed") is False
            or {
                "address",
                "vrf",
                "access-vlan",
                "mode",
                "native-vlan",
                "trunk-allowed",
                "ospfv2",
                "ospfv3",
            }
            & ports[name].keys()
        ):
            raise ConfigError("Ethernet xconnect cannot share a routed address or switched service")
    instances = {
        (row["interface"].casefold(), row["id"]): row
        for row in device.get("ethernet-services", {}).get("service-instance", [])
    }
    for domain in data.get("bridge-attachment", []):
        for member in domain.get("members", []):
            key = (member["interface"].casefold(), member["service-instance"])
            if (
                key in instances
                and instances[key].get("bridge-domain", domain["id"]) != domain["id"]
            ):
                raise ConfigError("Conflicting bridge-domain binding")


def render_definitions(profile, data):
    out = []
    for row in data.get("pseudowire-class", []):
        out += [f"pseudowire-class {row['name']}", " encapsulation mpls", "!"]
    return "\n".join(out) + ("\n" if out else "")


def interface_commands(profile, data):
    commands = {}
    for row in data.get("xconnect", []):
        ending = f"pw-class {row['pw-class']}" if "pw-class" in row else "encapsulation mpls"
        commands[row["interface"]] = [f"xconnect {row['peer']} {row['vc-id']} {ending}"]
    return commands


def render_bridges(profile, data):
    out = []
    for row in data.get("vfi", []):
        out.append(f"l2 vfi {row['name']} manual")
        out.append(f" vpn id {row['vpn-id']}")
        if "bridge-domain-id" in row:
            out.append(f" bridge-domain {row['bridge-domain-id']}")
        for peer in row["peers"]:
            vcid = f" {peer['vc-id']}" if "vc-id" in peer else ""
            out.append(f" neighbor {peer['address']}{vcid} encapsulation mpls")
        out.append("!")
    for row in data.get("bridge-attachment", []):
        out.append(f"bridge-domain {row['id']}")
        if "vfi" in row:
            out.append(f" member vfi {row['vfi']}")
        for member in row.get("members", []):
            out.append(
                f" member {member['interface']} service-instance {member['service-instance']}"
            )
        out.append("!")
    return "\n".join(out) + ("\n" if out else "")
