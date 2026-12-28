"""Profile-specific Ethernet Link OAM, CFM, and EOS link-fault signaling."""

from __future__ import annotations

import re

from .model import ConfigError
from .native import Statement

PROFILES = {"ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr", "eos"}
LINK_PROFILES = {"ios", "iosxe_sdwan", "nxos"}
CFM_PROFILES = {"iosxe", "iosxr", "iosxe_sdwan"}
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,31}")
IFACE = re.compile(
    r"(?i)(?:(?:GigabitEthernet|TenGigE|Ethernet|Gi|Te|Eth)"
    r"[0-9]+(?:/[0-9]+){0,4})"
)
INTERVALS = {"100ms", "1s", "10s", "1m", "10m"}


def _fail(message: str = "Unsupported or malformed Ethernet OAM configuration") -> None:
    raise ConfigError(message)


def _name(value: str) -> str:
    if not isinstance(value, str) or not NAME.fullmatch(value):
        _fail("Invalid Ethernet OAM name")
    return value


def _port_name(value: str) -> str:
    if not isinstance(value, str) or not IFACE.fullmatch(value):
        _fail("Ethernet OAM requires a supported physical Ethernet interface")
    return value


def _uint(value: str, low: int, high: int) -> int:
    if not isinstance(value, str) or not re.fullmatch(r"(?:0|[1-9][0-9]{0,9})", value):
        _fail("Invalid Ethernet OAM numeric value")
    result = int(value)
    if not low <= result <= high:
        _fail("Ethernet OAM numeric value out of range")
    return result


def _put(row: dict, key: str, value) -> None:
    if key in row:
        _fail("Duplicate or conflicting Ethernet OAM setting")
    row[key] = value


def _find(rows: list, key: str, value) -> dict:
    for row in rows:
        if row[key] == value:
            return row
    row = {key: value}
    rows.append(row)
    return row


def _port(data: dict, name: str) -> dict:
    return _find(data.setdefault("oam-port", []), "name", _port_name(name))


def _domain(data: dict, name: str, level: int, mdid: str | None = None) -> dict:
    row = _find(data.setdefault("cfm-domain", []), "name", _name(name))
    if "level" in row and row["level"] != level:
        _fail("Conflicting CFM domain level")
    row["level"] = level
    if mdid is not None:
        _put(row, "id-string", _name(mdid))
    return row


def _service(domain: dict, name: str, kind: str, vlan: int | None = None) -> dict:
    row = _find(domain.setdefault("service", []), "name", _name(name))
    _put(row, "kind", kind)
    if kind in {"vlan", "evc-vlan"}:
        if type(vlan) is not int or not 1 <= vlan <= 4094:
            _fail("Invalid CFM VLAN")
        _put(row, "vlan-id", vlan)
    elif kind != "down-meps" or vlan is not None:
        _fail("Unsupported CFM service kind")
    return row


def _interval(service: dict, interval: str, loss: int | None) -> None:
    if interval not in INTERVALS:
        _fail("Unsupported CFM continuity-check interval")
    _put(service, "interval", interval)
    if loss is not None:
        if type(loss) is not int or not 2 <= loss <= 255:
            _fail("Invalid CFM continuity-check loss threshold")
        _put(service, "loss-threshold", loss)


