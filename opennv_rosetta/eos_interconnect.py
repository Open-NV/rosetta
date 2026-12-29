"""EOS MVPN RSVP-P2MP and EVPN L3 DCI configuration fragments."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError

PROFILES = {"eos"}
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}")
_AS = re.compile(r"(?:0|[1-9][0-9]{0,9})")
_RD_RT = re.compile(r"(?:[0-9]{1,3}(?:\.[0-9]{1,3}){3}|[0-9]{1,10}):[0-9]{1,10}")
_IPV4 = re.compile(r"[0-9]{1,3}(?:\.[0-9]{1,3}){3}")


def _fail(message="Invalid or unsupported EOS interconnect configuration"):
    raise ConfigError(message)


def _name(value):
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        _fail("Invalid EOS interconnect identifier")
    return value


def _asn(value):
    if not isinstance(value, str) or not _AS.fullmatch(value) or int(value) > 4294967295:
        _fail("Invalid EOS BGP autonomous-system number")
    if value == "0":
        _fail("EOS BGP requires a nonzero ASN")
    return int(value)


def _rd(value):
    if not isinstance(value, str) or not _RD_RT.fullmatch(value):
        _fail("Invalid EOS route distinguisher or target")
    first, assigned = value.rsplit(":", 1)
    if str(int(assigned)) != assigned:
        _fail("Noncanonical assigned number in EOS route distinguisher or target")
    assigned_number = int(assigned)
    if "." in first:
        try:
            administrator_ip = ipaddress.IPv4Address(first)
        except ValueError:
            _fail("Invalid IPv4 administrator in EOS route distinguisher or target")
        if str(administrator_ip) != first:
            _fail("Noncanonical IPv4 administrator in EOS route distinguisher or target")
        if assigned_number > 65535:
            _fail("IPv4-administered route distinguisher or target needs a 16-bit assigned number")
    else:
        administrator = int(first)
        if str(administrator) != first:
            _fail("Noncanonical ASN in EOS route distinguisher or target")
        if administrator > 4294967295:
            _fail("Invalid ASN in EOS route distinguisher or target")
        assigned_limit = 4294967295 if administrator <= 65535 else 65535
        if assigned_number > assigned_limit:
            _fail("Route distinguisher or target field exceeds its administrator-width limit")
    return value


def _ip(value):
    if not isinstance(value, str) or not _IPV4.fullmatch(value):
        _fail("Invalid EOS MVPN peer address")
    try:
        parsed = ipaddress.IPv4Address(value)
    except ValueError:
        _fail("Invalid EOS MVPN peer address")
    if str(parsed) != value or parsed.is_unspecified or parsed.is_multicast:
        _fail("EOS MVPN peer address must be canonical unicast IPv4")
    return value


def _prefix(value):
    if not isinstance(value, str):
        _fail("Invalid EOS VPN network prefix")
    try:
        network = ipaddress.IPv4Network(value, strict=True)
    except ValueError:
        _fail("EOS VPN network prefix must be canonical IPv4")
    return str(network)


def validate(data):
    if (
        not isinstance(data, dict)
        or data.get("profile") != "eos"
        or set(data) - {"profile", "vpn-multicast", "evpn-dci"}
        or len(data) != 2
    ):
        _fail("Expected EOS VPN multicast or EVPN DCI data")
    if "vpn-multicast" in data:
        _validate_mvpn(data["vpn-multicast"])
    if "evpn-dci" in data:
        _validate_dci(data["evpn-dci"])
    return data


def _validate_mvpn(data):
    keys = {"bgp-as", "peer", "tree", "tunnel-profile", "vrf"}
    if not isinstance(data, dict) or set(data) != keys:
        _fail("Invalid EOS MVPN RSVP-P2MP shape")
    if type(data["bgp-as"]) is not int or not 1 <= data["bgp-as"] <= 4294967295:
        _fail("Invalid EOS MVPN BGP ASN")
    _name(data["tree"])
    _name(data["tunnel-profile"])
    peers = data["peer"]
    if not isinstance(peers, list) or not peers:
        _fail("EOS MVPN requires a BGP peer")
    peer_ids = set()
    for peer in peers:
        if not isinstance(peer, dict) or set(peer) != {
            "address",
            "remote-as",
            "update-source",
            "send-community-extended",
            "mvpn-active",
            "vpn-ipv4-active",
        }:
            _fail("Invalid EOS MVPN peer shape")
        address = _ip(peer["address"])
        if address in peer_ids:
            _fail("Duplicate EOS MVPN peer")
        peer_ids.add(address)
        if type(peer["remote-as"]) is not int or not 1 <= peer["remote-as"] <= 4294967295:
            _fail("Invalid EOS MVPN peer ASN")
        if peer["update-source"] != "Loopback0" or peer["send-community-extended"] is not True:
            _fail("EOS MVPN peer needs the modeled loopback/extended-community settings")
        if peer["mvpn-active"] is not True or peer["vpn-ipv4-active"] is not True:
            _fail("EOS MVPN peer must be activated in both modeled address families")
    vrf = data["vrf"]
    if not isinstance(vrf, dict) or set(vrf) != {
        "name",
        "rd",
        "route-target-import",
        "route-target-export",
        "network",
        "tunnel-profile",
    }:
        _fail("Invalid EOS MVPN VRF shape")
    _name(vrf["name"])
    _rd(vrf["rd"])
    _name(vrf["tunnel-profile"])
    if vrf["tunnel-profile"] != data["tunnel-profile"]:
        _fail("EOS MVPN VRF refers to a different tunnel profile")
    for key in ("route-target-import", "route-target-export"):
        values = vrf[key]
        if (
            not isinstance(values, list)
            or not values
            or any(not isinstance(value, str) for value in values)
        ):
            _fail("EOS MVPN VRF needs unique import and export route targets")
        if len(set(values)) != len(values):
            _fail("EOS MVPN VRF needs unique import and export route targets")
        for value in values:
            _rd(value)
    networks = vrf["network"]
    if (
        not isinstance(networks, list)
        or not networks
        or any(not isinstance(value, str) for value in networks)
    ):
        _fail("EOS MVPN VRF needs unique IPv4 network statements")
    if len(set(networks)) != len(networks):
        _fail("EOS MVPN VRF needs unique IPv4 network statements")
    for value in networks:
        _prefix(value)


def _validate_dci(data):
    if not isinstance(data, dict) or set(data) != {
        "bgp-as",
        "domain-identifier",
        "dci-neighbor",
        "dci-vrf",
    }:
        _fail("Invalid EOS EVPN DCI shape")
    if type(data["bgp-as"]) is not int or not 1 <= data["bgp-as"] <= 4294967295:
        _fail("Invalid EOS DCI BGP ASN")
    domains = data["domain-identifier"]
    if not isinstance(domains, list) or len(domains) < 2:
        _fail("EOS DCI requires local and remote EVPN domain identifiers")
    local, remote = set(), set()
    for row in domains:
        if (
            not isinstance(row, dict)
            or set(row) != {"value", "remote"}
            or type(row["remote"]) is not bool
        ):
            _fail("Invalid EOS EVPN domain identifier")
        _rd(row["value"])
        target = remote if row["remote"] else local
        if row["value"] in remote | local:
            _fail("Duplicate EOS EVPN domain identifier")
        target.add(row["value"])
    if len(local) != 1 or not remote:
        _fail("EOS DCI requires exactly one local and at least one remote domain identifier")
    neighbors = data["dci-neighbor"]
    if not isinstance(neighbors, list) or not neighbors:
        _fail("EOS DCI requires an EVPN neighbor or peer-group reference")
    neighbor_names = set()
    remote_neighbor = False
    for row in neighbors:
        if (
            not isinstance(row, dict)
            or set(row) - {"name", "activate", "domain", "peer-group"}
            or "name" not in row
        ):
            _fail("Invalid EOS DCI EVPN neighbor")
        name = _name(row["name"])
        if "peer-group" in row and (
            row["peer-group"] is not True or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,62}", name)
        ):
            _fail("Invalid EOS DCI peer group")
        if not ("domain" in row or "activate" in row):
            _fail("Empty EOS DCI neighbor")
        if name in neighbor_names:
            _fail("Duplicate EOS DCI EVPN neighbor")
        neighbor_names.add(name)
        if "activate" in row and row["activate"] is not True:
            _fail("EOS DCI only models positive EVPN neighbor activation")
        if "domain" in row and row["domain"] != "remote":
            _fail("EOS DCI neighbor domain must be remote")
        if "activate" not in row and "domain" not in row:
            _fail("EOS DCI neighbor must carry a positive activation or remote-domain setting")
        remote_neighbor |= row.get("domain") == "remote"
    if not remote_neighbor:
        _fail("EOS DCI requires a remote-domain neighbor")
    vrfs = data["dci-vrf"]
    if not isinstance(vrfs, list) or not vrfs:
        _fail("EOS DCI requires at least one multi-domain VRF")
    names = set()
    for vrf in vrfs:
        if not isinstance(vrf, dict) or set(vrf) != {"name", "rd", "remote-rd", "dci-route-target"}:
            _fail("Invalid EOS DCI VRF")
        name = _name(vrf["name"])
        if name in names:
            _fail("Duplicate EOS DCI VRF")
        names.add(name)
        _rd(vrf["rd"])
        _rd(vrf["remote-rd"])
        rows = vrf["dci-route-target"]
        if not isinstance(rows, list) or len(rows) != 6:
            _fail("EOS DCI VRF needs all six modeled domain route targets")
        seen = set()
        for row in rows:
            if not isinstance(row, dict) or set(row) != {"context", "direction", "domain", "value"}:
                _fail("Invalid EOS DCI route-target")
            key = (row["context"], row["direction"], row["domain"])
            if key in seen or key not in {
                ("vrf", "import", "all"),
                ("vrf", "export", "all"),
                ("ipv4", "import", "local"),
                ("ipv4", "export", "local"),
                ("ipv4", "import", "remote"),
                ("ipv4", "export", "remote"),
            }:
                _fail("Duplicate or unsupported EOS DCI route-target scope")
            seen.add(key)
            _rd(row["value"])
        if len(seen) != 6:
            _fail("Incomplete EOS DCI route-target set")


class Projection:
    """Parse bounded RSVP-P2MP MVPN and Layer 3 EVPN DCI fragments."""

    def __init__(self, profile):
        if profile not in PROFILES:
            _fail("Unsupported EOS interconnect profile")
        self.profile = profile
        self.rsvp_p2mp = False
        self.tree = None
        self.tunnel_profile = None
        self.mvpn_bgp_as = None
        self.mvpn_peers = {}
        self.mvpn_vrf = None
        self._vrf_work = {}
        self.dci_bgp_as = None
        self.dci_domains = []
        self.dci_neighbors = {}
        self.dci_vrfs = {}
        self._mvpn_candidate = False
        self._dci_candidate = False
        self._bgp_roots = set()

    def prepare(self, statements):
        """Claim only explicit MVPN P2MP or EVPN domain-identifier fragments."""
        self._mvpn_candidate = any(
            (stmt.parents == ("mpls rsvp",) and stmt.command == "p2mp")
            or (
                len(stmt.parents) == 2
                and stmt.parents[1] == "address-family mvpn-ipv4"
                and stmt.command == "neighbor default encapsulation mpls protocol rsvp p2mp"
            )
            for stmt in statements
        )
        self._dci_candidate = any(
            len(stmt.parents) == 2
            and stmt.parents[1] == "address-family evpn"
            and re.fullmatch(r"domain identifier \S+(?: remote)?", stmt.command)
            for stmt in statements
        )
        if self._mvpn_candidate and self._dci_candidate:
            _fail("Mixed MVPN and DCI stanzas require separate review")
        self._bgp_roots = set()
        if self._mvpn_candidate:
            for stmt in statements:
                if stmt.parents and re.fullmatch(r"router bgp [0-9]+", stmt.parents[0]):
                    if (
                        stmt.parents == (stmt.parents[0], "address-family mvpn-ipv4")
                        or (
                            len(stmt.parents) >= 2
                            and stmt.parents[1]
                            in {"address-family mvpn-ipv4", "address-family vpn-ipv4"}
                        )
                        or (len(stmt.parents) >= 2 and stmt.parents[1].startswith("vrf "))
                    ):
                        self._bgp_roots.add(stmt.parents[0])
        if self._dci_candidate:
            for stmt in statements:
                if stmt.parents and re.fullmatch(r"router bgp [0-9]+", stmt.parents[0]):
                    if (len(stmt.parents) >= 2 and stmt.parents[1] == "address-family evpn") or (
                        len(stmt.parents) >= 2 and stmt.parents[1].startswith("vrf ")
                    ):
                        self._bgp_roots.add(stmt.parents[0])

    def consume(self, stmt):
        line, parents = stmt.command, stmt.parents
        if not parents:
            if line == "mpls rsvp" and self._mvpn_candidate:
                return True
            if line == "router traffic-engineering" and self._mvpn_candidate:
                return True
            if match := re.fullmatch(r"router bgp ([0-9]+)", line):
                if line not in self._bgp_roots:
                    return False
                asn = _asn(match[1])
                if self.mvpn_bgp_as is not None or self.dci_bgp_as is not None:
                    if asn not in {self.mvpn_bgp_as, self.dci_bgp_as}:
                        _fail("Multiple EOS BGP instances are outside this projection")
                self.mvpn_bgp_as = self.mvpn_bgp_as or asn
                self.dci_bgp_as = self.dci_bgp_as or asn
                return True
            return False
        if parents == ("mpls rsvp",):
            if not self._mvpn_candidate:
                return False
            if line == "p2mp":
                if self.rsvp_p2mp:
                    _fail("Duplicate RSVP P2MP enablement")
                self.rsvp_p2mp = True
                return True
            _fail("Unsupported MPLS RSVP command")
        if self._mvpn_candidate and parents == ("router traffic-engineering",) and line == "rsvp":
            return True
        if self._mvpn_candidate and parents == ("router traffic-engineering",):
            _fail("Unsupported traffic-engineering command in selected EOS MVPN configuration")
        if (
            self._mvpn_candidate
            and len(parents) == 2
            and parents[:2] == ("router traffic-engineering", "rsvp")
        ):
            if match := re.fullmatch(r"tree (\S+) dynamic", line):
                if self.tree is not None:
                    _fail("Duplicate or unsupported RSVP P2MP tree")
                self.tree = {"name": _name(match[1]), "kind": "dynamic"}
                return True
            if match := re.fullmatch(r"tunnel profile (\S+) p2mp", line):
                if self.tunnel_profile is not None:
                    _fail("Duplicate RSVP P2MP tunnel profile")
                self.tunnel_profile = {"name": _name(match[1]), "tree": None}
                return True
            _fail("Unsupported RSVP P2MP configuration")
        if self._mvpn_candidate and (
            len(parents) == 3
            and parents[:2] == ("router traffic-engineering", "rsvp")
            and parents[2].startswith("tunnel profile ")
        ):
            match = re.fullmatch(r"tunnel profile (\S+) p2mp", parents[2])
            if not match or self.tunnel_profile is None or match[1] != self.tunnel_profile["name"]:
                _fail("Malformed RSVP P2MP profile context")
            if tree := re.fullmatch(r"tree (\S+)", line):
                if self.tunnel_profile["tree"] is not None:
                    _fail("Duplicate RSVP P2MP tree reference")
                self.tunnel_profile["tree"] = _name(tree[1])
                return True
            _fail("Unsupported RSVP P2MP profile command")
        if parents and parents[0] in self._bgp_roots:
            if self._consume_bgp(parents, line):
                return True
            _fail("Unsupported BGP command in selected EOS interconnect configuration")
        return False

    def _consume_bgp(self, parents, line):
        bgp = parents[0]
        if not re.fullmatch(r"router bgp [0-9]+", bgp):
            _fail("Malformed EOS BGP context")
        if len(parents) == 1:
            if self._mvpn_candidate and (
                match := re.fullmatch(r"neighbor (\S+) remote-as ([0-9]+)", line)
            ):
                address = _ip(match[1])
                peer = self.mvpn_peers.setdefault(address, {"address": address})
                if "remote-as" in peer:
                    _fail("Duplicate EOS BGP peer remote-as")
                peer["remote-as"] = _asn(match[2])
                return True
            if self._mvpn_candidate and (
                match := re.fullmatch(r"neighbor (\S+) update-source (\S+)", line)
            ):
                address = _ip(match[1])
                peer = self.mvpn_peers.setdefault(address, {"address": address})
                if "update-source" in peer:
                    _fail("Duplicate EOS BGP update-source")
                peer["update-source"] = _name(match[2])
                return True
            if self._mvpn_candidate and (
                match := re.fullmatch(r"neighbor (\S+) send-community extended", line)
            ):
                address = _ip(match[1])
                peer = self.mvpn_peers.setdefault(address, {"address": address})
                if peer.get("send-community-extended"):
                    _fail("Duplicate EOS BGP send-community")
                peer["send-community-extended"] = True
                return True
            if self._dci_candidate and (match := re.fullmatch(r"neighbor (\S+) peer group", line)):
                name = _name(match[1])
                peer = self.dci_neighbors.setdefault(name, {"name": name})
                if "peer-group" in peer:
                    _fail("Repeated EOS DCI peer group")
                peer["peer-group"] = True
                return True
            if (self._mvpn_candidate or self._dci_candidate) and (
                match := re.fullmatch(r"vrf (\S+)", line)
            ):
                name = _name(match[1])
                if name in self._vrf_work:
                    _fail("Duplicate EOS BGP VRF")
                self._vrf_work[name] = {
                    "name": name,
                    "route-target-import": [],
                    "route-target-export": [],
                    "network": [],
                    "tunnel-profile": None,
                }
                self.dci_vrfs[name] = {"name": name, "dci-route-target": []}
                self._active_vrf = name
                return True
            if (self._dci_candidate and line == "address-family evpn") or (
                self._mvpn_candidate
                and line in {"address-family mvpn-ipv4", "address-family vpn-ipv4"}
            ):
                return True
            return False
        if self._dci_candidate and len(parents) == 2 and parents[1] == "address-family evpn":
            if match := re.fullmatch(r"neighbor (\S+) activate", line):
                name = _name(match[1])
                row = self.dci_neighbors.setdefault(name, {"name": name})
                if row.get("activate"):
                    _fail("Duplicate EVPN neighbor activation")
                row["activate"] = True
                return True
            if match := re.fullmatch(r"neighbor (\S+) domain remote", line):
                name = _name(match[1])
                row = self.dci_neighbors.setdefault(name, {"name": name})
                if "domain" in row:
                    _fail("Duplicate EVPN neighbor domain")
                row["domain"] = "remote"
                return True
            if match := re.fullmatch(r"domain identifier (\S+)( remote)?", line):
                row = {"value": _rd(match[1]), "remote": bool(match[2])}
                if row in self.dci_domains:
                    _fail("Duplicate EVPN domain identifier")
                self.dci_domains.append(row)
                return True
            return False
        if (
            self._mvpn_candidate
            and len(parents) == 2
            and parents[1]
            in {
                "address-family mvpn-ipv4",
                "address-family vpn-ipv4",
            }
        ):
            af = parents[1].removeprefix("address-family ")
            if match := re.fullmatch(r"neighbor (\S+) activate", line):
                address = _ip(match[1])
                peer = self.mvpn_peers.setdefault(address, {"address": address})
                key = "mvpn-active" if af == "mvpn-ipv4" else "vpn-ipv4-active"
                if key in peer:
                    _fail("Duplicate MVPN neighbor activation")
                peer[key] = True
                return True
            if (
                af == "mvpn-ipv4"
                and line == "neighbor default encapsulation mpls protocol rsvp p2mp"
            ):
                if getattr(self, "mvpn_encapsulation", False):
                    _fail("Duplicate MVPN default encapsulation")
                self.mvpn_encapsulation = True
                return True
            return False
        if (
            (self._mvpn_candidate or self._dci_candidate)
            and len(parents) == 2
            and parents[1].startswith("vrf ")
        ):
            name = parents[1].removeprefix("vrf ")
            mvpn_vrf = self._vrf_work.get(name)
            dci_vrf = self.dci_vrfs.get(name)
            if name != getattr(self, "_active_vrf", None) or mvpn_vrf is None or dci_vrf is None:
                _fail("Malformed EOS BGP VRF context")
            if match := re.fullmatch(r"rd (\S+)", line):
                if "rd" in mvpn_vrf or "rd" in dci_vrf:
                    _fail("Duplicate EOS BGP VRF RD")
                mvpn_vrf["rd"] = _rd(match[1])
                dci_vrf["rd"] = _rd(match[1])
                return True
            if match := re.fullmatch(r"rd evpn domain remote (\S+)", line):
                if "remote-rd" in dci_vrf:
                    _fail("Duplicate EOS remote-domain RD")
                dci_vrf["remote-rd"] = _rd(match[1])
                return True
            if self._mvpn_candidate and (
                match := re.fullmatch(r"route-target (import|export) vpn-ipv4 (\S+)", line)
            ):
                values = mvpn_vrf["route-target-" + match[1]]
                target = _rd(match[2])
                if target in values:
                    _fail("Duplicate EOS MVPN route target")
                values.append(target)
                return True
            if self._dci_candidate and (
                match := re.fullmatch(r"route-target (import|export) evpn domain all (\S+)", line)
            ):
                _append_dci_rt(dci_vrf, "vrf", match[1], "all", match[2])
                return True
            if self._mvpn_candidate and (match := re.fullmatch(r"network (\S+)", line)):
                prefix = _prefix(match[1])
                if prefix in mvpn_vrf["network"]:
                    _fail("Duplicate EOS MVPN network")
                mvpn_vrf["network"].append(prefix)
                return True
            if self._mvpn_candidate and line == "mvpn-ipv4":
                if self.mvpn_vrf is not None:
                    _fail("Only one EOS MVPN VRF is supported")
                self.mvpn_vrf = mvpn_vrf
                return True
            if self._dci_candidate and line == "address-family ipv4":
                return True
            return False
        if (
            self._mvpn_candidate
            and len(parents) == 3
            and parents[1].startswith("vrf ")
            and parents[2] == "mvpn-ipv4"
        ):
            if match := re.fullmatch(r"rsvp p2mp tunnel profile (\S+)", line):
                work = self._vrf_work[parents[1].removeprefix("vrf ")]
                if work["tunnel-profile"] is not None:
                    _fail("Duplicate MVPN VRF tunnel profile")
                work["tunnel-profile"] = _name(match[1])
                return True
            return False
        if self._dci_candidate and (
            len(parents) == 3
            and parents[1].startswith("vrf ")
            and parents[2] == "address-family ipv4"
        ):
            if match := re.fullmatch(
                r"route-target (import|export) evpn(?: domain (remote|all))? (\S+)", line
            ):
                domain = match[2] or "local"
                _append_dci_rt(
                    self.dci_vrfs[parents[1].removeprefix("vrf ")],
                    "ipv4",
                    match[1],
                    domain,
                    match[3],
                )
                return True
            return False
        return False

    def data(self):
        data = {"profile": self.profile}
        if self.rsvp_p2mp or self.tree or self.tunnel_profile or self.mvpn_vrf or self.mvpn_peers:
            if (
                len(self._vrf_work) != 1
                or not self.rsvp_p2mp
                or self.tree is None
                or self.tunnel_profile is None
                or self.tunnel_profile["tree"] != self.tree["name"]
                or self.mvpn_bgp_as is None
                or not getattr(self, "mvpn_encapsulation", False)
                or self.mvpn_vrf is None
                or not self.mvpn_vrf.get("tunnel-profile")
            ):
                _fail("Incomplete EOS RSVP-P2MP MVPN projection")
            peers = list(self.mvpn_peers.values())
            for peer in peers:
                if set(peer) != {
                    "address",
                    "remote-as",
                    "update-source",
                    "send-community-extended",
                    "mvpn-active",
                    "vpn-ipv4-active",
                }:
                    _fail("EOS MVPN peer needs both address families and peer prerequisites")
            mvpn = {
                "bgp-as": self.mvpn_bgp_as,
                "peer": peers,
                "tree": self.tree["name"],
                "tunnel-profile": self.tunnel_profile["name"],
                "vrf": self.mvpn_vrf,
            }
            validate({"profile": "eos", "vpn-multicast": mvpn})
            data["vpn-multicast"] = mvpn
        dci_vrfs = list(self.dci_vrfs.values())
        if self.dci_domains or self.dci_neighbors or any("remote-rd" in row for row in dci_vrfs):
            if self.dci_bgp_as is None:
                _fail("EOS DCI is missing BGP ASN")
            dci = {
                "bgp-as": self.dci_bgp_as,
                "domain-identifier": self.dci_domains,
                "dci-neighbor": list(self.dci_neighbors.values()),
                "dci-vrf": dci_vrfs,
            }
            validate({"profile": "eos", "evpn-dci": dci})
            data["evpn-dci"] = dci
        return validate(data) if len(data) > 1 else None


def _append_dci_rt(vrf, context, direction, domain, value):
    row = {"context": context, "direction": direction, "domain": domain, "value": _rd(value)}
    if row in vrf["dci-route-target"]:
        _fail("Duplicate EOS DCI route target")
    vrf["dci-route-target"].append(row)


def render(profile, data):
    if profile != "eos":
        _fail("Unsupported EOS interconnect profile")
    validate(data)
    lines = []
    if "vpn-multicast" in data:
        mvpn = data["vpn-multicast"]
        lines.extend(("mpls rsvp", "   p2mp", "router traffic-engineering", "   rsvp"))
        lines.extend(
            (
                f"      tree {mvpn['tree']} dynamic",
                f"      tunnel profile {mvpn['tunnel-profile']} p2mp",
                f"         tree {mvpn['tree']}",
            )
        )
        lines.append(f"router bgp {mvpn['bgp-as']}")
        for peer in mvpn["peer"]:
            lines.extend(
                (
                    f"   neighbor {peer['address']} remote-as {peer['remote-as']}",
                    f"   neighbor {peer['address']} update-source {peer['update-source']}",
                    f"   neighbor {peer['address']} send-community extended",
                )
            )
        lines.append("   address-family mvpn-ipv4")
        for peer in mvpn["peer"]:
            lines.append(f"      neighbor {peer['address']} activate")
        lines.append("      neighbor default encapsulation mpls protocol rsvp p2mp")
        lines.append("   address-family vpn-ipv4")
        for peer in mvpn["peer"]:
            lines.append(f"      neighbor {peer['address']} activate")
        vrf = mvpn["vrf"]
        lines.extend((f"   vrf {vrf['name']}", f"      rd {vrf['rd']}"))
        for target in vrf["route-target-import"]:
            lines.append(f"      route-target import vpn-ipv4 {target}")
        for target in vrf["route-target-export"]:
            lines.append(f"      route-target export vpn-ipv4 {target}")
        for network in vrf["network"]:
            lines.append(f"      network {network}")
        lines.extend(
            ("      mvpn-ipv4", f"         rsvp p2mp tunnel profile {vrf['tunnel-profile']}")
        )
    if "evpn-dci" in data:
        dci = data["evpn-dci"]
        lines.append(f"router bgp {dci['bgp-as']}")
        for peer in dci["dci-neighbor"]:
            if peer.get("peer-group"):
                lines.append(f"   neighbor {peer['name']} peer group")
        lines.append("   address-family evpn")
        for peer in dci["dci-neighbor"]:
            if peer.get("activate"):
                lines.append(f"      neighbor {peer['name']} activate")
            if peer.get("domain"):
                lines.append(f"      neighbor {peer['name']} domain remote")
        for domain in dci["domain-identifier"]:
            lines.append(
                f"      domain identifier {domain['value']}"
                + (" remote" if domain["remote"] else "")
            )
        for vrf in dci["dci-vrf"]:
            lines.extend(
                (
                    f"   vrf {vrf['name']}",
                    f"      rd {vrf['rd']}",
                    f"      rd evpn domain remote {vrf['remote-rd']}",
                )
            )
            for target in vrf["dci-route-target"]:
                if target["context"] == "vrf":
                    lines.append(
                        f"      route-target {target['direction']} evpn domain all {target['value']}"
                    )
            lines.append("      address-family ipv4")
            for target in vrf["dci-route-target"]:
                if target["context"] == "ipv4":
                    suffix = "" if target["domain"] == "local" else f" domain {target['domain']}"
                    lines.append(
                        f"         route-target {target['direction']} evpn{suffix} {target['value']}"
                    )
    return "\n".join(lines) + "\n"
