"""Profile-specific EIGRP process, family, interface and topology contexts."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .model import ConfigError, ip
from .sdwan import is_service_vpn

IOS = {"ios", "iosxe"}
MANAGED = "iosxe_sdwan"
PROFILES = IOS | {MANAGED, "nxos", "iosxr"}
METRIC = ("bandwidth", "delay", "reliability", "load", "mtu")
NAMED = re.compile(
    r"address-family (ipv4|ipv6)( unicast)?(?: vrf (\S+))?( unicast)? autonomous-system ([1-9][0-9]{0,4})"
)


def _set(row, key, value):
    if key in row:
        raise ConfigError("Repeated EIGRP setting")
    row[key] = value


def _syntax(profile, tag):
    if profile not in PROFILES or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}", tag):
        raise ConfigError("Unsupported EIGRP process or platform")
    if profile == "nxos" and not re.fullmatch(r"[a-zA-Z0-9]{1,20}", tag):
        raise ConfigError("Invalid NX-OS EIGRP instance tag")
    if profile == "iosxr" and not (re.fullmatch(r"[1-9][0-9]{0,4}", tag) and int(tag) <= 65535):
        raise ConfigError("Invalid IOS XR EIGRP AS number")
    if profile in {"nxos", "iosxr"}:
        return profile
    if tag.isdecimal():
        if profile == MANAGED or tag.startswith("0") or int(tag) > 65535:
            raise ConfigError("Invalid classic EIGRP process")
        return "classic"
    return "named"


def _link_name(value):
    m = re.fullmatch(r"([A-Za-z][A-Za-z-]*) ([0-9]+(?:/[0-9]+){1,3}(?:\.[0-9]+)?)", value)
    if m:
        return m[1] + m[2]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", value):
        raise ConfigError("Unsupported EIGRP interface")
    return value


def _settings(cfg, cmd, mode, profile):
    if mode in {"classic", "named"}:
        if m := re.fullmatch(r"network (\S+)(?: (\S+))?", cmd):
            cfg.setdefault("eigrp-network", []).append(
                {
                    "address": ip(m[1], family=4),
                    "wildcard": ip(m[2], family=4) if m[2] else "implicit",
                }
            )
            return True
        if profile == MANAGED:
            return False
        if m := re.fullmatch(r"eigrp stub(?: (.+))?", cmd):
            _set(cfg, "stub", {"advertise": m[1].split()} if m[1] else {})
            return True
        if mode == "classic":
            if m := re.fullmatch(r"(no )?passive-interface (\S+)", cmd):
                if m[2] == "default":
                    _set(cfg, "passive-default", not m[1])
                else:
                    cfg.setdefault("eigrp-passive", []).append(
                        {"name": _link_name(m[2]), "passive": not m[1]}
                    )
                return True
            if cmd in {"auto-summary", "no auto-summary"}:
                _set(cfg, "auto-summary", cmd == "auto-summary")
                return True
    if mode in {"classic", "topology", "nxos-family"} and profile != MANAGED:
        if m := re.fullmatch(r"(variance|maximum-paths) ([1-9][0-9]{0,2})", cmd):
            if mode == "nxos-family" and m[1] != "maximum-paths":
                return False
            _set(cfg, m[1], int(m[2]))
            return True
    if mode == "nxos-family":
        if m := re.fullmatch(r"autonomous-system ([1-9][0-9]{0,4})", cmd):
            _set(cfg, "autonomous-system", int(m[1]))
            return True
        if m := re.fullmatch(r"redistribute static route-map (\S+)", cmd):
            _set(cfg, "redistribute-static-map", m[1])
            return True
        return False
    if mode == "topology":
        if profile == MANAGED and cmd == "redistribute omp":
            _set(cfg, "redistribute-omp", {})
            return True
        if profile == MANAGED and (m := re.fullmatch(r"table-map (\S+)( filter)?", cmd)):
            _set(cfg, "eigrp-table-map", {"name": m[1], "filter": bool(m[2])})
            return True
        if cmd == "redistribute static":
            _set(cfg, "redistribute-static", True)
            return True
        if profile == MANAGED and (
            m := re.fullmatch(r"redistribute omp metric ((?:[0-9]{1,10} ){4}[0-9]{1,10})", cmd)
        ):
            _set(cfg, "redistribute-omp", dict(zip(METRIC, map(int, m[1].split()), strict=True)))
            return True
        return False
    if mode in {"nxos", "iosxr"} and (
        m := re.fullmatch(r"autonomous-system ([1-9][0-9]{0,4})", cmd)
    ):
        _set(cfg, "autonomous-system", int(m[1]))
        return True
    prefix = "eigrp " if mode in {"classic", "named"} else ""
    if m := re.fullmatch(prefix + r"router-id (\S+)", cmd):
        _set(cfg, "router-id", ip(m[1], family=4))
        return True
    return False


def _family_key(mode, head, vrf):
    if mode == "named":
        m = NAMED.fullmatch(head)
        if not m or (m[2] and m[4]) or m[3] == "default":
            raise ConfigError("Invalid EIGRP address-family header")
        return m[1], m[3] or "default", bool(m[2] or m[4]), int(m[5])
    m = re.fullmatch(r"address-family (ipv4|ipv6)( unicast)?", head)
    if not m or mode not in {"nxos", "iosxr"}:
        raise ConfigError("Unrecognized EIGRP address family")
    return m[1], vrf, bool(m[2]), None


@dataclass
class Projection:
    processes: dict = field(default_factory=dict)
    families: dict = field(default_factory=dict)
    links: dict = field(default_factory=dict)
    vrfs: set = field(default_factory=set)
    active: tuple | None = None
    submode: str | None = None

    def _subcommand(self, profile, mode, family, path):
        header, *tail = path
        if header == "topology base" and mode == "named":
            if not tail:
                self.submode = "topology"
                _set(family, "base-topology", {})
                return True
            return len(tail) == 1 and _settings(
                family["base-topology"], tail[0], "topology", profile
            )
        prefix = "af-interface " if mode == "named" else "interface "
        if mode in {"named", "iosxr"} and header.startswith(prefix):
            name = _link_name(header[len(prefix) :])
            key = (*self.active, name)
            if not tail:
                self.submode = "interface"
                row = {"name": name}
                _set(self.links, key, row)
                family.setdefault("eigrp-interface", []).append(row)
                return True
            if len(tail) != 1 or key not in self.links:
                return False
            cfg = self.links[key].setdefault("config", {})
            cmd = tail[0]
            if m := re.fullmatch(
                r"(hello-interval|hold-time|bandwidth-percent) ([1-9][0-9]{0,4})", cmd
            ):
                if profile == MANAGED and m[1] == "bandwidth-percent":
                    return False
                _set(cfg, m[1], int(m[2]))
                return True
            if m := re.fullmatch(r"(no )?(split-horizon|passive-interface)", cmd):
                if profile == MANAGED and m[2] == "passive-interface":
                    return False
                _set(cfg, m[2].removesuffix("-interface"), not m[1])
                return True
            return False
        if tail:
            return False
        if mode == "named" and header in {"exit-af-interface", "exit-af-topology"}:
            expected = header.removeprefix("exit-af-")
            if self.submode != expected:
                return False
            self.submode = None
            return True
        self.submode = None
        return _settings(
            family.setdefault("config", {}),
            header,
            "nxos-family" if mode == "nxos" else mode,
            profile,
        )

    def cli(self, profile, stmt):
        head, *tail = (*stmt.parents, stmt.command)
        m = re.fullmatch(r"router eigrp (\S+)", head)
        if not m:
            return False
        tag = m[1]
        mode = _syntax(profile, tag)
        if not tail:
            _set(self.processes, tag, {"id": tag, "syntax": mode, "profile": profile})
            self.active = self.submode = None
            return True
        process = self.processes[tag]
        vrf = "default"
        if mode == "iosxr" and tail[0].startswith("vrf "):
            vrf = tail.pop(0)[4:]
            if vrf == "default":
                return False
            if not tail:
                if (tag, vrf) in self.vrfs:
                    return False
                self.vrfs.add((tag, vrf))
                self.active = None
                return True
        if tail == ["exit-address-family"]:
            if mode != "named" or not self.active or self.active[0] != tag:
                return False
            self.active = self.submode = None
            return True
        if tail[0].startswith("address-family "):
            name, vrf, unicast, asn = _family_key(mode, tail[0], vrf)
            key = (tag, name, vrf)
            if len(tail) == 1:
                row = {"family": name, "vrf": vrf, "unicast": unicast}
                if mode == "named" and re.search(r" vrf \S+ unicast autonomous-system ", tail[0]):
                    row["unicast-after-vrf"] = True
                if asn is not None:
                    row["config"] = {"autonomous-system": asn}
                _set(self.families, key, row)
                process.setdefault("eigrp-family", []).append(row)
                self.active = key
                self.submode = None
                return True
            if key != self.active:
                return False
            return self._subcommand(profile, mode, self.families[key], tail[1:])
        if len(tail) != 1 or mode not in {"classic", "nxos"}:
            return False
        self.active = self.submode = None
        return _settings(process.setdefault("config", {}), tail[0], mode, profile)

    def data(self):
        if self.vrfs - {(tag, vrf) for tag, _, vrf in self.families}:
            raise ConfigError("EIGRP VRF without a family")
        return list(self.processes.values())


def interface(profile, cfg, line):
    if profile != "nxos" or not (
        m := re.fullmatch(r"(ip|ipv6) (router|passive-interface) eigrp (\S+)", line)
    ):
        return False
    family = "ipv4" if m[1] == "ip" else "ipv6"
    entries = cfg.setdefault("nxos-eigrp", [])
    row = next((e for e in entries if e["family"] == family), None)
    if row is None:
        row = {"family": family, "process": m[3]}
        entries.append(row)
    if row["process"] != m[3]:
        raise ConfigError("Conflicting EIGRP interface process")
    _set(row, "participate" if m[2] == "router" else "passive", True)
    return True


def _allowed(container, valid):
    if container.keys() - valid:
        raise ConfigError("EIGRP setting outside the selected syntax")


def validate(processes, interfaces):
    for item in interfaces:
        for row in item["config"].get("nxos-eigrp", []):
            _syntax("nxos", row["process"])
            values = [row[k] for k in ("participate", "passive") if k in row]
            if not values or not all(values):
                raise ConfigError("NX-OS EIGRP bindings need an explicit supported action")
    for proc in processes:
        profile, mode = proc["profile"], proc["syntax"]
        if mode != _syntax(profile, proc["id"]):
            raise ConfigError("EIGRP syntax does not match its profile and identifier")
        cfg = proc.get("config", {})
        if mode == "classic":
            _allowed(
                cfg,
                {
                    "router-id",
                    "eigrp-network",
                    "passive-default",
                    "eigrp-passive",
                    "stub",
                    "variance",
                    "maximum-paths",
                    "auto-summary",
                },
            )
        elif mode == "nxos":
            _allowed(cfg, {"router-id", "autonomous-system"})
        else:
            _allowed(cfg, set())
        _validate_settings(cfg)
        families = proc.get("eigrp-family", [])
        if (mode == "classic" and families) or (mode in {"iosxr", "named"} and not families):
            raise ConfigError("Inconsistent EIGRP address-family hierarchy")
        for af in families:
            vrf = af["vrf"]
            if "unicast-after-vrf" in af and not (
                mode == "named" and vrf != "default" and af["unicast"] and af["unicast-after-vrf"]
            ):
                raise ConfigError("Invalid unicast qualifier position")
            settings = af.get("config", {})
            _validate_settings(settings)
            if mode == "named":
                if "autonomous-system" not in settings:
                    raise ConfigError("An EIGRP named family requires a system number")
                if profile == MANAGED:
                    if not is_service_vpn(vrf) or (af["family"] == "ipv6" and not af["unicast"]):
                        raise ConfigError(
                            "Managed EIGRP requires a service VPN and explicit IPv6 unicast"
                        )
                    _allowed(settings, {"autonomous-system", "eigrp-network"})
                else:
                    _allowed(settings, {"autonomous-system", "router-id", "eigrp-network", "stub"})
                if af["family"] != "ipv4" and "eigrp-network" in settings:
                    raise ConfigError("EIGRP network wildcard statements require IPv4")
                topology = af.get("base-topology", {})
                if profile == MANAGED:
                    _allowed(
                        topology, {"redistribute-omp", "redistribute-static", "eigrp-table-map"}
                    )
                    metric = topology.get("redistribute-omp", {})
                    if metric and set(metric) != set(METRIC):
                        raise ConfigError("Incomplete OMP redistribution metric")
                    if af["family"] == "ipv6" and (
                        metric or "redistribute-static" in topology or "eigrp-interface" in af
                    ):
                        raise ConfigError("Unqualified IPv6 service VPN operation")
                elif {"redistribute-omp", "eigrp-table-map"} & topology.keys():
                    raise ConfigError("OMP redistribution requires managed IOS XE")
                if topology.get("redistribute-static") is False:
                    raise ConfigError("Explicit removal requires a change operation")
            elif mode == "nxos":
                if (
                    vrf != "default"
                    or not af["unicast"]
                    or {"base-topology", "eigrp-interface"} & af.keys()
                ):
                    raise ConfigError("Unsupported NX-OS EIGRP family")
                _allowed(
                    settings, {"autonomous-system", "maximum-paths", "redistribute-static-map"}
                )
            elif mode == "iosxr":
                if "base-topology" in af:
                    raise ConfigError("IOS XR uses its address-family hierarchy")
                _allowed(settings, {"router-id", "autonomous-system"})
            for link in af.get("eigrp-interface", []):
                _link_name(link["name"])
                if profile == MANAGED:
                    _allowed(
                        link.get("config", {}), {"hello-interval", "hold-time", "split-horizon"}
                    )
                elif mode == "iosxr":
                    _allowed(
                        link.get("config", {}),
                        {
                            "bandwidth-percent",
                            "hello-interval",
                            "hold-time",
                            "split-horizon",
                            "passive",
                        },
                    )


def _validate_settings(cfg):
    if "router-id" in cfg:
        ip(cfg["router-id"], family=4)
    for row in cfg.get("eigrp-network", []):
        ip(row["address"], family=4)
        if row["wildcard"] != "implicit":
            ip(row["wildcard"], family=4)
    for row in cfg.get("eigrp-passive", []):
        if row["name"] == "default":
            raise ConfigError("Default passive setting has its own EIGRP field")
        _link_name(row["name"])
    advertised = cfg.get("stub", {}).get("advertise", [])
    if "receive-only" in advertised and len(advertised) > 1:
        raise ConfigError("A receive-only EIGRP stub cannot advertise route types")


def _toggle(value, cmd):
    return ("" if value else "no ") + cmd


def _settings_lines(cfg, mode):
    if "autonomous-system" in cfg and mode != "named":
        yield f"autonomous-system {cfg['autonomous-system']}"
    if "router-id" in cfg:
        prefix = "eigrp " if mode in {"classic", "named"} else ""
        yield prefix + "router-id " + cfg["router-id"]
    for row in cfg.get("eigrp-network", []):
        suffix = "" if row["wildcard"] == "implicit" else " " + row["wildcard"]
        yield "network " + row["address"] + suffix
    if "auto-summary" in cfg:
        yield _toggle(cfg["auto-summary"], "auto-summary")
    if "passive-default" in cfg:
        yield _toggle(cfg["passive-default"], "passive-interface default")
    for row in cfg.get("eigrp-passive", []):
        yield _toggle(row["passive"], "passive-interface " + row["name"])
    for key in ("variance", "maximum-paths"):
        if key in cfg:
            yield f"{key} {cfg[key]}"
    if "stub" in cfg:
        yield " ".join(["eigrp stub", *cfg["stub"].get("advertise", [])])
    if "redistribute-static-map" in cfg:
        yield "redistribute static route-map " + cfg["redistribute-static-map"]
    if mapping := cfg.get("eigrp-table-map"):
        yield "table-map " + mapping["name"] + (" filter" if mapping["filter"] else "")
    if cfg.get("redistribute-static"):
        yield "redistribute static"
    if "redistribute-omp" in cfg and not cfg["redistribute-omp"]:
        yield "redistribute omp"
    elif "redistribute-omp" in cfg:
        yield "redistribute omp metric " + " ".join(
            str(cfg["redistribute-omp"][key]) for key in METRIC
        )


def interface_lines(cfg):
    for row in cfg.get("nxos-eigrp", []):
        protocol = "ip" if row["family"] == "ipv4" else "ipv6"
        for key, token in (("participate", "router"), ("passive", "passive-interface")):
            if row.get(key):
                yield f" {protocol} {token} eigrp {row['process']}"


def _family_lines(af, mode):
    cfg = af.get("config", {})
    header = "address-family " + af["family"]
    if af["unicast"] and not af.get("unicast-after-vrf"):
        header += " unicast"
    if mode == "named":
        if af["vrf"] != "default":
            header += " vrf " + af["vrf"]
        if af.get("unicast-after-vrf"):
            header += " unicast"
        header += f" autonomous-system {cfg['autonomous-system']}"
    yield header
    for setting in _settings_lines(cfg, mode):
        yield " " + setting
    for link in af.get("eigrp-interface", []):
        yield (" af-interface " if mode == "named" else " interface ") + link["name"]
        attrs = link.get("config", {})
        for key in ("hello-interval", "hold-time", "bandwidth-percent"):
            if key in attrs:
                yield f"  {key} {attrs[key]}"
        for key, cmd in (("split-horizon", "split-horizon"), ("passive", "passive-interface")):
            if key in attrs:
                yield "  " + _toggle(attrs[key], cmd)
        if mode == "named":
            yield " exit-af-interface"
    if "base-topology" in af:
        yield " topology base"
        for setting in _settings_lines(af["base-topology"], "topology"):
            yield "  " + setting
        yield " exit-af-topology"
    if mode == "named":
        yield "exit-address-family"


def settings(profile, processes):
    for proc in processes:
        if proc["profile"] != profile:
            raise ConfigError("EIGRP process requires the original profile")
        mode = proc["syntax"]
        yield "router eigrp " + proc["id"]
        for line in _settings_lines(proc.get("config", {}), mode):
            yield " " + line
        groups = {}
        for af in proc.get("eigrp-family", []):
            groups.setdefault(af["vrf"], []).append(af)
        for vrf, families in groups.items():
            depth = " "
            if mode == "iosxr" and vrf != "default":
                yield " vrf " + vrf
                depth = "  "
            for af in families:
                for line in _family_lines(af, mode):
                    yield depth + line
        yield "!"