class Projection:
    """Collect only the reviewed OAM statements from one CLI profile."""

    def __init__(self, profile: str):
        if profile not in PROFILES:
            _fail("Unsupported Ethernet OAM profile")
        self.profile = profile
        self.tree = {"profile": profile}
        self._eos_profile = None
        self._eos_link_error = False
        self._active_domain = None
        self._active_service = None
        self._active_domain_header = None
        self._active_service_header = None
        self._cfm_enabled = False
        self._managed_domains_seen: set[str] = set()

    def data(self) -> dict | None:
        if set(self.tree) == {"profile"}:
            return None
        validate(self.tree)
        return self.tree

    def _eos(self, statement: Statement) -> bool:
        line, parents = statement.command, statement.parents
        if not parents and line == "monitor ethernet oam":
            return True
        if line == "exit" and (self._eos_profile or self._eos_link_error):
            if self._eos_link_error:
                self._eos_link_error = False
            else:
                self._eos_profile = None
            return True
        if line.startswith("profile ") and "monitor ethernet oam" in parents:
            name = _name(line.removeprefix("profile "))
            _find(self.tree.setdefault("lfs-profile", []), "name", name)
            self._eos_profile = name
            self._eos_link_error = False
            return True
        if line == "link-error" and self._eos_profile:
            self._eos_link_error = True
            return True
        if not self._eos_profile:
            return False
        row = _find(self.tree.setdefault("lfs-profile", []), "name", self._eos_profile)
        if m := re.fullmatch(r"symbol action (log|linkfault|errdisable)", line):
            if not self._eos_link_error:
                _fail("EOS link-error action is out of scope")
            _put(row, "symbol-action", m[1])
            return True
        if m := re.fullmatch(r"symbol period ([0-9]+) (frames|seconds)", line):
            if not self._eos_link_error:
                _fail("EOS link-error period is out of scope")
            count = _uint(m[1], 1, 4000000000 if m[2] == "frames" else 200)
            if m[2] == "seconds" and count < 2:
                _fail("EOS seconds period must be at least two")
            _put(row, "symbol-period", {"value": count, "unit": m[2]})
            return True
        if m := re.fullmatch(r"symbol threshold ([0-9]+)", line):
            if not self._eos_link_error:
                _fail("EOS link-error threshold is out of scope")
            _put(row, "symbol-threshold", _uint(m[1], 0, 4000000000))
            return True
        if m := re.fullmatch(r"recovery-time ([0-9]+)", line):
            _put(row, "recovery-time", _uint(m[1], 1, 86400))
            return True
        return False

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement):
            return False
        profile, line, parents = self.profile, statement.command, statement.parents
        if profile == "eos":
            if self._eos(statement):
                return True
            if not parents and line.startswith("interface "):
                return False
            if len(parents) == 1 and (interface := re.fullmatch(r"interface (\S+)", parents[0])):
                if m := re.fullmatch(r"monitor ethernet oam profile (\S+)", line):
                    row = _port(self.tree, interface[1])
                    _put(row, "profile-ref", _name(m[1]))
                    return True
            return False

        # Managed cEdge CFM is a separately qualified CLI-template feature.
        # Keep its EVC/VLAN service syntax distinct from autonomous IOS XE.
        if profile == "iosxe_sdwan":
            if not parents:
                if line == "ethernet cfm ieee":
                    _put(self.tree, "cfm-ieee", True)
                    return True
                if line == "ethernet cfm global":
                    _put(self.tree, "cfm-global", True)
                    self._cfm_enabled = True
                    return True
                if m := re.fullmatch(r"ethernet evc (\S+)", line):
                    name = _name(m[1])
                    evcs = self.tree.setdefault("cfm-evc", [])
                    if any(existing.casefold() == name.casefold() for existing in evcs):
                        _fail("Duplicate CFM EVC")
                    evcs.append(name)
                    return True
                if m := re.fullmatch(r"ethernet cfm domain (\S+) level ([0-7])", line):
                    domain_name = _name(m[1])
                    if domain_name.casefold() in self._managed_domains_seen:
                        _fail("Duplicate managed XE CFM domain")
                    self._managed_domains_seen.add(domain_name.casefold())
                    self._active_domain = _domain(self.tree, m[1], int(m[2]))
                    self._active_domain_header = line
                    self._active_service = None
                    self._active_service_header = None
                    return True
                if line.startswith(("ethernet cfm", "ethernet evc")):
                    _fail("Unsupported managed XE CFM command")
                return False
            if self._active_domain and parents == (self._active_domain_header,):
                m = re.fullmatch(r"service (\S+) evc (\S+) vlan ([0-9]+) direction down", line)
                if m:
                    service = _service(self._active_domain, m[1], "evc-vlan", int(m[3]))
                    _put(service, "evc", _name(m[2]))
                    self._active_service = service
                    self._active_service_header = line
                    return True
            if (
                self._active_service
                and parents == (self._active_domain_header, self._active_service_header)
                and line == "continuity-check"
            ):
                _put(self._active_service, "continuity-check", True)
                return True
            if (
                self._active_service
                and parents == (self._active_domain_header, self._active_service_header)
                and (m := re.fullmatch(r"continuity-check interval (\S+)", line))
            ):
                _interval(self._active_service, m[1], None)
                return True
            interface = re.fullmatch(r"interface (\S+)", parents[0]) if parents else None
            if interface and len(parents) == 1 and line == "ethernet oam mode passive":
                row = _port(self.tree, interface[1])
                _put(row, "mode", "passive")
                return True
            if interface and len(parents) == 1 and line == "ethernet oam":
                row = _port(self.tree, interface[1])
                _put(row, "oam-enabled", True)
                return True
            if interface and len(parents) == 1:
                m = re.fullmatch(r"cfm mep domain (\S+) mpid ([0-9]+) service (\S+)", line)
                if m:
                    row = _port(self.tree, interface[1])
                    _put(row, "managed-cfm-enabled", True)
                    _put(
                        row,
                        "mep",
                        {"domain": _name(m[1]), "id": _uint(m[2], 1, 8191), "service": _name(m[3])},
                    )
                    return True
            if interface and len(parents) == 2 and parents[1].startswith("cfm mep domain "):
                if line == "alarm notification all":
                    row = _port(self.tree, interface[1])
                    _put(row, "cfm-alarm-all", True)
                    return True
                if line.startswith("alarm "):
                    _fail("Unsupported managed XE CFM alarm setting")
            if line.startswith(
                ("ethernet oam", "cfm mep", "alarm notification", "service ", "continuity-check")
            ):
                _fail("Unsupported or incorrectly scoped managed XE CFM command")
            return False

        if profile in LINK_PROFILES and profile != "iosxe_sdwan":
            is_nxos_mode = (
                profile == "nxos"
                and len(parents) == 2
                and re.fullmatch(r"interface (\S+)", parents[0])
                and parents[1] == "ethernet oam"
                and line.startswith("mode ")
            )
            is_direct_oam = len(parents) == 1 and line.startswith("ethernet oam")
            if not is_direct_oam and not is_nxos_mode:
                return False
            if not parents or not (header := re.fullmatch(r"interface (\S+)", parents[0])):
                return False
            name = _port_name(header[1])
            row = _port(self.tree, name)
            if profile == "ios" and line == "ethernet oam":
                _put(row, "enabled", True)
                return True
            if profile == "ios" and (
                m := re.fullmatch(r"ethernet oam mode (active|passive)", line)
            ):
                if not row.get("enabled"):
                    _fail("IOS link OAM mode requires explicit enablement")
                _put(row, "mode", m[1])
                return True
            if profile == "iosxe_sdwan" and (
                m := re.fullmatch(r"ethernet oam mode (passive)", line)
            ):
                _put(row, "mode", m[1])
                return True
            if profile == "nxos" and line == "ethernet oam":
                _put(row, "enabled", True)
                return True
            if is_nxos_mode and (m := re.fullmatch(r"mode (active|passive)", line)):
                _put(row, "mode", m[1])
                return True
            if is_nxos_mode:
                _fail("Unsupported NX-OS Ethernet OAM mode")
            if is_direct_oam:
                _fail("Unsupported Ethernet Link OAM command")
            return False

        if profile == "iosxe":
            if not parents:
                if line == "ethernet cfm ieee":
                    _put(self.tree, "cfm-ieee", True)
                    return True
                if line == "ethernet cfm global":
                    _put(self.tree, "cfm-global", True)
                    self._cfm_enabled = True
                    return True
                if m := re.fullmatch(r"ethernet cfm domain (\S+) level ([0-7])", line):
                    self._active_domain = _domain(self.tree, m[1], int(m[2]))
                    self._active_domain_header = line
                    self._active_service = None
                    self._active_service_header = None
                    self._cfm_enabled = True
                    return True
                if line.startswith("ethernet cfm"):
                    _fail("Unsupported IOS XE CFM command")
                return False
            if (
                self._active_domain
                and parents == (self._active_domain_header,)
                and (m := re.fullmatch(r"service (\S+) vlan ([0-9]+)", line))
            ):
                self._active_service = _service(self._active_domain, m[1], "vlan", int(m[2]))
                self._active_service_header = line
                return True
            if (
                self._active_service
                and parents
                in {
                    (self._active_domain_header,),
                    (self._active_domain_header, self._active_service_header),
                }
                and (m := re.fullmatch(r"continuity-check interval (\S+)", line))
            ):
                _interval(self._active_service, m[1], None)
                return True
            if parents == (self._active_domain_header,) and line.startswith(
                ("service ", "continuity-check")
            ):
                _fail("Unsupported IOS XE CFM service command")
            return False

        if profile == "iosxr":
            if not parents and line == "ethernet cfm":
                self._cfm_enabled = True
                return True
            if parents == ("ethernet cfm",) and (
                m := re.fullmatch(r"domain (\S+) level ([0-7]) id string (\S+)", line)
            ):
                self._active_domain = _domain(self.tree, m[1], int(m[2]), m[3])
                self._active_domain_header = parents[1] if len(parents) > 1 else line
                self._active_service = None
                self._active_service_header = None
                return True
            if (
                len(parents) == 2
                and parents[0] == "ethernet cfm"
                and (m := re.fullmatch(r"service (\S+) down-meps", line))
            ):
                domain_match = re.fullmatch(r"domain (\S+) level [0-7] id string \S+", parents[1])
                if not domain_match:
                    _fail()
                domain = _domain_by_name(self.tree, domain_match[1])
                self._active_service = _service(domain, m[1], "down-meps")
                self._active_service_header = line
                return True
            if (
                len(parents) == 3
                and parents[0] == "ethernet cfm"
                and (
                    m := re.fullmatch(
                        r"continuity-check interval (\S+) loss-threshold ([0-9]+)", line
                    )
                )
            ):
                if self._active_service is None or parents[-1] != self._active_service_header:
                    _fail()
                _interval(self._active_service, m[1], int(m[2]))
                return True
            interface = (
                re.fullmatch(r"interface (\S+) l2transport", parents[0]) if parents else None
            )
            if interface and line == "ethernet cfm":
                row = _port(self.tree, interface[1])
                _put(row, "cfm-enabled", True)
                return True
            if len(parents) == 2 and interface and parents[1] == "ethernet cfm":
                m = re.fullmatch(r"mep domain (\S+) service (\S+) mep-id ([0-9]+)", line)
                if m:
                    row = _port(self.tree, interface[1])
                    _put(
                        row,
                        "mep",
                        {"domain": _name(m[1]), "service": _name(m[2]), "id": _uint(m[3], 1, 8191)},
                    )
                    return True
            if line.startswith("ethernet cfm") or (
                parents == ("ethernet cfm",) and line.startswith("domain ")
            ):
                _fail("Unsupported IOS XR CFM command")
            if (
                len(parents) >= 2
                and parents[0] == "ethernet cfm"
                and parents[1].startswith("domain ")
                and line.startswith("service ")
            ):
                _fail("Unsupported IOS XR CFM service command")
            return False
        return False


def _domain_by_name(data: dict, name: str) -> dict:
    for row in data.get("cfm-domain", []):
        if row["name"] == name:
            return row
    _fail("CFM service refers to an unknown domain")


def validate(data: dict) -> None:
    if not isinstance(data, dict) or data.get("profile") not in PROFILES:
        _fail("Ethernet OAM requires a supported profile")
    profile = data["profile"]
    allowed = {"profile", "oam-port"}
    if profile in CFM_PROFILES:
        allowed |= {"cfm-ieee", "cfm-global", "cfm-domain"}
    if profile == "iosxe_sdwan":
        allowed |= {"cfm-ieee", "cfm-global", "cfm-domain", "cfm-evc"}
    if profile == "eos":
        allowed.add("lfs-profile")
    if set(data) - allowed:
        _fail("Invalid Ethernet OAM fields for profile")

    ports = data.get("oam-port", [])
    if not isinstance(ports, list):
        _fail()
    names = set()
    for row in ports:
        if not isinstance(row, dict) or "name" not in row:
            _fail()
        name = _port_name(row["name"])
        if name.casefold() in names:
            _fail("Duplicate Ethernet OAM interface")
        names.add(name.casefold())
        if profile in LINK_PROFILES:
            if profile == "iosxe_sdwan":
                cfm_fields = {"managed-cfm-enabled", "mep", "cfm-alarm-all"}
                if row.get("mode") != "passive" or row.get("enabled") not in {None, True}:
                    _fail("Managed XE Ethernet OAM supports passive mode only")
                if "oam-enabled" in row and row["oam-enabled"] is not True:
                    _fail("Invalid managed XE Ethernet OAM enablement")
                if cfm_fields & set(row):
                    if not re.fullmatch(r"GigabitEthernet[0-9]+(?:/[0-9]+){0,3}", name):
                        _fail("Managed CFM requires a qualified GigabitEthernet interface")
                    if set(row) - cfm_fields - {"name", "mode", "oam-enabled"}:
                        _fail("Unexpected managed CFM port setting")
                    if not {"managed-cfm-enabled", "mep", "cfm-alarm-all"} <= set(row):
                        _fail("Managed XE CFM interface requires a MEP and all-defect alarm")
                    if row["managed-cfm-enabled"] is not True or row["cfm-alarm-all"] is not True:
                        _fail("Invalid managed XE CFM interface flags")
                    mep = row["mep"]
                    if not isinstance(mep, dict) or set(mep) != {"domain", "service", "id"}:
                        _fail("Invalid managed XE CFM MEP")
                    _name(mep["domain"])
                    _name(mep["service"])
                    if type(mep["id"]) is not int or not 1 <= mep["id"] <= 8191:
                        _fail("Invalid managed XE MEP identifier")
                elif set(row) != {"name", "mode"}:
                    _fail("Invalid managed XE Ethernet OAM interface")
                if "enabled" in row:
                    _fail("Managed XE Ethernet OAM enablement must be true")
            elif set(row) - {"name", "enabled", "mode"} or row.get("enabled") is not True:
                _fail("Invalid Ethernet Link OAM interface")
            if profile == "ios" and row.get("mode") not in {"active", "passive"}:
                _fail("IOS Ethernet OAM mode is required")
            if profile == "iosxe_sdwan" and row.get("mode") != "passive":
                _fail("Managed XE subset supports passive Ethernet OAM only")
            if profile == "nxos" and row.get("mode") not in {"active", "passive"}:
                _fail("NX-OS interface OAM mode is required")
        elif profile == "iosxr":
            if set(row) != {"name", "cfm-enabled", "mep"} or row["cfm-enabled"] is not True:
                _fail("IOS XR CFM interface requires one local MEP")
            mep = row["mep"]
            if not isinstance(mep, dict) or set(mep) != {"domain", "service", "id"}:
                _fail()
            _name(mep["domain"])
            _name(mep["service"])
            if type(mep["id"]) is not int or not 1 <= mep["id"] <= 8191:
                _fail("Invalid IOS XR MEP identifier")
        elif profile == "iosxe":
            _fail("IOS XE CFM interface attachment is outside this subset")
        elif profile == "eos":
            if set(row) != {"name", "profile-ref"}:
                _fail("Invalid EOS OAM interface profile binding")
            _name(row["profile-ref"])

    domains = data.get("cfm-domain", [])
    has_cfm = bool(
        domains
        or any("mep" in port for port in ports)
        or any(key in data for key in {"cfm-ieee", "cfm-global"})
    )
    if profile in CFM_PROFILES and (profile != "iosxe_sdwan" or has_cfm):
        if not isinstance(domains, list) or not domains:
            _fail("CFM profile requires at least one domain")
        domain_names = set()
        for domain in domains:
            if not isinstance(domain, dict) or set(domain) - {
                "name",
                "level",
                "id-string",
                "service",
            }:
                _fail()
            name = _name(domain.get("name"))
            if name.casefold() in domain_names:
                _fail("Duplicate CFM domain")
            domain_names.add(name.casefold())
            level = domain.get("level")
            if type(level) is not int or not 0 <= level <= 7:
                _fail("Invalid CFM level")
            if profile == "iosxr" and "id-string" not in domain:
                _fail("IOS XR CFM domain identifier is required")
            if "id-string" in domain:
                if profile != "iosxr":
                    _fail("Unsupported CFM domain identifier")
                _name(domain["id-string"])
            services = domain.get("service")
            if not isinstance(services, list) or not services:
                _fail("CFM domain requires a service")
            service_names = set()
            for service in services:
                if not isinstance(service, dict):
                    _fail()
                if profile == "iosxe_sdwan" and set(service) != {
                    "name",
                    "kind",
                    "vlan-id",
                    "interval",
                    "evc",
                    "continuity-check",
                }:
                    _fail("Invalid managed CFM service fields")
                if profile != "iosxe_sdwan" and {"evc", "continuity-check"} & set(service):
                    _fail("Unsupported CFM service fields")
                keys = {"name", "kind", "vlan-id", "interval", "loss-threshold"}
                if set(service) - keys - {"evc", "continuity-check"} or not {
                    "name",
                    "kind",
                    "interval",
                } <= set(service):
                    _fail("Invalid CFM service fields")
                service_name = _name(service["name"])
                if service_name.casefold() in service_names:
                    _fail("Duplicate CFM service")
                service_names.add(service_name.casefold())
                kind = service["kind"]
                if kind == "vlan":
                    if (
                        profile != "iosxe"
                        or type(service.get("vlan-id")) is not int
                        or not 1 <= service["vlan-id"] <= 4094
                    ):
                        _fail("Invalid IOS XE CFM VLAN service")
                elif kind == "evc-vlan":
                    if (
                        profile != "iosxe_sdwan"
                        or type(service.get("vlan-id")) is not int
                        or not 1 <= service["vlan-id"] <= 4094
                        or "evc" not in service
                        or service.get("continuity-check") is not True
                    ):
                        _fail("Invalid managed XE CFM EVC/VLAN service")
                    _name(service["evc"])
                    if service["evc"] not in data.get("cfm-evc", []):
                        _fail("Managed XE CFM service references an unknown EVC")
                elif kind == "down-meps":
                    if profile != "iosxr" or "vlan-id" in service:
                        _fail("Invalid IOS XR CFM service kind")
                else:
                    _fail("Unsupported CFM service kind")
                if service["interval"] not in INTERVALS:
                    _fail("Invalid CFM interval")
                if "loss-threshold" in service and (
                    type(service["loss-threshold"]) is not int
                    or not 2 <= service["loss-threshold"] <= 255
                ):
                    _fail("Invalid CFM loss threshold")
        if profile in {"iosxe", "iosxe_sdwan"} and (
            data.get("cfm-ieee") is not True or data.get("cfm-global") is not True
        ):
            _fail("IOS XE CFM requires IEEE and global activation")
        if profile in {"iosxr", "iosxe_sdwan"}:
            endpoints = set()
            for port in ports:
                if "mep" not in port:
                    if profile == "iosxe_sdwan":
                        continue
                    _fail("IOS XR CFM interface requires a MEP")
                mep = port["mep"]
                endpoint = (mep["domain"], mep["service"], mep["id"])
                if endpoint in endpoints:
                    _fail("Duplicate MEP identifier within the service")
                endpoints.add(endpoint)
                domain = next((d for d in domains if d["name"] == mep["domain"]), None)
                if domain is None or not any(
                    s["name"] == mep["service"] for s in domain["service"]
                ):
                    _fail("CFM MEP references an unknown CFM service")
        if profile == "iosxe_sdwan":
            if not isinstance(data.get("cfm-evc", []), list):
                _fail("Invalid managed XE CFM EVC list")
            evc_names = [_name(value) for value in data.get("cfm-evc", [])]
            if len({name.casefold() for name in evc_names}) != len(evc_names):
                _fail("Duplicate managed XE CFM EVC")
    elif domains or any(key in data for key in {"cfm-ieee", "cfm-global"}):
        _fail("CFM settings require a supported CFM profile")

    if profile == "iosxe_sdwan":
        evcs = data.get("cfm-evc", [])
        if not isinstance(evcs, list):
            _fail("Invalid managed XE EVC list")
        names = [_name(value) for value in evcs]
        if len({name.casefold() for name in names}) != len(names):
            _fail("Duplicate managed XE EVC")

    if profile == "eos":
        profiles = data.get("lfs-profile", [])
        if not isinstance(profiles, list) or not profiles:
            _fail("EOS OAM requires an LFS profile")
        profile_names = set()
        for row in profiles:
            if not isinstance(row, dict) or set(row) != {
                "name",
                "symbol-action",
                "symbol-period",
                "symbol-threshold",
                "recovery-time",
            }:
                _fail("Invalid EOS LFS profile")
            name = _name(row["name"])
            if name.casefold() in profile_names:
                _fail("Duplicate EOS LFS profile")
            profile_names.add(name.casefold())
            if row["symbol-action"] not in {"log", "linkfault", "errdisable"}:
                _fail("Invalid EOS symbol action")
            period = row["symbol-period"]
            if not isinstance(period, dict) or set(period) != {"value", "unit"}:
                _fail("Invalid EOS symbol period")
            maximum = 4000000000 if period["unit"] == "frames" else 200
            minimum = 1 if period["unit"] == "frames" else 2
            if (
                period["unit"] not in {"frames", "seconds"}
                or type(period["value"]) is not int
                or not minimum <= period["value"] <= maximum
            ):
                _fail("EOS symbol period out of range")
            if (
                type(row["symbol-threshold"]) is not int
                or not 0 <= row["symbol-threshold"] <= 4000000000
            ):
                _fail("EOS symbol threshold out of range")
            if type(row["recovery-time"]) is not int or not 1 <= row["recovery-time"] <= 86400:
                _fail("EOS recovery time out of range")
        if any(port["profile-ref"].casefold() not in profile_names for port in ports):
            _fail("EOS interface references an unknown OAM profile")


def render(profile: str, data: dict) -> str:
    validate(data)
    if data["profile"] != profile:
        _fail("Ethernet OAM profile mismatch")
    output: list[str] = []
    if profile == "eos":
        for row in data["lfs-profile"]:
            output.extend(
                [
                    "monitor ethernet oam",
                    f" profile {row['name']}",
                    "  link-error",
                    f"   symbol action {row['symbol-action']}",
                    f"   symbol period {row['symbol-period']['value']} {row['symbol-period']['unit']}",
                    f"   symbol threshold {row['symbol-threshold']}",
                    "  exit",
                    f"  recovery-time {row['recovery-time']}",
                    " exit",
                ]
            )
    elif profile in {"iosxe", "iosxe_sdwan"}:
        if data.get("cfm-ieee"):
            output.append("ethernet cfm ieee")
        if data.get("cfm-global"):
            output.append("ethernet cfm global")
        if profile == "iosxe_sdwan":
            for evc in data.get("cfm-evc", []):
                output.append(f"ethernet evc {evc}")
        for domain in data.get("cfm-domain", []):
            output.append(f"ethernet cfm domain {domain['name']} level {domain['level']}")
            for service in domain["service"]:
                if service["kind"] == "evc-vlan":
                    output.append(
                        f" service {service['name']} evc {service['evc']} vlan {service['vlan-id']} direction down"
                    )
                    if service.get("continuity-check"):
                        output.append("  continuity-check")
                    output.append(f"  continuity-check interval {service['interval']}")
                else:
                    output.append(f" service {service['name']} vlan {service['vlan-id']}")
                    output.append(f"  continuity-check interval {service['interval']}")
    elif profile == "iosxr":
        output.append("ethernet cfm")
        for domain in data["cfm-domain"]:
            output.append(
                f" domain {domain['name']} level {domain['level']} id string {domain['id-string']}"
            )
            for service in domain["service"]:
                output.append(f"  service {service['name']} down-meps")
                output.append(
                    f"   continuity-check interval {service['interval']} loss-threshold {service['loss-threshold']}"
                )
    return "".join(line + "\n" for line in output)


def interface_names(data: dict) -> set[str]:
    validate(data)
    return {row["name"] for row in data.get("oam-port", [])}


def interface_lines(profile: str, name: str, data: dict) -> list[str]:
    validate(data)
    if data["profile"] != profile:
        _fail("Ethernet OAM profile mismatch")
    for port in data.get("oam-port", []):
        if port["name"] == name:
            if profile == "ios":
                return ["ethernet oam", f"ethernet oam mode {port['mode']}"]
            if profile == "nxos":
                return ["ethernet oam", f" mode {port['mode']}"]
            if profile == "iosxe_sdwan":
                lines = [f"ethernet oam mode {port['mode']}"]
                if port.get("oam-enabled"):
                    lines.append("ethernet oam")
                if "mep" in port:
                    mep = port["mep"]
                    lines.append(
                        f"cfm mep domain {mep['domain']} mpid {mep['id']} service {mep['service']}"
                    )
                    if port.get("cfm-alarm-all"):
                        lines.append(" alarm notification all")
                return lines
            if profile == "eos":
                return [f"monitor ethernet oam profile {port['profile-ref']}"]
            if profile == "iosxr":
                return [
                    "ethernet cfm",
                    f" mep domain {port['mep']['domain']} service {port['mep']['service']} mep-id {port['mep']['id']}",
                ]
    return []
